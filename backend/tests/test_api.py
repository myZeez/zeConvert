import subprocess
import time
from pathlib import Path
import shutil
import json

import pytest
from fastapi.testclient import TestClient

from backend.config import FFMPEG, FFPROBE, UPLOAD_DIR
from backend.main import app


def media_tools_available():
    for tool in (FFMPEG, FFPROBE):
        try:
            subprocess.run([tool, "-version"], capture_output=True, timeout=5, check=True)
        except (OSError, subprocess.SubprocessError):
            return False
    return True


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def make_sample_video(path: Path):
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:d=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-shortest", "-c:v", "libx264", "-c:a", "aac", str(path),
    ], check=True, timeout=30)


def make_non_mp4_codecs_video(path: Path):
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:d=1",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
        "-shortest", "-c:v", "mpeg4", "-c:a", "libmp3lame", str(path),
    ], check=True, timeout=30)


def wait_for_job(client, job_id, timeout=90):
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200
        job = response.json()
        if job["status"] in {"completed", "failed", "canceled"}:
            return job
        time.sleep(0.2)
    pytest.fail("Pekerjaan tidak selesai sebelum timeout")


def test_health_endpoint(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_media_api_exposes_separate_classify_inspect_resolve_and_job_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    for path in ("/api/media/classify", "/api/media/inspect", "/api/media/resolve", "/api/jobs/download", "/api/jobs/convert", "/api/jobs/{job_id}/download"):
        assert path in paths


def test_frontend_is_served(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "zeConvert" in response.text


@pytest.mark.parametrize(("url", "provider", "status", "can_process"), [
    ("https://www.youtube.com/watch?v=abcdefghijk", "YouTube", "embed_only", False),
    ("https://www.instagram.com/reel/ABC_123/", "Instagram", "embed_only", False),
    ("https://www.facebook.com/watch/?v=12345", "Facebook", "embed_only", False),
    ("https://cdn.example.test/video.mp4", "direct_media", "requires_validation", True),
    ("https://127.0.0.1/private.mp4", "direct_media", "blocked", False),
    ("not-a-url", "none", "invalid_url", False),
])
def test_provider_resolution(client, url, provider, status, can_process, monkeypatch):
    if provider in {"YouTube", "Instagram", "Facebook"}:
        async def fake_inspect(url):
            return {"provider": provider, "status": status, "can_process": can_process, "source_type": "platform_page"}
        monkeypatch.setattr("backend.main.inspect_platform_source", fake_inspect)
    response = client.post("/api/media/classify", json={"url": url})
    assert response.status_code == 200
    result = response.json()
    assert result["provider"] == provider
    assert result["status"] == status
    assert result["can_process"] is can_process


def test_resolve_requires_a_verified_source_before_reporting_candidate(client, monkeypatch):
    async def verified(url):
        return {"status": "accessible", "mime_type": "video/mp4", "size": 1234,
                "filename": "clip.mp4", "duration": None, "resolution": None,
                "video_codec": None, "audio_codec": None, "formats": [],
                "metadata_available": False, "message": "Header media terdeteksi."}

    monkeypatch.setattr("backend.main.inspect_direct_media", verified)
    result = client.post("/api/media/resolve", json={"url": "https://cdn.example.test/clip.mp4"}).json()
    assert result["status"] == "accessible"
    assert result["can_process"] is True
    assert result["source"] == {"kind": "direct_url", "access": "candidate", "verification": "headers_verified", "reference": "server_managed"}


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=abcdefghijk",
    "https://www.instagram.com/reel/ABC_123/",
    "https://www.facebook.com/watch/?v=12345",
])
def test_platform_media_info_does_not_claim_file_access(client, url, monkeypatch):
    async def fake_inspect(url):
        return {"status": "embed_only", "metadata_available": False, "can_process": False,
                "provider": "platform", "formats": [], "message": "No authorized media source."}

    monkeypatch.setattr("backend.main.inspect_platform_source", fake_inspect)
    result = client.post("/api/media/info", json={"url": url}).json()
    assert result["status"] == "embed_only"
    assert result["metadata_available"] is False
    assert result["formats"] == []


def test_direct_media_info_uses_headers_without_downloading(client, monkeypatch):
    async def fake_inspect(url):
        return {"status": "accessible", "mime_type": "video/mp4", "size": 1234,
                "filename": "clip.mp4", "duration": None, "resolution": None,
                "video_codec": None, "audio_codec": None, "formats": [],
                "metadata_available": False, "message": "Header media terdeteksi."}

    monkeypatch.setattr("backend.main.inspect_direct_media", fake_inspect)
    result = client.post("/api/media/info", json={"url": "https://cdn.example.test/clip.mp4"}).json()
    assert result["status"] == "accessible"
    assert result["mime_type"] == "video/mp4"
    assert result["size"] == 1234
    assert result["duration"] is None


def test_auth_required_source_has_specific_info_status(client, monkeypatch):
    from fastapi import HTTPException

    async def auth_required(url):
        raise HTTPException(403, {"code": "source_requires_auth", "message": "Sumber meminta autentikasi.", "next_step": "Unggah file hasil ekspor resmi."})

    monkeypatch.setattr("backend.main.inspect_direct_media", auth_required)
    result = client.post("/api/media/info", json={"url": "https://cdn.example.test/locked.mp4"}).json()
    assert result["status"] == "source_requires_auth"
    assert result["can_process"] is False
    assert result["next_step"]


