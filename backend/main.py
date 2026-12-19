import asyncio
import os
import re
import ipaddress
import logging
import socket
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

import aiohttp
from aiohttp.abc import AbstractResolver
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import FFMPEG, FRONTEND_DIR, MAX_ACTIVE_JOBS, MAX_ACTIVE_PREVIEWS, MAX_REMOTE_BYTES, MAX_UPLOAD_BYTES, OUTPUT_DIR, PREVIEW_TTL_SECONDS, UPLOAD_DIR, YT_DLP_ENABLED
from .file_converter import DOC_INPUT_EXTS, IMAGE_INPUT_EXTS, MIME_TYPES, _convert_document_sync, _convert_image_sync, allowed_outputs_for_ext, clean_stem
from .job_manager import JOBS, OWNER, TASKS, cancel_job, cleanup_expired, create_job, delete_job, public_job, run_job, start_file_job, start_job, update_job
from .media_processor import probe
from .providers import classify_url
from .providers.registry import get_platform_provider
from .providers.youtube import YouTubeProvider
from . import pages, ytdlp


class UrlJobRequest(BaseModel):
    url: str | None = Field(default=None, min_length=8, max_length=4096)
    preview_id: str | None = Field(default=None, min_length=32, max_length=32)
    output: str = "mp4"
    bitrate: int = 192
    quality: str = "standard"


class MediaResolveRequest(BaseModel):
    url: str = Field(default="", max_length=4096)


class MediaInfoRequest(BaseModel):
    url: str = Field(default="", min_length=8, max_length=4096)


class PublicAddressResolver(AbstractResolver):
    async def resolve(self, host, port=0, family=socket.AF_UNSPEC):
        try:
            literal = ipaddress.ip_address(host)
            addresses = [(socket.AF_INET6 if literal.version == 6 else socket.AF_INET, str(literal))]
        except ValueError:
            try:
                results = await asyncio.get_running_loop().getaddrinfo(host, port, family=family, type=socket.SOCK_STREAM)
            except OSError:
                raise OSError("Host tidak dapat di-resolve.")
            addresses = list(dict.fromkeys((item[0], item[4][0]) for item in results))
        if not addresses or any(not ipaddress.ip_address(address).is_global for _, address in addresses):
            raise OSError("Alamat tujuan bukan alamat publik yang diizinkan.")
        return [{"hostname": host, "host": address, "port": port, "family": fam, "proto": 0, "flags": 0} for fam, address in addresses]

    async def close(self):
        return None