def test_authorized_facebook_graph_source_is_verified_before_processing(client, monkeypatch):
    monkeypatch.setenv("META_GRAPH_ACCESS_TOKEN", "test-only-token")

    async def fake_graph(video_id, *, params, token):
        assert video_id == "12345"
        assert token == "test-only-token"
        return {"id": video_id, "source": "https://cdn.example.test/authorized.mp4", "description": "Owned video"}

    async def verify_file(url):
        assert url == "https://cdn.example.test/authorized.mp4"
        return {"status": "accessible", "mime_type": "video/mp4", "size": 2048,
                "formats": [{"container": "video/mp4", "size": 2048}], "metadata_available": False,
                "message": "Verified"}

    monkeypatch.setattr("backend.providers.facebook.graph_get", fake_graph)
    monkeypatch.setattr("backend.main.inspect_direct_media", verify_file)
    response = client.post("/api/media/info", json={"url": "https://www.facebook.com/watch/?v=12345"})
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "media_available"
    assert result["can_process"] is True
    assert result["media_access"] == "authorized_api_source_verified"
    assert result["size"] == 2048
    assert "_media_url" not in result


@pytest.mark.parametrize("url", [
    "https://www.youtube.com/watch?v=abcdefghijk",
    "https://www.instagram.com/p/ABC_123/",
    "https://www.facebook.com/watch/?v=12345",
])
def test_platform_pages_are_embed_only_not_sent_to_ffmpeg(client, url, monkeypatch):
    async def unavailable_official_source(url):
        return {"status": "embed_only", "can_process": False, "message": "No authorized media source.", "next_step": "Upload an export.", "_media_url": None}

    monkeypatch.setattr("backend.main.inspect_platform_source", unavailable_official_source)
    monkeypatch.setattr("backend.main.YT_DLP_ENABLED", False)
    response = client.post("/api/jobs/url", json={"url": url, "output": "mp4"})
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "embed_only"
    assert "authorized media source" in detail["message"]
    assert detail["next_step"]


@pytest.mark.parametrize("url", ["http://example.com/video.mp4", "https://localhost/video.mp4", "https://127.0.0.1/video.mp4"])
def test_invalid_or_private_media_url_is_rejected(client, url):
    response = client.post("/api/jobs/url", json={"url": url, "output": "mp4"})
    assert response.status_code in (400, 422)


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_direct_media_preview_then_convert_to_mp4(client, tmp_path, monkeypatch):
    source = tmp_path / "direct-source.mp4"
    make_sample_video(source)

    async def fake_fetch(url, destination, job_id):
        shutil.copyfile(source, destination)
        return "video/mp4", destination.stat().st_size

    monkeypatch.setattr("backend.main.fetch_direct_media", fake_fetch)
    preview = client.post("/api/previews", json={"url": "https://cdn.example.test/video.mp4"})
    assert preview.status_code == 201, preview.text
    preview_data = preview.json()
    assert preview_data["mime_type"].startswith("video/")
    assert preview_data["metadata_available"] is True
    assert preview_data["video_codec"] == "h264"
    assert preview_data["audio_codec"] == "aac"
    media_response = client.get(preview_data["player_url"])
    assert media_response.status_code == 200
    assert b"ftyp" in media_response.content[:32]

    response = client.post("/api/jobs/url", json={"preview_id": preview_data["id"], "output": "mp4"})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "completed", job.get("message")
    result = client.get(f"/api/jobs/{job['id']}/download")
    assert result.status_code == 200
    result_path = tmp_path / "converted.mp4"
    result_path.write_bytes(result.content)
    inspected = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(result_path)], capture_output=True, check=True)
    streams = json.loads(inspected.stdout)["streams"]
    assert any(item["codec_type"] == "video" and item["codec_name"] == "h264" for item in streams)
    assert any(item["codec_type"] == "audio" and item["codec_name"] == "aac" for item in streams)


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_direct_audio_url_can_be_fetched_converted_and_downloaded(client, tmp_path, monkeypatch):
    source_video = tmp_path / "audio-source.mp4"
    make_sample_video(source_video)
    source_audio = tmp_path / "audio-source.mp3"
    subprocess.run([FFMPEG, "-hide_banner", "-loglevel", "error", "-y", "-i", str(source_video), "-vn", "-codec:a", "libmp3lame", str(source_audio)], check=True, timeout=30)

    async def fake_fetch(url, destination, job_id):
        assert url == "https://cdn.example.test/audio.mp3"
        shutil.copyfile(source_audio, destination)
        return "audio/mpeg", destination.stat().st_size

    monkeypatch.setattr("backend.main.fetch_direct_media", fake_fetch)
    response = client.post("/api/jobs/url", json={"url": "https://cdn.example.test/audio.mp3", "output": "mp3", "bitrate": 128})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "completed", job.get("message")
    result = client.get(f"/api/jobs/{job['id']}/download")
    assert result.status_code == 200
    output = tmp_path / "converted-audio.mp3"
    output.write_bytes(result.content)
    inspected = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(output)], capture_output=True, check=True)
    streams = json.loads(inspected.stdout)["streams"]
    assert any(item["codec_type"] == "audio" and item["codec_name"] == "mp3" for item in streams)


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
@pytest.mark.parametrize(("output", "extension"), [("mp4", ".mp4"), ("mp3", ".mp3")])
def test_local_upload_can_convert_to_selected_output(client, tmp_path, output, extension):
    source = tmp_path / "sample.mp4"
    make_sample_video(source)
    with source.open("rb") as media:
        response = client.post("/api/jobs/upload", files={"file": ("sample.mp4", media, "video/mp4")}, data={"output": output, "bitrate": "128"})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "completed", job.get("message")
    assert job["output_name"].endswith(extension)
    result = client.get(f"/api/jobs/{job['id']}/download")
    assert result.status_code == 200
    assert result.content
    assert client.delete(f"/api/jobs/{job['id']}").status_code == 204


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_non_compatible_video_is_reencoded_to_h264_aac(client, tmp_path):
    source = tmp_path / "legacy.avi"
    make_non_mp4_codecs_video(source)
    with source.open("rb") as media:
        response = client.post("/api/jobs/upload", files={"file": ("legacy.avi", media, "video/x-msvideo")}, data={"output": "mp4", "quality": "compact"})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "completed", job.get("message")
    result = client.get(f"/api/jobs/{job['id']}/download")
    output = tmp_path / "legacy-converted.mp4"
    output.write_bytes(result.content)
    inspected = subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(output)], capture_output=True, check=True)
    codecs = {(stream["codec_type"], stream["codec_name"]) for stream in json.loads(inspected.stdout)["streams"]}
    assert ("video", "h264") in codecs
    assert ("audio", "aac") in codecs


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_long_media_uses_parallel_segmented_processing(client, monkeypatch, tmp_path):
    import backend.media_processor as processor

    source = tmp_path / "long-legacy.avi"
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:d=3",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-shortest", "-c:v", "mpeg4", "-c:a", "libmp3lame", str(source),
    ], check=True, timeout=30)

    monkeypatch.setattr(processor, "PARALLEL_THRESHOLD_SECONDS", 1)
    monkeypatch.setattr(processor, "PARALLEL_SEGMENT_SECONDS", 1)
    monkeypatch.setattr(processor, "PARALLEL_WORKERS", 2)

    parallel_calls = []
    original_parallel = processor._encode_parallel_segments

    async def tracked_parallel(*args, **kwargs):
        parallel_calls.append(args[4])
        return await original_parallel(*args, **kwargs)

    monkeypatch.setattr(processor, "_encode_parallel_segments", tracked_parallel)

    with source.open("rb") as media:
        mp3_res = client.post("/api/jobs/upload", files={"file": ("long-legacy.avi", media, "video/x-msvideo")}, data={"output": "mp3", "bitrate": "128"})
    assert mp3_res.status_code == 202
    mp3_job = wait_for_job(client, mp3_res.json()["id"])
    assert mp3_job["status"] == "completed", mp3_job.get("message")
    mp3_out = tmp_path / "parallel.mp3"
    mp3_out.write_bytes(client.get(f"/api/jobs/{mp3_job['id']}/download").content)
    mp3_info = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name", "-of", "json", str(mp3_out)], capture_output=True, check=True).stdout)
    assert float(mp3_info["format"]["duration"]) >= 2.5
    assert ("audio", "mp3") in {(s["codec_type"], s["codec_name"]) for s in mp3_info["streams"]}
    assert client.delete(f"/api/jobs/{mp3_job['id']}").status_code == 204

    with source.open("rb") as media:
        mp4_res = client.post("/api/jobs/upload", files={"file": ("long-legacy.avi", media, "video/x-msvideo")}, data={"output": "mp4", "quality": "compact"})
    assert mp4_res.status_code == 202
    mp4_job = wait_for_job(client, mp4_res.json()["id"])
    assert mp4_job["status"] == "completed", mp4_job.get("message")
    mp4_out = tmp_path / "parallel.mp4"
    mp4_out.write_bytes(client.get(f"/api/jobs/{mp4_job['id']}/download").content)
    mp4_info = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name", "-of", "json", str(mp4_out)], capture_output=True, check=True).stdout)
    assert float(mp4_info["format"]["duration"]) >= 2.5
    assert {("video", "h264"), ("audio", "aac")}.issubset({(s["codec_type"], s["codec_name"]) for s in mp4_info["streams"]})
    assert client.delete(f"/api/jobs/{mp4_job['id']}").status_code == 204

    assert parallel_calls == ["mp3", "mp4"]
    for job_id in (mp3_job["id"], mp4_job["id"]):
        assert not list(UPLOAD_DIR.glob(f"{job_id}.part*"))
        assert not list(UPLOAD_DIR.glob(f"{job_id}.concat.txt"))


def test_unreachable_direct_source_returns_actionable_failure(client, monkeypatch):
    from fastapi import HTTPException

    async def unavailable(url, destination, job_id):
        raise HTTPException(502, {"code": "source_unavailable", "message": "Server sumber menolak koneksi.", "next_step": "Gunakan URL publik lain atau unggah file."})

    monkeypatch.setattr("backend.main.fetch_direct_media", unavailable)
    response = client.post("/api/jobs/url", json={"url": "https://cdn.example.test/video.mp4", "output": "mp4"})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "failed"
    assert "menolak koneksi" in job["message"]


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_invalid_file_is_rejected_by_probe_even_with_mp4_extension(client):
    response = client.post("/api/jobs/upload", files={"file": ("not-a-video.mp4", b"not a video", "video/mp4")}, data={"output": "mp4"})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "failed"
    assert "tidak terbaca" in job["message"] or "metadata" in job["message"]


def test_upload_size_limit_returns_413(client, monkeypatch):
    monkeypatch.setattr("backend.main.MAX_UPLOAD_BYTES", 3)
    response = client.post("/api/jobs/upload", files={"file": ("large.mp4", b"four", "video/mp4")}, data={"output": "mp4"})
    assert response.status_code == 413


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_missing_ffmpeg_returns_failed_job(client, monkeypatch, tmp_path):
    import backend.media_processor as processor

    source = tmp_path / "sample.mp4"
    make_sample_video(source)
    monkeypatch.setattr(processor, "FFMPEG", str(tmp_path / "ffmpeg-missing.exe"))
    with source.open("rb") as media:
        response = client.post("/api/jobs/upload", files={"file": ("sample.mp4", media, "video/mp4")}, data={"output": "mp4"})
    assert response.status_code == 202
    job = wait_for_job(client, response.json()["id"])
    assert job["status"] == "failed"
    assert "FFmpeg tidak ditemukan" in job["message"]


def test_cancel_endpoint_marks_job_canceled(client, monkeypatch):
    import asyncio

    async def wait_forever(job_id, path):
        try:
            await asyncio.sleep(60)
        finally:
            path.unlink(missing_ok=True)

    monkeypatch.setattr("backend.job_manager.run_job", wait_forever)
    response = client.post("/api/jobs/upload", files={"file": ("cancel.mp4", b"fake", "video/mp4")}, data={"output": "mp4"})
    assert response.status_code == 202
    job_id = response.json()["id"]
    canceled = client.post(f"/api/jobs/{job_id}/cancel")
    assert canceled.status_code == 200
    assert canceled.json()["status"] == "canceled"