def validate_public_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(400, "Gunakan URL HTTPS langsung ke file media, tanpa informasi login di URL.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith((".localhost", ".local", ".internal")):
        raise HTTPException(400, "Host ini tidak diizinkan.")
    try:
        literal = ipaddress.ip_address(host)
        if not literal.is_global:
            raise HTTPException(400, "Alamat IP privat atau khusus tidak diizinkan.")
    except ValueError:
        pass
    return value


PREVIEWS: dict[str, dict] = {}
STREAM_TOKENS: dict[str, dict] = {}
SIGN_SESSIONS: dict[str, dict] = {}


async def fetch_direct_media(url: str, destination: Path, job_id: str | None) -> tuple[str, int]:
    current = validate_public_url(url)
    timeout = aiohttp.ClientTimeout(total=1800, connect=20, sock_read=60)
    connector = aiohttp.TCPConnector(resolver=PublicAddressResolver(), use_dns_cache=False)
    async with aiohttp.ClientSession(connector=connector, timeout=timeout, trust_env=False, headers={"User-Agent": "PutarVideo/1.0"}) as session:
        for redirect_count in range(6):
            current = validate_public_url(current)
            try:
                response = await session.get(current, allow_redirects=False)
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                raise HTTPException(502, {"code": "source_unavailable", "message": "Sumber media tidak dapat dijangkau atau host menolak koneksi.", "next_step": "Pastikan URL publik, aktif, tidak membutuhkan login, dan memakai HTTPS."})
            async with response:
                if response.status in (301, 302, 303, 307, 308):
                    location = response.headers.get("Location")
                    if not location or redirect_count == 5:
                        raise HTTPException(400, "Pengalihan URL tidak valid atau terlalu banyak.")
                    current = urljoin(current, location)
                    continue
                if response.status != 200:
                    raise HTTPException(502, {"code": "source_unavailable", "message": f"Sumber media menjawab HTTP {response.status}.", "next_step": "Periksa apakah tautan masih aktif dan file dapat diakses tanpa login."})
                content_type = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
                if not (content_type.startswith(("video/", "audio/")) or content_type == "application/octet-stream"):
                    raise HTTPException(415, {"code": "not_media_file", "message": f"URL mengembalikan {content_type or 'tipe konten tidak diketahui'}, bukan file audio/video.", "next_step": "Gunakan URL file media langsung atau unggah file hasil ekspor platform."})
                length = response.content_length
                if length is not None and length > MAX_REMOTE_BYTES:
                    raise HTTPException(413, f"Berkas sumber melebihi batas ukuran {MAX_REMOTE_BYTES // (1024 * 1024)} MB.")
                total = 0
                expected = response.content_length
                if job_id:
                    update_job(job_id, status="processing", stage="Mengunduh media", progress=0 if expected else None, message="Backend sedang mengunduh berkas media langsung dari URL HTTPS.")
                try:
                    with destination.open("wb") as output:
                        async for chunk in response.content.iter_chunked(1024 * 256):
                            total += len(chunk)
                            if total > MAX_REMOTE_BYTES:
                                raise HTTPException(413, f"Berkas sumber melebihi batas ukuran {MAX_REMOTE_BYTES // (1024 * 1024)} MB.")
                            output.write(chunk)
                            if expected and job_id:
                                update_job(job_id, progress=min(99, int(total / expected * 100)))
                except Exception:
                    destination.unlink(missing_ok=True)
                    raise
                if total == 0:
                    raise HTTPException(400, "Berkas sumber kosong.")
                return content_type, total
    raise HTTPException(400, "Pengalihan URL tidak valid.")


async def inspect_direct_media(url: str) -> dict:
    """Read response headers only; this endpoint never downloads the media body."""
    current = validate_public_url(url)
    timeout = aiohttp.ClientTimeout(total=30, connect=10, sock_read=10)
    connector = aiohttp.TCPConnector(resolver=PublicAddressResolver(), use_dns_cache=False)
    async with aiohttp.ClientSession(connector=connector, timeout=timeout, trust_env=False, headers={"User-Agent": "PutarVideo/1.0"}) as session:
        method = "HEAD"
        for redirect_count in range(6):
            current = validate_public_url(current)
            try:
                request_headers = {"Range": "bytes=0-0"} if method == "GET" else None
                async with session.request(method, current, headers=request_headers, allow_redirects=False) as response:
                    if method == "HEAD" and response.status in {403, 405, 501}:
                        method = "GET"
                        continue
                    if response.status in (301, 302, 303, 307, 308):
                        location = response.headers.get("Location")
                        if not location or redirect_count == 5:
                            raise HTTPException(400, "Pengalihan URL tidak valid atau terlalu banyak.")
                        current = urljoin(current, location)
                        continue
                    if response.status in {401, 403}:
                        raise HTTPException(403, {"code": "source_requires_auth", "message": "Sumber meminta autentikasi atau menolak akses tanpa izin.", "next_step": "Gunakan file yang kamu miliki atau unggah hasil ekspor resmi; aplikasi tidak meminta atau melewati kredensial."})
                    if response.status >= 400:
                        raise HTTPException(502, {"code": "source_unavailable", "message": f"Sumber media menjawab HTTP {response.status}.", "next_step": "Periksa apakah URL publik dan masih aktif."})
                    mime = response.headers.get("Content-Type", "").split(";", 1)[0].lower()
                    if not (mime.startswith(("video/", "audio/")) or mime == "application/octet-stream"):
                        raise HTTPException(415, {"code": "not_media_file", "message": f"URL mengembalikan {mime or 'tipe yang tidak diketahui'}, bukan file audio/video.", "next_step": "Gunakan URL file media langsung atau unggah file hasil ekspor."})
                    raw_size = response.headers.get("Content-Length")
                    size = int(raw_size) if raw_size and raw_size.isdigit() else None
                    if method == "GET":
                        raw_range = response.headers.get("Content-Range", "")
                        try:
                            size = int(raw_range.rsplit("/", 1)[1])
                        except (IndexError, ValueError):
                            size = None
                    if size is not None and size > MAX_REMOTE_BYTES:
                        raise HTTPException(413, f"Berkas sumber melebihi batas ukuran {MAX_REMOTE_BYTES // (1024 * 1024)} MB.")
                    if method == "GET":
                        await response.content.read(1)
                    return {"status": "accessible", "mime_type": mime, "size": size,
                            "filename": Path(urlparse(current).path).name or None,
                            "duration": None, "resolution": None, "video_codec": None, "audio_codec": None,
                            "formats": [{"container": mime, "size": size, "quality": "Tidak diketahui dari header URL"}],
                            "metadata_available": False,
                            "message": "URL mengirim tipe media yang sesuai. Durasi, resolusi, dan codec baru tersedia setelah file dibaca dengan FFprobe."}
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                raise HTTPException(502, {"code": "source_unavailable", "message": "Sumber media tidak dapat dijangkau.", "next_step": "Pastikan URL publik, aktif, dan dapat diakses server tanpa login."})
    raise HTTPException(400, "Pengalihan URL tidak valid.")


async def cleanup_loop():
    while True:
        await asyncio.sleep(300)
        await cleanup_expired()
        now = time.time()
        for preview_id, preview in list(PREVIEWS.items()):
            if preview["expires_at"] <= now:
                PREVIEWS.pop(preview_id, None)
                Path(preview["path"]).unlink(missing_ok=True)
        for token, stream in list(STREAM_TOKENS.items()):
            if stream["expires_at"] <= now:
                STREAM_TOKENS.pop(token, None)


@asynccontextmanager
async def lifespan(app):
    cleanup_task = asyncio.create_task(cleanup_loop())
    yield
    cleanup_task.cancel()


app = FastAPI(title="Putar Video Media API", version="1.0.0", lifespan=lifespan)
class NoCacheStatic(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/static", NoCacheStatic(directory=FRONTEND_DIR), name="static")
logger = logging.getLogger("putarvideo")


def ensure_job_capacity():
    active = sum(job["status"] in {"queued", "processing"} for job in JOBS.values())
    if active >= MAX_ACTIVE_JOBS:
        raise HTTPException(429, "Antrean penuh. Coba lagi setelah pekerjaan yang sedang berjalan selesai.")


JOBS_PER_MINUTE = int(os.getenv("JOBS_PER_MINUTE", "0"))
_job_hits: dict[str, list[float]] = {}


@app.middleware("http")
async def limit_job_creation(request, call_next):
    """Batasi pembuatan pekerjaan per IP (0 = nonaktif). IP asli datang dari header proxy."""
    if JOBS_PER_MINUTE and request.method == "POST" and request.url.path.startswith("/api/jobs/") and not request.url.path.endswith("/cancel"):
        ip = request.client.host if request.client else "?"
        now = time.time()
        hits = [t for t in _job_hits.get(ip, []) if now - t < 60]
        if len(hits) >= JOBS_PER_MINUTE:
            _job_hits[ip] = hits
            return JSONResponse({"detail": "Terlalu banyak permintaan. Coba lagi sebentar."}, status_code=429)
        hits.append(now)
        _job_hits[ip] = hits
    return await call_next(request)


@app.middleware("http")
async def owner_cookie(request: Request, call_next):
    """Setiap pengunjung diberi ID acak (cookie). Pekerjaan hanya bisa diakses pemiliknya."""
    owner = request.cookies.get("zc_owner")
    is_new = not (owner and re.fullmatch(r"[0-9a-f]{32}", owner))
    if is_new:
        owner = uuid.uuid4().hex
    token = OWNER.set(owner)
    try:
        response = await call_next(request)
    finally:
        OWNER.reset(token)
    if is_new:
        secure = request.url.scheme == "https" or request.headers.get("x-forwarded-proto") == "https"
        response.set_cookie("zc_owner", owner, httponly=True, samesite="lax", secure=secure, max_age=86400)
    return response


def owned_job(job_id: str) -> dict | None:
    job = JOBS.get(job_id)
    return job if job and job.get("_owner") == OWNER.get() else None


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
async def home(request: Request):
    return HTMLResponse(pages.render_home("", request.headers.get("host")), headers={"Cache-Control": "no-cache"})


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
async def sitemap_xml(request: Request):
    return Response(pages.sitemap(request.headers.get("host")), media_type="application/xml", headers={"Cache-Control": "no-cache"})


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
async def robots_txt(request: Request):
    return PlainTextResponse(pages.robots(request.headers.get("host")))


@app.api_route("/ads.txt", methods=["GET", "HEAD"], include_in_schema=False)
async def ads_txt():
    return PlainTextResponse("google.com, pub-6898176272342462, DIRECT, f08c47fec0942fa0\n", headers={"Cache-Control": "no-cache"})


@app.api_route("/google6d5b3ea6cd99b0eb.html", methods=["GET", "HEAD"], include_in_schema=False)
async def google_site_verification_file():
    return HTMLResponse("google-site-verification: google6d5b3ea6cd99b0eb.html", headers={"Cache-Control": "no-cache"})


@app.api_route("/ttd-hp", methods=["GET", "HEAD"], include_in_schema=False)
async def mobile_signature_page():
    html_text = (FRONTEND_DIR / "sign_mobile.html").read_text(encoding="utf-8")
    return HTMLResponse(html_text, headers={"Cache-Control": "no-cache"})


class SignSessionPayload(BaseModel):
    image: str = Field(..., min_length=32, max_length=2_000_000)


def _purge_sign_sessions() -> None:
    now = time.time()
    for key, val in list(SIGN_SESSIONS.items()):
        if val["expires_at"] <= now:
            SIGN_SESSIONS.pop(key, None)


@app.post("/api/sign-session/{session_id}")
async def push_sign_session(session_id: str, payload: SignSessionPayload):
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,48}", session_id):
        raise HTTPException(400, "ID sesi tidak valid.")
    if not payload.image.startswith("data:image/png;base64,"):
        raise HTTPException(400, "Format tanda tangan harus PNG base64.")
    _purge_sign_sessions()
    if len(SIGN_SESSIONS) >= 200:
        oldest = min(SIGN_SESSIONS, key=lambda k: SIGN_SESSIONS[k]["expires_at"])
        SIGN_SESSIONS.pop(oldest, None)
    SIGN_SESSIONS[session_id] = {"image": payload.image, "expires_at": time.time() + 600}
    return {"status": "ok"}


@app.get("/api/sign-session/{session_id}")
async def poll_sign_session(session_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,48}", session_id):
        raise HTTPException(400, "ID sesi tidak valid.")
    _purge_sign_sessions()
    item = SIGN_SESSIONS.get(session_id)
    if not item:
        return {"ready": False}
    return {"ready": True, "image": item["image"]}


@app.get("/api/health")
async def health():
    import shutil
    from .config import FFMPEG, FFPROBE
    return {"status": "ok", "ffmpeg_available": bool(shutil.which(FFMPEG) or Path(FFMPEG).is_file()), "ffprobe_available": bool(shutil.which(FFPROBE) or Path(FFPROBE).is_file())}


@app.post("/api/media/classify")
async def classify_media(request: MediaResolveRequest):
    """Classify a URL locally. This never claims that a file can be downloaded."""
    return public_resolution(classify_url(request.url).as_dict())


async def inspect_platform_source(url: str) -> dict | None:
    provider = get_platform_provider(url)
    if not provider:
        return None
    result = await provider.inspect(url)
    source_url = result.get("_media_url")
    if not source_url:
        return result
    try:
        source_info = await inspect_direct_media(source_url)
    except HTTPException as error:
        detail = error.detail if isinstance(error.detail, dict) else {"message": str(error.detail)}
        result.update({"status": detail.get("code", "source_unavailable"), "can_process": False,
                       "media_access": "official_api_url_unavailable", "_media_url": None,
                       "message": detail.get("message", "Provider resmi memberi URL sumber, tetapi server belum dapat mengakses file media."),
                       "next_step": detail.get("next_step", "Periksa izin provider atau unggah file hasil ekspor yang kamu miliki.")})
        return result
    result.update({"can_process": True, "media_access": "authorized_api_source_verified",
                   "status": "media_available", "mime_type": source_info["mime_type"],
                   "size": source_info["size"], "formats": source_info["formats"],
                   "message": "Provider resmi mengembalikan URL sumber dan backend memverifikasi tipe media serta aksesnya.",
                   "next_step": "Sumber dapat dikirim ke proses MP4 atau MP3."})
    return result


def public_resolution(result: dict) -> dict:
    """Remove internal provider URLs and make the verification boundary explicit."""
    result = dict(result)
    result.pop("_media_url", None)
    status = result.get("status", "unknown")
    can_process = bool(result.get("can_process"))
    header_verified = status in {"accessible", "media_available"}
    result["source"] = {
        "kind": "platform_api" if result.get("source_type") == "platform_page" else "direct_url",
        "access": "candidate" if can_process else "unavailable",
        "verification": "headers_verified" if header_verified else "not_verified",
        "reference": "server_managed" if can_process else None,
    }
    if can_process:
        result["message"] = result.get("message") or "Sumber dapat diajukan ke job. Backend akan mengunduh seluruh file dan memeriksanya dengan FFprobe sebelum FFmpeg dimulai."
    return result


async def build_media_inspection(url: str) -> dict:
    """Inspect public metadata and the *candidate* media source without exposing provider URLs."""
    resolution = classify_url(url)
    result = resolution.as_dict()
    result.update({"metadata_available": False, "title": None, "thumbnail": None, "duration": None,
                  "format": None, "resolution": None, "video_codec": None, "audio_codec": None,
                  "size": None, "formats": []})
    platform_info = await inspect_platform_source(url)
    if platform_info is not None:
        return public_resolution(platform_info)
    if not resolution.can_process:
        return public_resolution(result)
    try:
        result.update(await inspect_direct_media(url))
        result["provider"] = resolution.provider
        result["source_type"] = resolution.source_type
        result["can_process"] = True
    except HTTPException as error:
        if isinstance(error.detail, dict):
            result.update(error.detail)
            result["status"] = error.detail.get("code", "source_unavailable")
        else:
            result.update({"status": "source_unavailable", "message": str(error.detail)})
        result["can_process"] = False
    return public_resolution(result)


@app.post("/api/media/inspect")
@app.post("/api/media/info", include_in_schema=False)
async def media_info(request: MediaInfoRequest):
    return await build_media_inspection(request.url)


@app.post("/api/media/resolve")
async def resolve_media(request: MediaResolveRequest):
    """Resolve a source candidate only after provider/header inspection has completed."""
    return await build_media_inspection(request.url)


def _content_disposition(filename: str) -> str:
    clean_ascii = re.sub(r"[^A-Za-z0-9 ._()\-]", "_", filename or "media")
    return f'attachment; filename="{clean_ascii}"; filename*=UTF-8\'\'{quote(filename or "media")}'


def _ffmpeg_header_args(headers: dict[str, str] | None, input_url: str = "") -> list[str]:
    if input_url and not input_url.startswith(("http://", "https://")):
        return []
    args = ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"]
    pairs = [f"{k}: {v}" for k, v in (headers or {}).items() if v and "\r" not in str(v) and "\n" not in str(v)]
    if pairs:
        args.extend(["-headers", "\r\n".join(pairs) + "\r\n"])
    return args


def _purge_expired_streams() -> None:
    now = time.time()
    for token, item in list(STREAM_TOKENS.items()):
        if item["expires_at"] <= now:
            STREAM_TOKENS.pop(token, None)


async def _resolve_quick_plan(url_value: str, output: str, quality: str, bitrate: int) -> dict:
    resolution = classify_url(url_value)
    provider = get_platform_provider(url_value)

    if YT_DLP_ENABLED and provider is not None and resolution.status != "invalid_url" and not graph_configured(provider):
        try:
            return await ytdlp.resolve_stream_plan(url_value, output, quality, bitrate)
        except RuntimeError as error:
            raise HTTPException(422, {"code": "stream_unavailable", "message": str(error), "next_step": "Periksa tautan atau unggah file langsung."})

    platform_info = await inspect_platform_source(url_value)
    if platform_info is not None:
        direct_url = platform_info.get("_media_url")
        if not direct_url:
            raise HTTPException(422, {"code": platform_info.get("status", "embed_only"), "message": platform_info.get("message"), "next_step": platform_info.get("next_step")})
        target_url = validate_public_url(direct_url)
        info = {"mime_type": platform_info.get("mime_type") or "video/mp4", "size": platform_info.get("size")}
        title = str(platform_info.get("title") or f"Video {provider.name if provider else 'Media'}")
        author = platform_info.get("author")
        duration = platform_info.get("duration")
        thumbnail = platform_info.get("thumbnail")
    else:
        if not resolution.can_process:
            raise HTTPException(422, {"code": resolution.status, "message": resolution.message, "next_step": resolution.next_step})
        target_url = validate_public_url(url_value)
        info = await inspect_direct_media(target_url)
        title = Path(urlparse(target_url).path).name or "media"
        author = None
        duration = None
        thumbnail = None

    output_name = ytdlp.safe_filename(title, output)
    if output == "mp3" and info.get("mime_type") != "audio/mpeg":
        return {
            "mode": "ffmpeg_mp3",
            "input_url": target_url,
            "headers": {},
            "bitrate": bitrate,
            "output_name": output_name,
            "media_type": "audio/mpeg",
            "filesize": None,
            "title": title,
            "author": author,
            "duration": duration,
            "thumbnail": thumbnail,
        }
    return {
        "mode": "direct_proxy",
        "direct_url": target_url,
        "headers": {},
        "filesize": info.get("size"),
        "output_name": output_name,
        "media_type": "audio/mpeg" if output == "mp3" else "video/mp4",
        "title": title,
        "author": author,
        "duration": duration,
        "thumbnail": thumbnail,
    }


@app.post("/api/media/quick")
async def quick_media(request: UrlJobRequest):
    """Extract direct stream URLs in-memory for instant Chrome download without pre-saving on disk."""
    if request.output not in {"mp4", "mp3"} or request.bitrate not in {128, 192, 256, 320} or request.quality not in {"high", "standard", "compact"}:
        raise HTTPException(400, "Format atau bitrate tidak didukung.")
    url_value = (request.url or "").strip()
    if not url_value:
        raise HTTPException(400, "Masukkan tautan media yang valid.")

    _purge_expired_streams()
    plan = await _resolve_quick_plan(url_value, request.output, request.quality, request.bitrate)

    token = uuid.uuid4().hex
    STREAM_TOKENS[token] = {**plan, "expires_at": time.time() + 1800}
    query = f"url={quote(url_value, safe='')}&output={request.output}&quality={request.quality}&bitrate={request.bitrate}"
    return {
        "status": "ready",
        "token": token,
        "download_url": f"/api/stream/{token}?{query}",
        "title": plan["title"],
        "author": plan.get("author"),
        "duration": plan.get("duration"),
        "thumbnail": plan.get("thumbnail"),
        "output_name": plan["output_name"],
        "output_kind": request.output,
        "filesize": plan.get("filesize"),
    }


async def _stream_ffmpeg_pipe(cmd: list[str], media_type: str, headers: dict[str, str], chunk_size: int) -> StreamingResponse:
    try:
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    except FileNotFoundError:
        raise HTTPException(500, "FFmpeg tidak ditemukan di server.")

    stderr_tail = bytearray()

    async def drain_stderr():
        if not proc.stderr:
            return
        while chunk := await proc.stderr.read(4096):
            stderr_tail.extend(chunk)
            if len(stderr_tail) > 4096:
                del stderr_tail[:-4096]

    stderr_task = asyncio.create_task(drain_stderr())
    try:
        first_chunk = await asyncio.wait_for(proc.stdout.read(chunk_size), timeout=30)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        stderr_task.cancel()
        raise HTTPException(504, "Streaming media melewati batas waktu awal.")

    if not first_chunk:
        await proc.wait()
        await stderr_task
        detail = stderr_tail.decode("utf-8", "ignore").strip()[-200:]
        raise HTTPException(502, detail or "Gagal memulai streaming media.")

    async def iter_pipe():
        try:
            yield first_chunk
            while chunk := await proc.stdout.read(chunk_size):
                yield chunk
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.wait()
            stderr_task.cancel()
            await asyncio.gather(stderr_task, return_exceptions=True)

    return StreamingResponse(iter_pipe(), media_type=media_type, headers=headers)


@app.get("/api/stream/{token}")
async def stream_media(token: str, url: str | None = None, output: str = "mp4", quality: str = "standard", bitrate: int = 192):
    """Stream extracted media directly to browser with Content-Disposition attachment."""
    _purge_expired_streams()
    plan = STREAM_TOKENS.get(token)
    if not plan:
        if url and output in {"mp4", "mp3"} and quality in {"high", "standard", "compact"} and bitrate in {128, 192, 256, 320}:
            plan = await _resolve_quick_plan(url.strip(), output, quality, bitrate)
        else:
            raise HTTPException(404, "Tautan unduhan sudah kedaluwarsa. Silakan proses ulang link.")

    headers = {
        "Content-Disposition": _content_disposition(plan["output_name"]),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    mode = plan["mode"]

    if mode == "direct_proxy":
        timeout = aiohttp.ClientTimeout(total=1800, connect=20, sock_read=60)
        connector = aiohttp.TCPConnector(resolver=PublicAddressResolver(), use_dns_cache=False)
        session = aiohttp.ClientSession(connector=connector, timeout=timeout, trust_env=False)
        upstream_headers = {k: v for k, v in (plan.get("headers") or {}).items() if k.lower() != "host"}
        try:
            upstream = await session.get(plan["direct_url"], headers=upstream_headers, allow_redirects=True)
            if upstream.status >= 400:
                upstream.close()
                await session.close()
                raise HTTPException(502, f"Sumber media menjawab HTTP {upstream.status}.")
        except HTTPException:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            await session.close()
            raise HTTPException(502, "Sumber media tidak dapat dijangkau saat streaming.")

        if upstream.content_length and upstream.content_length <= MAX_REMOTE_BYTES:
            headers["Content-Length"] = str(upstream.content_length)

        async def iter_upstream():
            try:
                async for chunk in upstream.content.iter_chunked(256 * 1024):
                    yield chunk
            finally:
                upstream.close()
                await session.close()

        return StreamingResponse(iter_upstream(), media_type=plan.get("media_type", "video/mp4"), headers=headers)

    if mode == "ffmpeg_mp3":
        input_url = plan["input_url"]
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin",
            *_ffmpeg_header_args(plan.get("headers"), input_url),
            "-i", input_url,
            "-vn", "-codec:a", "libmp3lame", "-compression_level", "2", "-b:a", f"{int(plan.get('bitrate', 192))}k",
            "-f", "mp3", "pipe:1",
        ]
        return await _stream_ffmpeg_pipe(cmd, "audio/mpeg", headers, 64 * 1024)

    if mode == "ffmpeg_mux":
        video_url = plan["video_url"]
        audio_url = plan["audio_url"]
        v_codec = ["-c:v", "copy"] if plan.get("video_copy", True) else ["-c:v", "libx264", "-preset", "superfast", "-crf", "23"]
        a_codec = ["-c:a", "copy"] if plan.get("audio_copy", True) else ["-c:a", "aac", "-b:a", "192k"]
        cmd = [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin",
            *_ffmpeg_header_args(plan.get("video_headers"), video_url), "-i", video_url,
            *_ffmpeg_header_args(plan.get("audio_headers"), audio_url), "-i", audio_url,
            "-map", "0:v:0", "-map", "1:a:0",
            *v_codec, *a_codec,
            "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof", "pipe:1",
        ]
        return await _stream_ffmpeg_pipe(cmd, "video/mp4", headers, 128 * 1024)

    raise HTTPException(500, "Mode streaming tidak dikenal.")


@app.post("/api/previews", status_code=201)
async def create_preview(request: UrlJobRequest):
    if len(PREVIEWS) >= MAX_ACTIVE_PREVIEWS:
        raise HTTPException(429, "Terlalu banyak pratinjau aktif. Tunggu sebentar lalu coba lagi.")
    if not request.url:
        raise HTTPException(400, "Masukkan URL HTTPS langsung ke file audio atau video.")
    resolution = classify_url(request.url)
    platform_info = await inspect_platform_source(request.url)
    if platform_info is not None:
        url = platform_info.get("_media_url")
        if not url:
            raise HTTPException(422, {"code": platform_info.get("status", "embed_only"), "message": platform_info.get("message"), "next_step": platform_info.get("next_step")})
        url = validate_public_url(url)
    else:
        if not resolution.can_process:
            raise HTTPException(422, {"code": resolution.status, "message": resolution.message, "next_step": resolution.next_step})
        url = validate_public_url(request.url)
    preview_id = uuid.uuid4().hex
    path = UPLOAD_DIR / f"{preview_id}.preview"
    try:
        content_type, size = await fetch_direct_media(url, path, None)
        metadata = await probe(path)
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except RuntimeError as error:
        path.unlink(missing_ok=True)
        raise HTTPException(422, {"code": "unsupported_media", "message": str(error), "next_step": "Pilih file audio/video yang didukung atau unggah file hasil ekspor dari platform."})
    except Exception:
        path.unlink(missing_ok=True)
        raise HTTPException(502, {"code": "source_unavailable", "message": "Sumber dapat diakses URL-nya, tetapi backend gagal mengambil atau memeriksa file media.", "next_step": "Pastikan URL publik, tidak membutuhkan login, dan mengarah langsung ke file media."})
    has_video = any(stream.get("codec_type") == "video" for stream in metadata["streams"])
    has_audio = any(stream.get("codec_type") == "audio" for stream in metadata["streams"])
    video_stream = next((stream for stream in metadata["streams"] if stream.get("codec_type") == "video"), {})
    audio_stream = next((stream for stream in metadata["streams"] if stream.get("codec_type") == "audio"), {})
    if not has_video and not has_audio:
        path.unlink(missing_ok=True)
        raise HTTPException(415, "Sumber tidak memiliki audio atau video yang bisa diputar.")
    format_name = metadata.get("format_name", "")
    mime_type = "video/mp4" if has_video and any(name in format_name for name in ("mp4", "mov")) else "video/webm" if has_video and "webm" in format_name else "video/x-matroska" if has_video and "matroska" in format_name else "video/mp4" if has_video else "audio/mpeg" if "mp3" in format_name else "audio/mp4" if "mp4" in format_name else "audio/ogg" if "ogg" in format_name else "audio/mpeg"
    title = Path(urlparse(url).path).name or "Media langsung"
    PREVIEWS[preview_id] = {"path": str(path), "filename": title[:180], "mime_type": mime_type, "size": size, "duration": metadata["duration"], "expires_at": time.time() + PREVIEW_TTL_SECONDS}
    resolution = f"{video_stream['width']}×{video_stream['height']}" if video_stream.get("width") and video_stream.get("height") else None
    return {"id": preview_id, "title": title[:180], "mime_type": mime_type, "size": size,
            "duration": metadata["duration"], "format": format_name, "resolution": resolution,
            "video_codec": video_stream.get("codec_name"), "audio_codec": audio_stream.get("codec_name"),
            "formats": [{"container": format_name, "resolution": resolution, "size": size}],
            "metadata_available": True, "player_url": f"/api/previews/{preview_id}/media"}


@app.get("/api/previews/{preview_id}/media")
async def preview_media(preview_id: str):
    preview = PREVIEWS.get(preview_id)
    if not preview or preview["expires_at"] <= time.time():
        raise HTTPException(404, "Pratinjau sudah kedaluwarsa. Buat pratinjau baru.")
    path = Path(preview["path"]).resolve()
    if path.parent != UPLOAD_DIR.resolve() or not path.is_file():
        raise HTTPException(404, "File pratinjau tidak tersedia.")
    return FileResponse(path, media_type=preview["mime_type"], headers={"Content-Disposition": "inline", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.post("/api/jobs/upload", status_code=202)
async def upload_job(file: UploadFile = File(...), output: str = Form("mp3"), bitrate: int = Form(192), quality: str = Form("standard")):
    ensure_job_capacity()
    if output not in {"mp3", "mp4"}:
        raise HTTPException(400, "Format keluaran harus MP3 atau MP4.")
    if bitrate not in {128, 192, 256, 320}:
        raise HTTPException(400, "Bitrate harus 128, 192, 256, atau 320 kbps.")
    if quality not in {"high", "standard", "compact"}:
        raise HTTPException(400, "Kualitas video tidak didukung.")
    if not file.filename or Path(file.filename).name != file.filename:
        raise HTTPException(400, "Nama file tidak valid.")
    job = create_job(file.filename[:180], output, bitrate, quality)
    input_path = UPLOAD_DIR / f"{uuid.uuid4().hex}.upload"
    total = 0
    try:
        with input_path.open("wb") as target:
            while chunk := await file.read(1024 * 256):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, f"File melebihi batas upload {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
                target.write(chunk)
    except Exception:
        input_path.unlink(missing_ok=True)
        JOBS.pop(job["id"], None)
        raise
    finally:
        await file.close()
    if total == 0:
        input_path.unlink(missing_ok=True)
        JOBS.pop(job["id"], None)
        raise HTTPException(400, "File kosong.")
    start_job(job, input_path)
    return public_job(job)


@app.post("/api/jobs/file", status_code=202)
async def convert_file_job(file: UploadFile = File(...), output: str = Form(...), quality: str = Form("standard")):
    ensure_job_capacity()
    if quality not in {"high", "standard", "compact"}:
        raise HTTPException(400, "Kualitas konversi tidak didukung.")
    if not file.filename or Path(file.filename).name != file.filename:
        raise HTTPException(400, "Nama file tidak valid.")
    ext = Path(file.filename).suffix.lower()
    allowed = allowed_outputs_for_ext(ext)
    if not allowed:
        raise HTTPException(400, f"Format berkas '{ext or 'tanpa ekstensi'}' belum didukung. Gunakan PDF, DOCX, TXT, PNG, JPG, WebP, SVG, BMP, GIF, TIFF, atau ICO.")
    target = output.strip().lower()
    if target not in allowed:
        allowed_label = ", ".join(sorted(x.upper() for x in allowed))
        raise HTTPException(400, f"Berkas {ext.upper()} hanya dapat dikonversi ke: {allowed_label}.")

    job = create_job(file.filename[:180], target, 192, quality)
    input_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    total = 0
    try:
        with input_path.open("wb") as dest:
            while chunk := await file.read(1024 * 256):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, f"File melebihi batas upload {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
                dest.write(chunk)
    except Exception:
        input_path.unlink(missing_ok=True)
        JOBS.pop(job["id"], None)
        raise
    finally:
        await file.close()
    if total == 0:
        input_path.unlink(missing_ok=True)
        JOBS.pop(job["id"], None)
        raise HTTPException(400, "File kosong.")
    start_file_job(job, input_path, ext)
    return public_job(job)


@app.post("/api/convert/file")
async def convert_file_stateless(file: UploadFile = File(...), output: str = Form(...), quality: str = Form("standard")):
    """Stateless single-request image/document conversion for serverless environments."""
    if quality not in {"high", "standard", "compact"}:
        raise HTTPException(400, "Kualitas konversi tidak didukung.")
    if not file.filename or Path(file.filename).name != file.filename:
        raise HTTPException(400, "Nama file tidak valid.")
    ext = Path(file.filename).suffix.lower()
    allowed = allowed_outputs_for_ext(ext)
    if not allowed:
        raise HTTPException(400, f"Format berkas '{ext or 'tanpa ekstensi'}' belum didukung.")
    target = output.strip().lower()
    if target not in allowed:
        allowed_label = ", ".join(sorted(x.upper() for x in allowed))
        raise HTTPException(400, f"Berkas {ext.upper()} hanya dapat dikonversi ke: {allowed_label}.")

    req_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{req_id}{ext}"
    output_base = OUTPUT_DIR / req_id
    total = 0
    try:
        with input_path.open("wb") as dest:
            while chunk := await file.read(1024 * 256):
                total += len(chunk)
                if total > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, f"File melebihi batas upload {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
                dest.write(chunk)
    except Exception:
        input_path.unlink(missing_ok=True)
        raise
    finally:
        await file.close()

    if total == 0:
        input_path.unlink(missing_ok=True)
        raise HTTPException(400, "File kosong.")

    final_path: Path | None = None
    try:
        if ext in IMAGE_INPUT_EXTS:
            final_path, actual_ext = await asyncio.to_thread(_convert_image_sync, input_path, ext, output_base, target, quality)
        elif ext in DOC_INPUT_EXTS:
            final_path, actual_ext = await asyncio.to_thread(_convert_document_sync, input_path, ext, output_base, target, quality, None)
        else:
            raise HTTPException(400, f"Format berkas '{ext}' belum didukung.")
    except RuntimeError as error:
        input_path.unlink(missing_ok=True)
        if final_path:
            final_path.unlink(missing_ok=True)
        raise HTTPException(422, str(error))
    except Exception:
        input_path.unlink(missing_ok=True)
        if final_path:
            final_path.unlink(missing_ok=True)
        raise HTTPException(500, "Konversi berkas gagal diproses.")
    finally:
        input_path.unlink(missing_ok=True)

    if not final_path or not final_path.is_file() or final_path.stat().st_size == 0:
        if final_path:
            final_path.unlink(missing_ok=True)
        raise HTTPException(500, "Gagal menghasilkan file keluaran.")

    output_name = f"{clean_stem(file.filename)}.{actual_ext}"
    output_size = final_path.stat().st_size
    media_type = MIME_TYPES.get(actual_ext, "application/octet-stream")
    headers = {
        "Content-Disposition": _content_disposition(output_name),
        "Content-Length": str(output_size),
        "X-Output-Name": quote(output_name),
        "X-Output-Size": str(output_size),
        "X-Output-Kind": actual_ext,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    async def iter_output():
        try:
            with final_path.open("rb") as src:
                while chunk := src.read(256 * 1024):
                    yield chunk
        finally:
            final_path.unlink(missing_ok=True)

    return StreamingResponse(iter_output(), media_type=media_type, headers=headers)


@app.post("/api/pdf/merge")
async def merge_pdf_endpoint(
    files: list[UploadFile] = File(...),
    filename: str = Form("gabungan.pdf"),
):
    """Merge multiple uploaded PDF files in the provided order and stream back the combined PDF."""
    from .file_converter import clean_stem, merge_pdfs_sync

    if len(files) < 2:
        raise HTTPException(400, "Pilih minimal 2 file PDF untuk digabungkan.")
    if len(files) > 30:
        raise HTTPException(400, "Maksimal 30 file PDF sekaligus.")

    temp_inputs: list[Path] = []
    req_id = uuid.uuid4().hex
    output_path = OUTPUT_DIR / f"{req_id}_merged.pdf"
    total_bytes = 0
    max_total = 100 * 1024 * 1024

    try:
        for idx, upload in enumerate(files):
            ext = Path(upload.filename or "").suffix.lower()
            if ext != ".pdf":
                raise HTTPException(400, f"File '{upload.filename or idx + 1}' bukan PDF. Hanya file .pdf yang dapat digabungkan.")
            dest = UPLOAD_DIR / f"{req_id}_{idx}.pdf"
            temp_inputs.append(dest)
            file_bytes = 0
            try:
                with dest.open("wb") as out:
                    while chunk := await upload.read(256 * 1024):
                        file_bytes += len(chunk)
                        total_bytes += len(chunk)
                        if total_bytes > max_total:
                            raise HTTPException(413, "Total ukuran seluruh file PDF maksimal 100 MB.")
                        out.write(chunk)
            finally:
                await upload.close()
            if file_bytes == 0:
                raise HTTPException(400, f"File '{upload.filename or idx + 1}' kosong.")

        total_pages = await asyncio.to_thread(merge_pdfs_sync, temp_inputs, output_path)
    except HTTPException:
        output_path.unlink(missing_ok=True)
        raise
    except RuntimeError as error:
        output_path.unlink(missing_ok=True)
        raise HTTPException(422, str(error))
    except Exception:
        output_path.unlink(missing_ok=True)
        raise HTTPException(500, "Gagal menggabungkan file PDF.")
    finally:
        for p in temp_inputs:
            p.unlink(missing_ok=True)

    output_name = f"{clean_stem(filename or 'gabungan')}.pdf"
    output_size = output_path.stat().st_size
    headers = {
        "Content-Disposition": _content_disposition(output_name),
        "Content-Length": str(output_size),
        "X-Output-Name": quote(output_name),
        "X-Output-Size": str(output_size),
        "X-Output-Kind": "pdf",
        "X-Total-Pages": str(total_pages),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    async def iter_merged():
        try:
            with output_path.open("rb") as src:
                while chunk := src.read(256 * 1024):
                    yield chunk
        finally:
            output_path.unlink(missing_ok=True)

    return StreamingResponse(iter_merged(), media_type="application/pdf", headers=headers)


@app.post("/api/pdf/preview")
async def preview_pdf_endpoint(
    file: UploadFile = File(...),
    page: int = Form(1),
):
    """Render a single PDF page to PNG data URL for interactive signature placement."""
    from .file_converter import render_pdf_page_preview_sync

    ext = Path(file.filename or "").suffix.lower()
    if ext != ".pdf":
        await file.close()
        raise HTTPException(400, "Pilih file PDF (.pdf) untuk ditandatangani.")

    req_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{req_id}_prev.pdf"
    total = 0
    max_bytes = 50 * 1024 * 1024
    try:
        with input_path.open("wb") as out:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(413, "Ukuran file PDF maksimal 50 MB.")
                out.write(chunk)
    finally:
        await file.close()

    if total == 0:
        input_path.unlink(missing_ok=True)
        raise HTTPException(400, "File PDF kosong.")

    try:
        return await asyncio.to_thread(render_pdf_page_preview_sync, input_path, page)
    except RuntimeError as error:
        raise HTTPException(422, str(error))
    except Exception:
        raise HTTPException(500, "Gagal memuat pratinjau halaman PDF.")
    finally:
        input_path.unlink(missing_ok=True)


@app.post("/api/pdf/sign")
async def sign_pdf_endpoint(
    file: UploadFile = File(...),
    signature: UploadFile = File(...),
    page: int = Form(1),
    x: float = Form(0.62),
    y: float = Form(0.76),
    width: float = Form(0.26),
    height: float = Form(0.11),
):
    """Stamp a digital signature image onto the chosen page/coordinates of a PDF and return it."""
    from .file_converter import clean_stem, sign_pdf_sync

    ext = Path(file.filename or "").suffix.lower()
    if ext != ".pdf":
        await file.close()
        await signature.close()
        raise HTTPException(400, "File dokumen harus berformat .pdf.")

    req_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{req_id}_sign_in.pdf"
    output_path = OUTPUT_DIR / f"{req_id}_signed.pdf"
    total = 0
    max_bytes = 50 * 1024 * 1024
    try:
        with input_path.open("wb") as out:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(413, "Ukuran file PDF maksimal 50 MB.")
                out.write(chunk)
        sig_bytes = await signature.read(5 * 1024 * 1024 + 1)
        if len(sig_bytes) > 5 * 1024 * 1024:
            raise HTTPException(413, "Ukuran gambar tanda tangan maksimal 5 MB.")
    finally:
        await file.close()
        await signature.close()

    if total == 0:
        input_path.unlink(missing_ok=True)
        raise HTTPException(400, "File PDF kosong.")

    try:
        await asyncio.to_thread(sign_pdf_sync, input_path, sig_bytes, output_path, page, x, y, width, height)
    except RuntimeError as error:
        output_path.unlink(missing_ok=True)
        raise HTTPException(422, str(error))
    except Exception:
        output_path.unlink(missing_ok=True)
        raise HTTPException(500, "Gagal menempelkan tanda tangan ke PDF.")
    finally:
        input_path.unlink(missing_ok=True)

    output_name = f"{clean_stem(file.filename or 'dokumen')}-ttd.pdf"
    output_size = output_path.stat().st_size
    headers = {
        "Content-Disposition": _content_disposition(output_name),
        "Content-Length": str(output_size),
        "X-Output-Name": quote(output_name),
        "X-Output-Size": str(output_size),
        "X-Output-Kind": "pdf",
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    async def iter_signed():
        try:
            with output_path.open("rb") as src:
                while chunk := src.read(256 * 1024):
                    yield chunk
        finally:
            output_path.unlink(missing_ok=True)

    return StreamingResponse(iter_signed(), media_type="application/pdf", headers=headers)


@app.post("/api/compress")
async def compress_file_endpoint(
    file: UploadFile = File(...),
    level: str = Form("balanced"),
    target_kb: int = Form(0),
):
    """Compress PDF, images, Office docs (.docx/.pptx/.xlsx), SVG, or pack other documents into ZIP."""
    from .file_converter import MIME_TYPES, clean_stem, compress_file_sync

    safe_level = level if level in {"light", "balanced", "strong"} else "balanced"
    safe_target_kb = target_kb if target_kb and target_kb >= 20 else None
    orig_name = file.filename or "dokumen"
    ext = Path(orig_name).suffix.lower()
    req_id = uuid.uuid4().hex
    input_path = UPLOAD_DIR / f"{req_id}_cmp{ext or '.bin'}"
    output_base = OUTPUT_DIR / f"{req_id}_cmp_out"
    max_bytes = 50 * 1024 * 1024
    total = 0

    try:
        with input_path.open("wb") as out:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(413, "Ukuran berkas maksimal 50 MB untuk kompresi instan.")
                out.write(chunk)
    finally:
        await file.close()

    if total == 0:
        input_path.unlink(missing_ok=True)
        raise HTTPException(400, "File kosong.")

    final_path: Path | None = None
    try:
        final_path, actual_ext = await asyncio.to_thread(
            compress_file_sync, input_path, orig_name, output_base, safe_level, safe_target_kb
        )
    except RuntimeError as error:
        if final_path:
            final_path.unlink(missing_ok=True)
        raise HTTPException(422, str(error))
    except Exception:
        if final_path:
            final_path.unlink(missing_ok=True)
        raise HTTPException(500, "Gagal mengompres file.")
    finally:
        input_path.unlink(missing_ok=True)

    if not final_path or not final_path.is_file() or final_path.stat().st_size == 0:
        if final_path:
            final_path.unlink(missing_ok=True)
        raise HTTPException(500, "Gagal menghasilkan file terkompresi.")

    output_size = final_path.stat().st_size
    saved_pct = max(0, round((1.0 - (output_size / total)) * 100)) if total > 0 else 0
    output_name = f"{clean_stem(orig_name)}-kompres.{actual_ext}"
    media_type = MIME_TYPES.get(
        actual_ext,
        {
            "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }.get(actual_ext, "application/octet-stream"),
    )
    headers = {
        "Content-Disposition": _content_disposition(output_name),
        "Content-Length": str(output_size),
        "X-Output-Name": quote(output_name),
        "X-Original-Size": str(total),
        "X-Output-Size": str(output_size),
        "X-Saved-Percent": str(saved_pct),
        "X-Output-Kind": actual_ext,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    async def iter_compressed():
        try:
            with final_path.open("rb") as src:
                while chunk := src.read(256 * 1024):
                    yield chunk
        finally:
            final_path.unlink(missing_ok=True)

    return StreamingResponse(iter_compressed(), media_type=media_type, headers=headers)


@app.post("/api/pdf/from-images")
async def images_to_pdf_endpoint(
    files: list[UploadFile] = File(...),
    page_size: str = Form("a4"),
    filename: str = Form("gambar-ke-pdf.pdf"),
):
    """Convert 1..50 uploaded images (JPG/JPEG/PNG/WebP/BMP/GIF/TIFF/SVG) into a single PDF."""
    from .file_converter import IMAGE_INPUT_EXTS, clean_stem, images_to_pdf_sync

    if not files:
        raise HTTPException(400, "Pilih minimal 1 gambar untuk diubah ke PDF.")
    if len(files) > 50:
        raise HTTPException(400, "Maksimal 50 gambar dapat digabungkan ke PDF sekaligus.")

    safe_size = page_size if page_size in {"a4", "original"} else "a4"
    req_id = uuid.uuid4().hex
    temp_inputs: list[Path] = []
    output_path = OUTPUT_DIR / f"{req_id}_img2pdf.pdf"
    total_bytes = 0
    max_total = 100 * 1024 * 1024

    try:
        for idx, upload in enumerate(files):
            ext = Path(upload.filename or "").suffix.lower()
            if ext not in IMAGE_INPUT_EXTS:
                raise HTTPException(400, f"File '{upload.filename or idx + 1}' bukan format gambar yang didukung (JPG, PNG, WebP, SVG, BMP, GIF, TIFF).")
            dest = UPLOAD_DIR / f"{req_id}_img_{idx}{ext}"
            temp_inputs.append(dest)
            file_bytes = 0
            try:
                with dest.open("wb") as out:
                    while chunk := await upload.read(256 * 1024):
                        file_bytes += len(chunk)
                        total_bytes += len(chunk)
                        if total_bytes > max_total:
                            raise HTTPException(413, "Total ukuran seluruh gambar maksimal 100 MB.")
                        out.write(chunk)
            finally:
                await upload.close()
            if file_bytes == 0:
                raise HTTPException(400, f"Gambar '{upload.filename or idx + 1}' kosong.")

        total_pages = await asyncio.to_thread(images_to_pdf_sync, temp_inputs, output_path, safe_size)
    except HTTPException:
        output_path.unlink(missing_ok=True)
        raise
    except RuntimeError as error:
        output_path.unlink(missing_ok=True)
        raise HTTPException(422, str(error))
    except Exception:
        output_path.unlink(missing_ok=True)
        raise HTTPException(500, "Gagal mengubah gambar menjadi PDF.")
    finally:
        for p in temp_inputs:
            p.unlink(missing_ok=True)

    output_name = f"{clean_stem(filename or 'gambar-ke-pdf')}.pdf"
    output_size = output_path.stat().st_size
    headers = {
        "Content-Disposition": _content_disposition(output_name),
        "Content-Length": str(output_size),
        "X-Output-Name": quote(output_name),
        "X-Output-Size": str(output_size),
        "X-Output-Kind": "pdf",
        "X-Total-Pages": str(total_pages),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    async def iter_pdf():
        try:
            with output_path.open("rb") as src:
                while chunk := src.read(256 * 1024):
                    yield chunk
        finally:
            output_path.unlink(missing_ok=True)

    return StreamingResponse(iter_pdf(), media_type="application/pdf", headers=headers)


async def _stream_temp_file(path: Path, output_name: str, media_type: str, extra_headers: dict[str, str] | None = None) -> StreamingResponse:
    size = path.stat().st_size
    headers = {
        "Content-Disposition": _content_disposition(output_name),
        "Content-Length": str(size),
        "X-Output-Name": quote(output_name),
        "X-Output-Size": str(size),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }
    if extra_headers:
        headers.update(extra_headers)

    async def _gen():
        try:
            with path.open("rb") as src:
                while chunk := src.read(256 * 1024):
                    yield chunk
        finally:
            path.unlink(missing_ok=True)

    return StreamingResponse(_gen(), media_type=media_type, headers=headers)


@app.post("/api/pdf/organize")
async def organize_pdf_endpoint(
    file: UploadFile = File(...),
    mode: str = Form("extract"),
    pages: str = Form(""),
    rotate: int = Form(0),
):
    """Split/extract, delete, or rotate pages inside a PDF."""
    from .file_converter import clean_stem, organize_pdf_sync

    if Path(file.filename or "").suffix.lower() != ".pdf":
        await file.close()
        raise HTTPException(400, "File harus berformat .pdf.")
    req_id = uuid.uuid4().hex
    inp = UPLOAD_DIR / f"{req_id}_org.pdf"
    out = OUTPUT_DIR / f"{req_id}_org_out.pdf"
    total = 0
    try:
        with inp.open("wb") as fh:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > 50 * 1024 * 1024:
                    raise HTTPException(413, "Ukuran PDF maksimal 50 MB.")
                fh.write(chunk)
    finally:
        await file.close()
    if total == 0:
        inp.unlink(missing_ok=True)
        raise HTTPException(400, "File PDF kosong.")
    try:
        total_pages = await asyncio.to_thread(organize_pdf_sync, inp, out, mode, pages, rotate)
    except RuntimeError as err:
        out.unlink(missing_ok=True)
        raise HTTPException(422, str(err))
    finally:
        inp.unlink(missing_ok=True)
    suffix = "putar" if mode == "rotate" else ("hapus-hal" if mode == "delete" else "pisah")
    return await _stream_temp_file(out, f"{clean_stem(file.filename or 'dokumen')}-{suffix}.pdf", "application/pdf", {"X-Total-Pages": str(total_pages)})


@app.post("/api/pdf/protect")
async def protect_pdf_endpoint(
    file: UploadFile = File(...),
    action: str = Form("lock"),
    password: str = Form(...),
):
    """Lock a PDF with AES-256 password or unlock a protected PDF using its password."""
    from .file_converter import clean_stem, protect_unlock_pdf_sync

    if Path(file.filename or "").suffix.lower() != ".pdf":
        await file.close()
        raise HTTPException(400, "File harus berformat .pdf.")
    req_id = uuid.uuid4().hex
    inp = UPLOAD_DIR / f"{req_id}_sec.pdf"
    out = OUTPUT_DIR / f"{req_id}_sec_out.pdf"
    total = 0
    try:
        with inp.open("wb") as fh:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > 50 * 1024 * 1024:
                    raise HTTPException(413, "Ukuran PDF maksimal 50 MB.")
                fh.write(chunk)
    finally:
        await file.close()
    if total == 0:
        inp.unlink(missing_ok=True)
        raise HTTPException(400, "File PDF kosong.")
    try:
        await asyncio.to_thread(protect_unlock_pdf_sync, inp, out, action, password)
    except RuntimeError as err:
        out.unlink(missing_ok=True)
        raise HTTPException(422, str(err))
    finally:
        inp.unlink(missing_ok=True)
    suffix = "terbuka" if action == "unlock" else "terkunci"
    return await _stream_temp_file(out, f"{clean_stem(file.filename or 'dokumen')}-{suffix}.pdf", "application/pdf")


@app.post("/api/pdf/watermark")
async def watermark_pdf_endpoint(
    file: UploadFile = File(...),
    text: str = Form(""),
    page_numbers: str = Form("false"),
):
    """Stamp text watermark and/or page numbers onto a PDF."""
    from .file_converter import clean_stem, watermark_pdf_sync

    if Path(file.filename or "").suffix.lower() != ".pdf":
        await file.close()
        raise HTTPException(400, "File harus berformat .pdf.")
    req_id = uuid.uuid4().hex
    inp = UPLOAD_DIR / f"{req_id}_wm.pdf"
    out = OUTPUT_DIR / f"{req_id}_wm_out.pdf"
    total = 0
    try:
        with inp.open("wb") as fh:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > 50 * 1024 * 1024:
                    raise HTTPException(413, "Ukuran PDF maksimal 50 MB.")
                fh.write(chunk)
    finally:
        await file.close()
    if total == 0:
        inp.unlink(missing_ok=True)
        raise HTTPException(400, "File PDF kosong.")
    add_nums = str(page_numbers).lower() in {"1", "true", "yes", "on"}
    try:
        total_pages = await asyncio.to_thread(watermark_pdf_sync, inp, out, text, add_nums)
    except RuntimeError as err:
        out.unlink(missing_ok=True)
        raise HTTPException(422, str(err))
    finally:
        inp.unlink(missing_ok=True)
    return await _stream_temp_file(out, f"{clean_stem(file.filename or 'dokumen')}-watermark.pdf", "application/pdf", {"X-Total-Pages": str(total_pages)})


@app.post("/api/image/resize")
async def resize_image_endpoint(
    file: UploadFile = File(...),
    preset: str = Form("3x4"),
    width: int = Form(0),
    height: int = Form(0),
    output: str = Form("jpg"),
):
    """Resize & smart center-crop images (Pas Foto 3x4/4x6/2x3, 1080x1080, HD, or custom px)."""
    from .file_converter import IMAGE_INPUT_EXTS, MIME_TYPES, clean_stem, resize_image_sync

    ext = Path(file.filename or "").suffix.lower()
    if ext not in IMAGE_INPUT_EXTS:
        await file.close()
        raise HTTPException(400, "Format gambar tidak didukung.")
    req_id = uuid.uuid4().hex
    inp = UPLOAD_DIR / f"{req_id}_rsz{ext}"
    out_base = OUTPUT_DIR / f"{req_id}_rsz_out"
    total = 0
    try:
        with inp.open("wb") as fh:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > 30 * 1024 * 1024:
                    raise HTTPException(413, "Ukuran gambar maksimal 30 MB.")
                fh.write(chunk)
    finally:
        await file.close()
    if total == 0:
        inp.unlink(missing_ok=True)
        raise HTTPException(400, "File gambar kosong.")
    out_path: Path | None = None
    try:
        out_path, actual_ext = await asyncio.to_thread(resize_image_sync, inp, file.filename or "foto", out_base, preset, width, height, output)
    except RuntimeError as err:
        if out_path:
            out_path.unlink(missing_ok=True)
        raise HTTPException(422, str(err))
    finally:
        inp.unlink(missing_ok=True)
    tag = preset if preset in {"3x4", "4x6", "2x3", "ig_square", "hd"} else f"{width}x{height}"
    return await _stream_temp_file(out_path, f"{clean_stem(file.filename or 'foto')}-{tag}.{actual_ext}", MIME_TYPES.get(actual_ext, "image/jpeg"))


@app.post("/api/media/tool")
async def media_tool_endpoint(
    file: UploadFile = File(...),
    target: str = Form("mp3"),
    preset: str = Form("whatsapp"),
    start_sec: str = Form(""),
    end_sec: str = Form(""),
):
    """Stateless FFmpeg tool: audio formats (wav/m4a/ogg/mp3), video->gif, trim, and video compression."""
    from .file_converter import clean_stem

    allowed_targets = {"mp3", "wav", "m4a", "ogg", "gif", "compress_mp4", "mp4"}
    if target not in allowed_targets:
        await file.close()
        raise HTTPException(400, "Format tujuan media tidak didukung.")

    req_id = uuid.uuid4().hex
    ext = Path(file.filename or "").suffix.lower() or ".mp4"
    inp = UPLOAD_DIR / f"{req_id}_mt{ext}"
    out_ext = "mp4" if target in {"compress_mp4", "mp4"} else target
    out = OUTPUT_DIR / f"{req_id}_mt_out.{out_ext}"
    total = 0
    try:
        with inp.open("wb") as fh:
            while chunk := await file.read(256 * 1024):
                total += len(chunk)
                if total > 100 * 1024 * 1024:
                    raise HTTPException(413, "Ukuran berkas media maksimal 100 MB untuk alat cepat.")
                fh.write(chunk)
    finally:
        await file.close()
    if total == 0:
        inp.unlink(missing_ok=True)
        raise HTTPException(400, "File media kosong.")

    def _parse_sec(val: str) -> float | None:
        raw = (val or "").strip()
        if not raw:
            return None
        try:
            if ":" in raw:
                parts = [float(p) for p in raw.split(":")]
                if len(parts) == 2:
                    return max(0.0, parts[0] * 60 + parts[1])
                if len(parts) == 3:
                    return max(0.0, parts[0] * 3600 + parts[1] * 60 + parts[2])
            return max(0.0, float(raw))
        except ValueError:
            raise HTTPException(400, "Format waktu potong tidak valid. Gunakan detik (mis. 15) atau menit:detik (mis. 01:30).")

    s_sec = _parse_sec(start_sec)
    e_sec = _parse_sec(end_sec)
    if s_sec is not None and e_sec is not None and e_sec <= s_sec:
        inp.unlink(missing_ok=True)
        raise HTTPException(400, "Waktu akhir harus lebih besar dari waktu mulai.")

    cmd = [FFMPEG, "-hide_banner", "-loglevel", "error", "-y"]
    if s_sec is not None:
        cmd.extend(["-ss", f"{s_sec:.2f}"])
    cmd.extend(["-i", str(inp)])
    if e_sec is not None:
        dur = e_sec - (s_sec or 0.0)
        cmd.extend(["-t", f"{dur:.2f}"])

    if target == "mp3":
        cmd.extend(["-vn", "-c:a", "libmp3lame", "-b:a", "192k", str(out)])
    elif target == "wav":
        cmd.extend(["-vn", "-c:a", "pcm_s16le", str(out)])
    elif target == "m4a":
        cmd.extend(["-vn", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out)])
    elif target == "ogg":
        cmd.extend(["-vn", "-c:a", "libvorbis", "-q:a", "5", str(out)])
    elif target == "gif":
        cmd.extend([
            "-vf", "fps=12,scale=480:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
            "-loop", "0", str(out),
        ])
    elif target == "compress_mp4":
        if preset == "whatsapp":
            vf, crf, ab = "scale='min(854,iw)':-2", "30", "96k"
        elif preset == "light":
            vf, crf, ab = "scale='min(1920,iw)':-2", "24", "128k"
        else:
            vf, crf, ab = "scale='min(1280,iw)':-2", "27", "112k"
        cmd.extend(["-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", crf, "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", ab, "-movflags", "+faststart", str(out)])
    else:
        cmd.extend(["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)])

    try:
        proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        _, stderr = await asyncio.wait_for(proc.communicate(), timeout=240)
        if proc.returncode != 0 or not out.is_file() or out.stat().st_size == 0:
            err_msg = stderr.decode("utf-8", "ignore").strip()[-180:]
            out.unlink(missing_ok=True)
            raise HTTPException(422, err_msg or "Gagal memproses file media.")
    except asyncio.TimeoutError:
        out.unlink(missing_ok=True)
        raise HTTPException(504, "Proses media melebihi batas waktu.")
    finally:
        inp.unlink(missing_ok=True)

    mime_map = {
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "m4a": "audio/mp4",
        "ogg": "audio/ogg",
        "gif": "image/gif",
        "mp4": "video/mp4",
    }
    saved_pct = max(0, round((1.0 - (out.stat().st_size / total)) * 100)) if total > 0 else 0
    suffix = "kompres" if target == "compress_mp4" else out_ext
    return await _stream_temp_file(
        out,
        f"{clean_stem(file.filename or 'media')}-{suffix}.{out_ext}",
        mime_map.get(out_ext, "application/octet-stream"),
        {"X-Original-Size": str(total), "X-Saved-Percent": str(saved_pct)},
    )


@app.post("/api/jobs/download", status_code=202)
@app.post("/api/jobs/convert", status_code=202)
@app.post("/api/jobs/url", status_code=202, include_in_schema=False)
async def url_job(request: UrlJobRequest):
    ensure_job_capacity()
    if request.output not in {"mp4", "mp3"} or request.bitrate not in {128, 192, 256, 320} or request.quality not in {"high", "standard", "compact"}:
        raise HTTPException(400, "Format atau bitrate tidak didukung.")
    if request.preview_id:
        preview = PREVIEWS.pop(request.preview_id, None)
        if not preview or preview["expires_at"] <= time.time():
            if preview:
                Path(preview["path"]).unlink(missing_ok=True)
            raise HTTPException(404, "Pratinjau tidak tersedia lagi. Buat pratinjau baru.")
        input_path = Path(preview["path"]).resolve()
        if input_path.parent != UPLOAD_DIR.resolve() or not input_path.is_file():
            raise HTTPException(404, "File media pratinjau tidak tersedia.")
        job = create_job(preview["filename"], request.output, request.bitrate, request.quality)
        start_job(job, input_path)
        return public_job(job)
    if not request.url or not request.url.strip():
        raise HTTPException(400, "Masukkan URL HTTPS langsung ke file media atau buat pratinjau terlebih dahulu.")
    url_value = request.url.strip()
    resolution = classify_url(url_value)
    provider = get_platform_provider(url_value)
    if YT_DLP_ENABLED and provider is not None and resolution.status != "invalid_url" and not graph_configured(provider):
        return await start_youtube_job(request, provider.name)
    platform_info = await inspect_platform_source(url_value)
    if platform_info is not None:
        url = platform_info.get("_media_url")
        if not url:
            raise HTTPException(422, {"code": platform_info.get("status", "embed_only"), "message": platform_info.get("message"), "next_step": platform_info.get("next_step")})
        url = validate_public_url(url)
    else:
        if not resolution.can_process:
            raise HTTPException(422, {"code": resolution.status, "message": resolution.message, "next_step": resolution.next_step})
        url = validate_public_url(url_value)
    path = urlparse(url).path
    name = Path(path).name[:140] or "media"
    job = create_job(name, request.output, request.bitrate, request.quality)
    job["stage"] = "Menunggu proses"
    async def fetch_and_process():
        input_path = UPLOAD_DIR / f"{uuid.uuid4().hex}.source"
        job["_input_path"] = str(input_path)
        try:
            await fetch_direct_media(url, input_path, job["id"])
            TASKS[job["id"]] = asyncio.create_task(run_job(job["id"], input_path))
            await TASKS[job["id"]]
        except asyncio.CancelledError:
            input_path.unlink(missing_ok=True)
            raise
        except Exception as error:
            input_path.unlink(missing_ok=True)
            if isinstance(error, HTTPException) and isinstance(error.detail, dict):
                detail = error.detail
                message = " ".join(part for part in (detail.get("message"), detail.get("next_step")) if part)
                update_job(job["id"], status="failed", stage="Gagal", message=message or "Sumber media gagal diproses.", error_code=detail.get("code"), next_step=detail.get("next_step"))
            else:
                message = error.detail if isinstance(error, HTTPException) else "Sumber media tidak dapat diakses atau ditolak oleh validasi keamanan."
                update_job(job["id"], status="failed", stage="Gagal", message=str(message))
    TASKS[job["id"]] = asyncio.create_task(fetch_and_process())
    return public_job(job)


def graph_configured(provider) -> bool:
    """Instagram/Facebook with an official Graph API token keep using the authorized path."""
    if provider.name == "Instagram":
        return bool(os.getenv("META_INSTAGRAM_ACCESS_TOKEN", "").strip() and os.getenv("META_INSTAGRAM_USER_ID", "").strip())
    if provider.name == "Facebook":
        return bool(os.getenv("META_GRAPH_ACCESS_TOKEN", "").strip())
    return False


async def start_youtube_job(request: UrlJobRequest, platform: str = "YouTube") -> dict:
    job = create_job(platform, request.output, request.bitrate, request.quality)
    update_job(job["id"], status="processing", stage=f"Mengunduh dari {platform}", progress=0, message="Mengambil video dengan yt-dlp.")
    url_value = (request.url or "").strip()

    async def fetch_and_process():
        input_path = None
        try:
            input_path = await ytdlp.download(
                url_value,
                request.output,
                request.quality,
                lambda pct: update_job(job["id"], progress=pct),
                on_title=lambda title: job.update(filename=title[:180]) if title else None,
            )
            job["_input_path"] = str(input_path)
            TASKS[job["id"]] = asyncio.create_task(run_job(job["id"], input_path))
            await TASKS[job["id"]]
        except asyncio.CancelledError:
            if input_path:
                input_path.unlink(missing_ok=True)
            raise
        except Exception as error:
            if input_path:
                input_path.unlink(missing_ok=True)
            message = str(error) if isinstance(error, RuntimeError) else f"Video {platform} gagal diproses."
            update_job(job["id"], status="failed", stage="Gagal", message=message)
    TASKS[job["id"]] = asyncio.create_task(fetch_and_process())
    return public_job(job)


@app.get("/api/jobs")
async def recent_jobs():
    mine = [job for job in JOBS.values() if job.get("_owner") == OWNER.get()]
    return [public_job(job) for job in sorted(mine, key=lambda item: item["created_at"], reverse=True)[:30]]


@app.get("/api/jobs/{job_id}")
async def get_job(job_id: str):
    job = owned_job(job_id)
    if not job:
        raise HTTPException(404, "Pekerjaan tidak ditemukan atau sudah kedaluwarsa.")
    return public_job(job)


@app.get("/api/jobs/{job_id}/download")
async def download_job(job_id: str):
    job = owned_job(job_id)
    if not job or job.get("status") != "completed" or not job.get("_output_path"):
        raise HTTPException(404, "Hasil belum tersedia atau sudah kedaluwarsa.")
    path = Path(job["_output_path"]).resolve()
    if path.parent != OUTPUT_DIR.resolve() or not path.is_file():
        raise HTTPException(404, "File hasil tidak tersedia.")
    media_type = job.get("_media_type") or MIME_TYPES.get(job["output_kind"], "application/octet-stream")
    return FileResponse(path, filename=job["output_name"], media_type=media_type)


@app.delete("/api/jobs/{job_id}", status_code=204)
async def remove_job(job_id: str):
    if not owned_job(job_id) or not await delete_job(job_id):
        raise HTTPException(404, "Pekerjaan tidak ditemukan.")


@app.post("/api/jobs/{job_id}/cancel")
async def cancel_job_endpoint(job_id: str):
    if not owned_job(job_id) or not await cancel_job(job_id):
        job = owned_job(job_id)
        if not job:
            raise HTTPException(404, "Pekerjaan tidak ditemukan.")
        raise HTTPException(409, "Pekerjaan sudah selesai atau tidak dapat dibatalkan.")
    return public_job(JOBS[job_id])


# Terakhir: rute satu-segmen ini tidak boleh menimpa rute lain.
@app.api_route("/{slug}", methods=["GET", "HEAD"], include_in_schema=False)
async def content_page(slug: str, request: Request):
    host = request.headers.get("host")
    body = pages.render_home(slug, host) if slug in pages.HOME_PAGES else pages.render_static(slug, host)
    if body is None:
        raise HTTPException(404, "Halaman tidak ditemukan.")
    return HTMLResponse(body, headers={"Cache-Control": "no-cache"})