def test_jobs_are_private_per_visitor():
    from fastapi.testclient import TestClient
    from backend.job_manager import JOBS, OWNER, create_job
    from backend.main import app
    token = OWNER.set("a" * 32)
    job = create_job("rahasia.mp3", "mp3", 192)
    OWNER.reset(token)
    try:
        owner = TestClient(app, cookies={"zc_owner": "a" * 32})
        stranger = TestClient(app, cookies={"zc_owner": "b" * 32})
        assert owner.get(f"/api/jobs/{job['id']}").status_code == 200
        assert [item["id"] for item in owner.get("/api/jobs").json()] == [job["id"]]
        assert stranger.get(f"/api/jobs/{job['id']}").status_code == 404
        assert stranger.get("/api/jobs").json() == []
        assert stranger.get(f"/api/jobs/{job['id']}/download").status_code == 404
        assert stranger.post(f"/api/jobs/{job['id']}/cancel").status_code == 404
        assert stranger.delete(f"/api/jobs/{job['id']}").status_code == 404
        assert job["id"] in JOBS
    finally:
        JOBS.pop(job["id"], None)


def test_ads_txt_lists_the_publisher(client):
    response = client.get("/ads.txt")
    assert response.status_code == 200
    assert "pub-6898176272342462" in response.text and response.headers["content-type"].startswith("text/plain")


@pytest.mark.parametrize("path", [
    "/", "/pdf-ke-word", "/word-ke-pdf", "/konverter-gambar", "/jpg-ke-png", "/svg-ke-png",
    "/mp4-ke-mp3", "/video-ke-musik", "/panduan-konversi", "/panduan-dokumen-dan-gambar",
    "/panduan-bitrate-mp3", "/faq", "/tentang", "/kebijakan-privasi", "/syarat-layanan",
])
def test_content_pages_render_without_leftover_placeholders(client, path):
    response = client.get(path)
    assert response.status_code == 200
    assert client.head(path).status_code == 200
    assert "{{" not in response.text
    assert "google-adsense-account" in response.text
    if path in {"/kebijakan-privasi", "/syarat-layanan"}:
        assert "pagead2.googlesyndication.com" not in response.text
    else:
        assert "pagead2.googlesyndication.com" in response.text
    assert '<link rel="canonical"' in response.text


def test_sitemap_and_robots_support_www_and_head(client):
    assert client.head("/sitemap.xml").status_code == 200
    assert client.head("/robots.txt").status_code == 200
    www_xml = client.get("/sitemap.xml", headers={"Host": "www.zeconvert.cloud"}).text
    assert "<loc>https://www.zeconvert.cloud/pdf-ke-word</loc>" in www_xml
    assert "<loc>https://www.zeconvert.cloud/konverter-gambar</loc>" in www_xml
    apex_xml = client.get("/sitemap.xml", headers={"Host": "zeconvert.cloud"}).text
    assert "<loc>https://zeconvert.cloud/pdf-ke-word</loc>" in apex_xml


def test_seo_files_and_unknown_pages(client):
    assert "/kebijakan-privasi" in client.get("/sitemap.xml").text
    assert "Sitemap:" in client.get("/robots.txt").text
    assert client.get("/ads.txt").status_code == 200
    assert client.get("/tidak-ada").status_code == 404


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_h264_with_non_aac_audio_copies_video_without_parallel_reencode(client, monkeypatch, tmp_path):
    import backend.media_processor as processor

    source = tmp_path / "h264-mp3.mkv"
    subprocess.run([
        FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "color=c=black:s=160x120:d=3",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-shortest", "-c:v", "libx264", "-c:a", "libmp3lame", str(source),
    ], check=True, timeout=30)

    monkeypatch.setattr(processor, "PARALLEL_THRESHOLD_SECONDS", 1)
    monkeypatch.setattr(processor, "PARALLEL_WORKERS", 2)

    async def fail_parallel(*args, **kwargs):
        raise AssertionError("_encode_parallel_segments tidak boleh dipanggil saat video sudah H.264")

    monkeypatch.setattr(processor, "_encode_parallel_segments", fail_parallel)

    with source.open("rb") as media:
        res = client.post("/api/jobs/upload", files={"file": ("h264-mp3.mkv", media, "video/x-matroska")}, data={"output": "mp4", "quality": "standard"})
    assert res.status_code == 202
    job = wait_for_job(client, res.json()["id"])
    assert job["status"] == "completed", job.get("message")
    out = tmp_path / "h264-copied.mp4"
    out.write_bytes(client.get(f"/api/jobs/{job['id']}/download").content)
    info = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(out)], capture_output=True, check=True).stdout)
    codecs = {(s["codec_type"], s["codec_name"]) for s in info["streams"]}
    assert {("video", "h264"), ("audio", "aac")}.issubset(codecs)
    assert client.delete(f"/api/jobs/{job['id']}").status_code == 204


def test_multi_hour_limits_and_home_has_no_architecture_section(client):
    from backend.config import MAX_MEDIA_SECONDS, MAX_PROCESS_SECONDS, MAX_REMOTE_BYTES, MAX_UPLOAD_BYTES

    assert MAX_MEDIA_SECONDS >= 2 * 3600
    assert MAX_PROCESS_SECONDS >= 3600
    assert MAX_UPLOAD_BYTES >= 2048 * 1024 * 1024
    assert MAX_REMOTE_BYTES >= 2048 * 1024 * 1024

    html = client.get("/").text
    assert "Cara Penggunaan" in html
    assert "Maksimal 2 GB" in html
    for forbidden in ("sys-card", "sys-illus", "Smart Media Analyzer", "High-Speed Engine", "Turbo Processing", "Private Session Lock"):
        assert forbidden not in html


def test_resolve_stream_plan_selects_direct_mux_and_mp3(monkeypatch):
    import asyncio
    from backend import ytdlp

    async def fake_fetch_youtube(url: str) -> dict:
        return {
            "id": "abc12345678",
            "title": "Demo Video",
            "uploader": "Creator",
            "duration": 180,
            "thumbnail": "https://img.example.test/thumb.jpg",
            "http_headers": {"User-Agent": "TestUA"},
            "formats": [
                {"format_id": "18", "url": "https://cdn.example.test/360.mp4", "ext": "mp4", "protocol": "https", "height": 360, "vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "filesize": 1000},
                {"format_id": "136", "url": "https://cdn.example.test/720v.mp4", "ext": "mp4", "protocol": "https", "height": 720, "vcodec": "avc1.4d401f", "acodec": "none", "filesize": 4000},
                {"format_id": "140", "url": "https://cdn.example.test/audio.m4a", "ext": "m4a", "protocol": "https", "vcodec": "none", "acodec": "mp4a.40.2", "abr": 128, "filesize": 500},
            ],
        }

    monkeypatch.setattr(ytdlp, "fetch_info", fake_fetch_youtube)
    mux_plan = asyncio.run(ytdlp.resolve_stream_plan("https://www.youtube.com/watch?v=abc12345678", "mp4", "standard", 192))
    assert mux_plan["mode"] == "ffmpeg_mux"
    assert mux_plan["video_copy"] is True
    assert mux_plan["audio_copy"] is True
    assert mux_plan["video_url"] == "https://cdn.example.test/720v.mp4"
    assert mux_plan["audio_url"] == "https://cdn.example.test/audio.m4a"
    assert mux_plan["output_name"] == "Demo Video.mp4"

    mp3_plan = asyncio.run(ytdlp.resolve_stream_plan("https://www.youtube.com/watch?v=abc12345678", "mp3", "standard", 192))
    assert mp3_plan["mode"] == "ffmpeg_mp3"
    assert mp3_plan["input_url"] == "https://cdn.example.test/audio.m4a"
    assert mp3_plan["output_name"] == "Demo Video.mp3"

    async def fake_fetch_progressive(url: str) -> dict:
        return {
            "id": "999",
            "title": "TikTok Clip",
            "duration": 30,
            "formats": [
                {"format_id": "hd", "url": "https://cdn.example.test/tiktok.mp4", "ext": "mp4", "protocol": "https", "height": 1080, "vcodec": "h264", "acodec": "aac", "filesize": 2500},
            ],
        }

    monkeypatch.setattr(ytdlp, "fetch_info", fake_fetch_progressive)
    prog_plan = asyncio.run(ytdlp.resolve_stream_plan("https://www.tiktok.com/@user/video/999", "mp4", "high", 192))
    assert prog_plan["mode"] == "direct_proxy"
    assert prog_plan["direct_url"] == "https://cdn.example.test/tiktok.mp4"


@pytest.mark.skipif(not media_tools_available(), reason="FFmpeg/FFprobe belum tersedia")
def test_quick_media_and_ffmpeg_mp3_stream(client, monkeypatch, tmp_path):
    source = tmp_path / "quick-source.mp4"
    make_sample_video(source)

    async def fake_plan(url: str, kind: str, quality: str = "standard", bitrate: int = 192) -> dict:
        return {
            "mode": "ffmpeg_mp3",
            "input_url": str(source),
            "headers": {},
            "bitrate": bitrate,
            "output_name": "Quick Lagu.mp3",
            "media_type": "audio/mpeg",
            "filesize": None,
            "title": "Quick Lagu",
            "author": "Artis",
            "duration": 1.0,
            "thumbnail": None,
        }

    monkeypatch.setattr("backend.main.YT_DLP_ENABLED", True)
    monkeypatch.setattr("backend.ytdlp.resolve_stream_plan", fake_plan)

    res = client.post("/api/media/quick", json={"url": "https://www.youtube.com/watch?v=abcdefghijk", "output": "mp3", "bitrate": 128})
    assert res.status_code == 200, res.text
    payload = res.json()
    assert payload["status"] == "ready"
    assert payload["download_url"].startswith("/api/stream/")
    assert payload["output_name"] == "Quick Lagu.mp3"

    stream = client.get(payload["download_url"])
    assert stream.status_code == 200
    assert "attachment" in stream.headers.get("content-disposition", "").lower()
    assert stream.headers.get("content-type", "").startswith("audio/mpeg")
    out = tmp_path / "streamed.mp3"
    out.write_bytes(stream.content)
    info = json.loads(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "stream=codec_type,codec_name", "-of", "json", str(out)], capture_output=True, check=True).stdout)
    assert ("audio", "mp3") in {(s["codec_type"], s["codec_name"]) for s in info["streams"]}
    assert client.get("/api/stream/nonexistenttoken").status_code == 404


def test_image_conversions_png_webp_jpg_svg_ico_pdf(client, tmp_path):
    from PIL import Image

    src_png = tmp_path / "logo.png"
    Image.new("RGBA", (96, 64), (56, 189, 248, 200)).save(src_png, format="PNG")

    for target_fmt in ("webp", "jpg", "svg", "ico", "pdf"):
        with src_png.open("rb") as fh:
            res = client.post("/api/jobs/file", files={"file": ("logo.png", fh, "image/png")}, data={"output": target_fmt, "quality": "standard"})
        assert res.status_code == 202, res.text
        job = wait_for_job(client, res.json()["id"])
        assert job["status"] == "completed", job.get("message")
        assert job["output_name"] == f"logo.{target_fmt}"
        dl = client.get(f"/api/jobs/{job['id']}/download")
        assert dl.status_code == 200 and len(dl.content) > 20
        if target_fmt == "svg":
            assert b"<svg" in dl.content
        elif target_fmt == "pdf":
            assert dl.content.startswith(b"%PDF-")

    svg_file = tmp_path / "vector.svg"
    svg_file.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="120" height="80"><rect width="120" height="80" fill="#38bdf8"/></svg>', encoding="utf-8")
    with svg_file.open("rb") as fh:
        svg_res = client.post("/api/jobs/file", files={"file": ("vector.svg", fh, "image/svg+xml")}, data={"output": "png", "quality": "high"})
    assert svg_res.status_code == 202
    svg_job = wait_for_job(client, svg_res.json()["id"])
    assert svg_job["status"] == "completed", svg_job.get("message")
    png_bytes = client.get(f"/api/jobs/{svg_job['id']}/download").content
    assert png_bytes.startswith(b"\x89PNG")


def test_document_conversions_docx_pdf_roundtrip_and_multipage_zip(client, tmp_path):
    import io
    import zipfile
    import docx
    from fpdf import FPDF

    doc_path = tmp_path / "laporan.docx"
    d = docx.Document()
    d.add_heading("Laporan Proyek zeConvert", level=1)
    d.add_paragraph("Ini adalah paragraf pengujian konversi dokumen Word ke PDF.")
    tbl = d.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Kolom A"
    tbl.cell(0, 1).text = "Kolom B"
    tbl.cell(1, 0).text = "Data 1"
    tbl.cell(1, 1).text = "Data 2"
    d.save(str(doc_path))

    with doc_path.open("rb") as fh:
        pdf_res = client.post("/api/jobs/file", files={"file": ("laporan.docx", fh, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, data={"output": "pdf"})
    assert pdf_res.status_code == 202, pdf_res.text
    pdf_job = wait_for_job(client, pdf_res.json()["id"])
    assert pdf_job["status"] == "completed", pdf_job.get("message")
    pdf_bytes = client.get(f"/api/jobs/{pdf_job['id']}/download").content
    assert pdf_bytes.startswith(b"%PDF-")

    generated_pdf = tmp_path / "laporan.pdf"
    generated_pdf.write_bytes(pdf_bytes)
    with generated_pdf.open("rb") as fh:
        docx_res = client.post("/api/jobs/file", files={"file": ("laporan.pdf", fh, "application/pdf")}, data={"output": "docx"})
    assert docx_res.status_code == 202
    docx_job = wait_for_job(client, docx_res.json()["id"])
    assert docx_job["status"] == "completed", docx_job.get("message")
    docx_bytes = client.get(f"/api/jobs/{docx_job['id']}/download").content
    parsed_docx = docx.Document(io.BytesIO(docx_bytes))
    full_text = "\n".join(p.text for p in parsed_docx.paragraphs) + "\n" + "\n".join(c.text for t in parsed_docx.tables for r in t.rows for c in r.cells)
    assert "zeConvert" in full_text

    multi_pdf = tmp_path / "dua-halaman.pdf"
    mp = FPDF()
    mp.add_page(); mp.set_font("Helvetica", size=12); mp.cell(text="Halaman Satu")
    mp.add_page(); mp.set_font("Helvetica", size=12); mp.cell(text="Halaman Dua")
    mp.output(str(multi_pdf))

    with multi_pdf.open("rb") as fh:
        zip_res = client.post("/api/jobs/file", files={"file": ("dua-halaman.pdf", fh, "application/pdf")}, data={"output": "png"})
    assert zip_res.status_code == 202
    zip_job = wait_for_job(client, zip_res.json()["id"])
    assert zip_job["status"] == "completed", zip_job.get("message")
    assert zip_job["output_name"] == "dua-halaman.zip"
    zip_bytes = client.get(f"/api/jobs/{zip_job['id']}/download").content
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        assert sorted(zf.namelist()) == ["halaman-001.png", "halaman-002.png"]


def test_stateless_convert_file_and_cold_stream_fallback(client, monkeypatch, tmp_path):
    from PIL import Image
    import docx

    src_png = tmp_path / "stateless.png"
    Image.new("RGBA", (64, 64), (52, 211, 153, 255)).save(src_png, format="PNG")
    with src_png.open("rb") as fh:
        res = client.post("/api/convert/file", files={"file": ("stateless.png", fh, "image/png")}, data={"output": "webp", "quality": "standard"})
    assert res.status_code == 200, res.text
    assert res.headers.get("content-type", "").startswith("image/webp")
    assert res.headers.get("x-output-name") == "stateless.webp"
    assert len(res.content) > 20

    doc_path = tmp_path / "stateless.docx"
    d = docx.Document()
    d.add_paragraph("Stateless Vercel PDF test")
    d.save(str(doc_path))
    with doc_path.open("rb") as fh:
        pdf_res = client.post("/api/convert/file", files={"file": ("stateless.docx", fh, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, data={"output": "pdf"})
    assert pdf_res.status_code == 200, pdf_res.text
    assert pdf_res.content.startswith(b"%PDF-")

    if media_tools_available():
        sample = tmp_path / "cold-stream.mp4"
        make_sample_video(sample)

        async def fake_plan(url: str, kind: str, quality: str = "standard", bitrate: int = 192) -> dict:
            return {
                "mode": "ffmpeg_mp3",
                "input_url": str(sample),
                "headers": {},
                "bitrate": bitrate,
                "output_name": "Cold Stream.mp3",
                "media_type": "audio/mpeg",
                "filesize": None,
                "title": "Cold Stream",
                "author": None,
                "duration": 1.0,
                "thumbnail": None,
            }

        monkeypatch.setattr("backend.main.YT_DLP_ENABLED", True)
        monkeypatch.setattr("backend.ytdlp.resolve_stream_plan", fake_plan)
        cold = client.get("/api/stream/unknown-instance-token?url=https://www.youtube.com/watch?v=abcdefghijk&output=mp3&bitrate=128")
        assert cold.status_code == 200
        assert cold.headers.get("content-type", "").startswith("audio/mpeg")
        assert len(cold.content) > 100


def test_pdf_merge_preview_and_digital_signature(client, tmp_path):
    import fitz
    from PIL import Image

    pdf1 = tmp_path / "satu.pdf"
    pdf2 = tmp_path / "dua.pdf"
    for path, text in ((pdf1, "Halaman Pertama"), (pdf2, "Halaman Kedua")):
        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), text)
        doc.save(str(path))
        doc.close()

    # 1. Merge 2 PDFs
    with pdf1.open("rb") as f1, pdf2.open("rb") as f2:
        res = client.post(
            "/api/pdf/merge",
            files=[
                ("files", ("satu.pdf", f1, "application/pdf")),
                ("files", ("dua.pdf", f2, "application/pdf")),
            ],
            data={"filename": "hasil-gabung.pdf"},
        )
    assert res.status_code == 200, res.text
    assert res.content.startswith(b"%PDF-")
    assert res.headers.get("x-total-pages") == "2"
    merged_doc = fitz.open(stream=res.content, filetype="pdf")
    try:
        assert len(merged_doc) == 2
        assert "Halaman Pertama" in merged_doc[0].get_text()
        assert "Halaman Kedua" in merged_doc[1].get_text()
    finally:
        merged_doc.close()

    # 2. Preview page 1 of PDF
    with pdf1.open("rb") as f1:
        prev = client.post("/api/pdf/preview", files={"file": ("satu.pdf", f1, "application/pdf")}, data={"page": "1"})
    assert prev.status_code == 200, prev.text
    pdata = prev.json()
    assert pdata["page"] == 1
    assert pdata["total_pages"] == 1
    assert pdata["image"].startswith("data:image/png;base64,")

    # 3. Sign PDF with PNG signature
    sig_path = tmp_path / "ttd.png"
    Image.new("RGBA", (180, 70), (20, 21, 31, 220)).save(sig_path)
    with pdf1.open("rb") as f1, sig_path.open("rb") as fs:
        signed = client.post(
            "/api/pdf/sign",
            files={
                "file": ("kontrak.pdf", f1, "application/pdf"),
                "signature": ("ttd.png", fs, "image/png"),
            },
            data={"page": "1", "x": "0.55", "y": "0.72", "width": "0.28", "height": "0.12"},
        )
    assert signed.status_code == 200, signed.text
    assert signed.content.startswith(b"%PDF-")
    sdoc = fitz.open(stream=signed.content, filetype="pdf")
    try:
        assert len(sdoc) == 1
        assert len(sdoc[0].get_images()) >= 1
    finally:
        sdoc.close()

    # 4. SEO pages for new PDF tools
    for slug, expected_sub in (("/gabungkan-pdf", 'data-default-doc-sub="merge"'), ("/tanda-tangan-pdf", 'data-default-doc-sub="sign"')):
        page_res = client.get(slug)
        assert page_res.status_code == 200
        assert expected_sub in page_res.text

    # 5. Mobile QR signature page and session relay
    mob = client.get("/ttd-hp?s=abc12345")
    assert mob.status_code == 200
    assert "Gambar Tanda Tangan" in mob.text

    poll_empty = client.get("/api/sign-session/abc12345")
    assert poll_empty.status_code == 200
    assert poll_empty.json() == {"ready": False}

    sample_b64 = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    push_res = client.post("/api/sign-session/abc12345", json={"image": sample_b64})
    assert push_res.status_code == 200
    poll_ready = client.get("/api/sign-session/abc12345")
    assert poll_ready.status_code == 200
    assert poll_ready.json() == {"ready": True, "image": sample_b64}


def test_universal_file_compressor(client, tmp_path):
    import fitz
    import docx
    from PIL import Image

    # 1. Compress PNG image
    png_path = tmp_path / "photo.png"
    img = Image.new("RGB", (800, 600), (45, 120, 210))
    img.save(png_path, format="PNG")
    with png_path.open("rb") as fh:
        r_png = client.post("/api/compress", files={"file": ("photo.png", fh, "image/png")}, data={"level": "strong"})
    assert r_png.status_code == 200, r_png.text
    assert r_png.headers.get("x-output-kind") == "png"
    assert int(r_png.headers["x-output-size"]) <= int(r_png.headers["x-original-size"])

    # 2. Compress PDF
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Dokumen PDF untuk diuji kompresinya.")
    doc.save(str(pdf_path))
    doc.close()
    with pdf_path.open("rb") as fh:
        r_pdf = client.post("/api/compress", files={"file": ("sample.pdf", fh, "application/pdf")}, data={"level": "balanced"})
    assert r_pdf.status_code == 200, r_pdf.text
    assert r_pdf.content.startswith(b"%PDF-")

    # 3. Compress DOCX
    docx_path = tmp_path / "laporan.docx"
    d = docx.Document()
    d.add_paragraph("Laporan kompresi Office " * 50)
    d.save(str(docx_path))
    with docx_path.open("rb") as fh:
        r_docx = client.post("/api/compress", files={"file": ("laporan.docx", fh, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, data={"level": "balanced"})
    assert r_docx.status_code == 200, r_docx.text
    assert r_docx.headers.get("x-output-kind") == "docx"
    assert r_docx.content[:2] == b"PK"

    # 4. Compress TXT -> ZIP
    txt_path = tmp_path / "catatan.txt"
    txt_path.write_text("Baris teks berulang untuk kompresi maksimal.\n" * 400, encoding="utf-8")
    with txt_path.open("rb") as fh:
        r_txt = client.post("/api/compress", files={"file": ("catatan.txt", fh, "text/plain")}, data={"level": "strong"})
    assert r_txt.status_code == 200, r_txt.text
    assert r_txt.headers.get("x-output-kind") == "zip"
    assert int(r_txt.headers["x-saved-percent"]) >= 80

    # 5. SEO page /kompres-dokumen
    page_res = client.get("/kompres-dokumen")
    assert page_res.status_code == 200
    assert 'data-default-doc-sub="compress"' in page_res.text


def test_multi_images_to_pdf(client, tmp_path):
    import fitz
    from PIL import Image

    jpg_path = tmp_path / "foto1.jpg"
    png_path = tmp_path / "foto2.png"
    webp_path = tmp_path / "foto3.webp"
    Image.new("RGB", (600, 400), (220, 60, 60)).save(jpg_path, format="JPEG")
    Image.new("RGBA", (400, 600), (60, 120, 220, 180)).save(png_path, format="PNG")
    Image.new("RGB", (500, 500), (60, 180, 90)).save(webp_path, format="WEBP")

    with jpg_path.open("rb") as f1, png_path.open("rb") as f2, webp_path.open("rb") as f3:
        res = client.post(
            "/api/pdf/from-images",
            files=[
                ("files", ("foto1.jpg", f1, "image/jpeg")),
                ("files", ("foto2.png", f2, "image/png")),
                ("files", ("foto3.webp", f3, "image/webp")),
            ],
            data={"page_size": "a4", "filename": "album-scan.pdf"},
        )
    assert res.status_code == 200, res.text
    assert res.content.startswith(b"%PDF-")
    assert res.headers.get("x-total-pages") == "3"
    doc = fitz.open(stream=res.content, filetype="pdf")
    try:
        assert len(doc) == 3
        # Page 1 is landscape (600x400), Page 2 is portrait (400x600)
        assert doc[0].rect.width > doc[0].rect.height
        assert doc[1].rect.height > doc[1].rect.width
    finally:
        doc.close()

    page_res = client.get("/gambar-ke-pdf")
    assert page_res.status_code == 200
    assert 'data-default-doc-sub="img2pdf"' in page_res.text


def test_full_pdf_image_and_media_toolkit(client, tmp_path):
    import fitz
    from PIL import Image

    # Build a 3-page PDF
    pdf3 = tmp_path / "tiga.pdf"
    doc = fitz.open()
    for i in range(1, 4):
        p = doc.new_page()
        p.insert_text((72, 72), f"Halaman {i}")
    doc.save(str(pdf3))
    doc.close()

    # 1. Split/Extract pages 1, 3 + rotate 90
    with pdf3.open("rb") as fh:
        r_ext = client.post("/api/pdf/organize", files={"file": ("tiga.pdf", fh, "application/pdf")}, data={"mode": "extract", "pages": "1, 3", "rotate": "90"})
    assert r_ext.status_code == 200, r_ext.text
    d_ext = fitz.open(stream=r_ext.content, filetype="pdf")
    try:
        assert len(d_ext) == 2
        assert d_ext[0].rotation == 90
    finally:
        d_ext.close()

    # 2. Delete page 2
    with pdf3.open("rb") as fh:
        r_del = client.post("/api/pdf/organize", files={"file": ("tiga.pdf", fh, "application/pdf")}, data={"mode": "delete", "pages": "2", "rotate": "0"})
    assert r_del.status_code == 200, r_del.text
    assert r_del.headers.get("x-total-pages") == "2"

    # 3. Lock PDF with password, then Unlock it
    with pdf3.open("rb") as fh:
        r_lock = client.post("/api/pdf/protect", files={"file": ("tiga.pdf", fh, "application/pdf")}, data={"action": "lock", "password": "rahasia123"})
    assert r_lock.status_code == 200, r_lock.text
    locked_pdf = tmp_path / "locked.pdf"
    locked_pdf.write_bytes(r_lock.content)
    d_lock = fitz.open(str(locked_pdf))
    try:
        assert d_lock.is_encrypted
    finally:
        d_lock.close()

    with locked_pdf.open("rb") as fh:
        r_unlock = client.post("/api/pdf/protect", files={"file": ("locked.pdf", fh, "application/pdf")}, data={"action": "unlock", "password": "rahasia123"})
    assert r_unlock.status_code == 200, r_unlock.text
    d_un = fitz.open(stream=r_unlock.content, filetype="pdf")
    try:
        assert not d_un.is_encrypted
        assert len(d_un) == 3
    finally:
        d_un.close()

    # 4. Watermark + Page numbers
    with pdf3.open("rb") as fh:
        r_wm = client.post("/api/pdf/watermark", files={"file": ("tiga.pdf", fh, "application/pdf")}, data={"text": "RAHASIA", "page_numbers": "true"})
    assert r_wm.status_code == 200, r_wm.text
    d_wm = fitz.open(stream=r_wm.content, filetype="pdf")
    try:
        assert "RAHASIA" in d_wm[0].get_text()
        assert "1 / 3" in d_wm[0].get_text()
    finally:
        d_wm.close()

    # 5. Resize Pas Foto 3x4 (354x472) + Target KB compression
    foto = tmp_path / "selfie.jpg"
    Image.new("RGB", (1200, 1200), (140, 90, 200)).save(foto, format="JPEG", quality=95)
    with foto.open("rb") as fh:
        r_rsz = client.post("/api/image/resize", files={"file": ("selfie.jpg", fh, "image/jpeg")}, data={"preset": "3x4", "output": "jpg"})
    assert r_rsz.status_code == 200, r_rsz.text
    import io
    out_im = Image.open(io.BytesIO(r_rsz.content))
    assert out_im.size == (354, 472)

    with foto.open("rb") as fh:
        r_tkb = client.post("/api/compress", files={"file": ("selfie.jpg", fh, "image/jpeg")}, data={"level": "balanced", "target_kb": "50"})
    assert r_tkb.status_code == 200, r_tkb.text
    assert len(r_tkb.content) <= 50 * 1024

    # 6. Media tool (WAV + GIF + compress_mp4) if FFmpeg available
    if media_tools_available():
        vid = tmp_path / "clip.mp4"
        make_sample_video(vid)
        with vid.open("rb") as fh:
            r_wav = client.post("/api/media/tool", files={"file": ("clip.mp4", fh, "video/mp4")}, data={"target": "wav", "start_sec": "0", "end_sec": "0.5"})
        assert r_wav.status_code == 200, r_wav.text
        assert r_wav.content[:4] == b"RIFF"

        with vid.open("rb") as fh:
            r_gif = client.post("/api/media/tool", files={"file": ("clip.mp4", fh, "video/mp4")}, data={"target": "gif"})
        assert r_gif.status_code == 200, r_gif.text
        assert r_gif.content[:6] in (b"GIF89a", b"GIF87a")

    # 7. New SEO routes
    for slug in ("/pisah-pdf", "/kunci-pdf", "/resize-foto", "/buat-qr", "/kompres-video"):
        assert client.get(slug).status_code == 200
