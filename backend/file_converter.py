import asyncio
import base64
import io
import os
import re
import shutil
import zipfile
from pathlib import Path

from .config import MAX_OUTPUT_BYTES, OUTPUT_DIR

IMAGE_INPUT_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp", ".gif", ".tiff", ".tif", ".ico", ".heic", ".heif"}
DOC_INPUT_EXTS = {".pdf", ".docx", ".txt", ".md", ".csv"}

IMAGE_OUTPUTS = {"png", "jpg", "webp", "svg", "ico", "bmp", "pdf"}
DOC_OUTPUTS = {"pdf", "docx", "png", "jpg", "webp", "txt"}

try:
    import pillow_heif
    pillow_heif.register_heif_opener()
except Exception:
    pass

MIME_TYPES = {
    "mp3": "audio/mpeg",
    "mp4": "video/mp4",
    "png": "image/png",
    "jpg": "image/jpeg",
    "webp": "image/webp",
    "svg": "image/svg+xml",
    "ico": "image/x-icon",
    "bmp": "image/bmp",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "txt": "text/plain; charset=utf-8",
    "zip": "application/zip",
}

QUALITY_MAP = {"high": 92, "standard": 82, "compact": 65}


def clean_stem(filename: str) -> str:
    stem = Path(filename).stem
    safe = re.sub(r"[^\w .()-]", "_", stem, flags=re.UNICODE).strip(" .")[:100]
    return safe or "berkas"


def allowed_outputs_for_ext(ext: str) -> set[str]:
    ext = ext.lower()
    if ext in IMAGE_INPUT_EXTS:
        return IMAGE_OUTPUTS
    if ext == ".pdf":
        return {"docx", "png", "jpg", "webp", "txt"}
    if ext == ".docx":
        return {"pdf", "txt"}
    if ext in {".txt", ".md", ".csv"}:
        return {"pdf", "docx"}
    return set()


def _sanitize_svg(svg_bytes: bytes) -> bytes:
    text = svg_bytes.decode("utf-8", errors="ignore")
    if "<svg" not in text.lower():
        raise RuntimeError("File SVG tidak valid.")
    text = re.sub(r"<script\b[^>]*>.*?</script>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"\son\w+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", "", text, flags=re.IGNORECASE)
    text = re.sub(r"javascript\s*:", "", text, flags=re.IGNORECASE)
    return text.encode("utf-8")


def _flatten_to_rgb(img):
    from PIL import Image

    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.split()[3])
        return canvas
    return img.convert("RGB")


def _save_pillow_image(img, output_path: Path, target: str, quality_name: str) -> None:
    from PIL import Image

    q = QUALITY_MAP.get(quality_name, 82)
    if target == "png":
        if img.mode not in ("RGB", "RGBA", "L", "LA", "P"):
            img = img.convert("RGBA")
        img.save(output_path, format="PNG", optimize=True)
    elif target == "jpg":
        rgb = _flatten_to_rgb(img)
        rgb.save(output_path, format="JPEG", quality=q, optimize=True, progressive=True)
    elif target == "webp":
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in img.mode or "transparency" in img.info else "RGB")
        img.save(output_path, format="WEBP", quality=q, method=4)
    elif target == "bmp":
        rgb = _flatten_to_rgb(img)
        rgb.save(output_path, format="BMP")
    elif target == "ico":
        rgba = img.convert("RGBA")
        rgba.thumbnail((256, 256), Image.Resampling.LANCZOS)
        sizes = [(s, s) for s in (256, 128, 64, 48, 32, 16) if s <= max(rgba.size) or s == 32]
        rgba.save(output_path, format="ICO", sizes=sizes or [(32, 32)])
    elif target == "pdf":
        rgb = _flatten_to_rgb(img)
        rgb.save(output_path, format="PDF", resolution=150.0)
    elif target == "svg":
        buf = io.BytesIO()
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA")
        img.save(buf, format="PNG", optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        w, h = img.size
        svg_xml = (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">\n'
            f'  <image width="{w}" height="{h}" href="data:image/png;base64,{b64}"/>\n'
            f"</svg>\n"
        )
        output_path.write_text(svg_xml, encoding="utf-8")
    else:
        raise RuntimeError(f"Format gambar tujuan '{target}' tidak didukung.")


def _convert_image_sync(input_path: Path, ext: str, output_base: Path, target: str, quality_name: str) -> tuple[Path, str]:
    from PIL import Image, ImageOps, UnidentifiedImageError

    Image.MAX_IMAGE_PIXELS = 64_000_000
    output_path = output_base.with_suffix(f".{target}")

    if ext == ".svg":
        raw_svg = _sanitize_svg(input_path.read_bytes())
        if target == "svg":
            output_path.write_bytes(raw_svg)
            return output_path, target
        import fitz

        try:
            doc = fitz.open(stream=raw_svg, filetype="svg")
        except Exception as exc:
            raise RuntimeError("File SVG tidak dapat dibaca.") from exc
        try:
            if len(doc) == 0:
                raise RuntimeError("File SVG kosong.")
            if target == "pdf":
                pdf_bytes = doc.convert_to_pdf()
                output_path.write_bytes(pdf_bytes)
                return output_path, target
            page = doc[0]
            rect = page.rect
            max_dim = max(rect.width, rect.height, 1.0)
            scale = min(4.0, max(1.5, 1600.0 / max_dim))
            use_alpha = target in {"png", "webp", "ico"}
            pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=use_alpha)
            mode = "RGBA" if pix.alpha else "RGB"
            img = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
            _save_pillow_image(img, output_path, target, quality_name)
            return output_path, target
        finally:
            doc.close()

    try:
        with Image.open(input_path) as raw_img:
            img = ImageOps.exif_transpose(raw_img)
            img.load()
            _save_pillow_image(img, output_path, target, quality_name)
    except UnidentifiedImageError as exc:
        raise RuntimeError("File tidak dikenali sebagai gambar yang valid.") from exc
    except Image.DecompressionBombError as exc:
        raise RuntimeError("Resolusi gambar melebihi batas keamanan (maksimal 64 megapiksel).") from exc
    return output_path, target


def _find_unicode_font() -> tuple[Path, Path | None] | None:
    candidates = [
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (Path("C:/Windows/Fonts/segoeui.ttf"), Path("C:/Windows/Fonts/segoeuib.ttf")),
        (Path("C:/Windows/Fonts/calibri.ttf"), Path("C:/Windows/Fonts/calibrib.ttf")),
    ]
    for regular, bold in candidates:
        if regular.is_file():
            return regular, (bold if bold.is_file() else None)
    return None


def _safe_pdf_text(text: str, unicode_enabled: bool) -> str:
    cleaned = text.replace("\t", "    ").replace("\r", "")
    if unicode_enabled:
        return cleaned
    replacements = {"—": "-", "–": "-", "•": "*", "“": '"', "”": '"', "‘": "'", "’": "'", "…": "..."}
    for src, dst in replacements.items():
        cleaned = cleaned.replace(src, dst)
    return cleaned.encode("latin-1", errors="replace").decode("latin-1")


def _new_fpdf():
    from fpdf import FPDF

    pdf = FPDF(orientation="P", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)
    pdf.add_page()
    font_pair = _find_unicode_font()
    if font_pair:
        reg, bold = font_pair
        pdf.add_font("DocSans", "", str(reg))
        pdf.add_font("DocSans", "B", str(bold or reg))
        return pdf, "DocSans", True
    return pdf, "Helvetica", False


def _render_docx_to_pdf(input_path: Path, output_path: Path) -> None:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice:
        import subprocess

        out_dir = output_path.parent
        tmp_src = out_dir / f"{output_path.stem}_lo_src.docx"
        expected_pdf = out_dir / f"{output_path.stem}_lo_src.pdf"
        shutil.copyfile(input_path, tmp_src)
        try:
            proc = subprocess.run(
                [soffice, "--headless", "--nologo", "--nofirststartwizard", "--convert-to", "pdf", "--outdir", str(out_dir), str(tmp_src)],
                capture_output=True,
                timeout=120,
            )
            if proc.returncode == 0 and expected_pdf.is_file() and expected_pdf.stat().st_size > 0:
                expected_pdf.replace(output_path)
                return
        except (OSError, subprocess.SubprocessError):
            pass
        finally:
            tmp_src.unlink(missing_ok=True)
            expected_pdf.unlink(missing_ok=True)

    import docx
    from docx.oxml.ns import qn

    try:
        document = docx.Document(str(input_path))
    except Exception as exc:
        raise RuntimeError("File Word (.docx) tidak valid atau rusak.") from exc

    pdf, family, is_unicode = _new_fpdf()
    usable_w = pdf.w - pdf.l_margin - pdf.r_margin

    for block in document.element.body.iterchildren():
        tag = block.tag
        if tag == qn("w:p"):
            para = docx.text.paragraph.Paragraph(block, document)
            style_name = (para.style.name if para.style else "") or ""
            raw = para.text.strip()
            if not raw:
                pdf.ln(3)
                continue
            txt = _safe_pdf_text(raw, is_unicode)
            pdf.set_x(pdf.l_margin)
            if style_name.startswith("Heading 1") or style_name == "Title":
                pdf.ln(2)
                pdf.set_font(family, "B", 16)
                pdf.multi_cell(usable_w, 8, txt)
                pdf.ln(2)
            elif style_name.startswith("Heading 2"):
                pdf.ln(1.5)
                pdf.set_font(family, "B", 13.5)
                pdf.multi_cell(usable_w, 7, txt)
                pdf.ln(1.5)
            elif style_name.startswith("Heading"):
                pdf.set_font(family, "B", 12)
                pdf.multi_cell(usable_w, 6.5, txt)
                pdf.ln(1)
            else:
                is_bold = bool(para.runs) and all(r.bold for r in para.runs if r.text.strip())
                prefix = "• " if "List" in style_name else ""
                line_txt = _safe_pdf_text(prefix + raw, is_unicode)
                pdf.set_font(family, "B" if is_bold else "", 11)
                pdf.multi_cell(usable_w, 6, line_txt)
                pdf.ln(1.5)
        elif tag == qn("w:tbl"):
            tbl = docx.table.Table(block, document)
            rows_data = []
            for row in tbl.rows:
                rows_data.append([_safe_pdf_text(cell.text.strip(), is_unicode) for cell in row.cells])
            if rows_data:
                pdf.ln(2)
                pdf.set_font(family, "", 9.5)
                with pdf.table(width=usable_w) as pdf_table:
                    for r_idx, row_vals in enumerate(rows_data):
                        pdf.set_font(family, "B" if r_idx == 0 else "", 9.5)
                        row_cells = pdf_table.row()
                        for val in row_vals:
                            row_cells.cell(val or " ")
                pdf.ln(3)

    pdf.output(str(output_path))


def _convert_pdf_to_docx(input_path: Path, output_path: Path, on_progress=None) -> None:
    import fitz

    try:
        probe_doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if probe_doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi. Buka proteksi PDF terlebih dahulu.")
        page_count = len(probe_doc)
        if page_count == 0:
            raise RuntimeError("File PDF tidak memiliki halaman.")
        if page_count > 200:
            raise RuntimeError("File PDF melebihi batas maksimal 200 halaman untuk konversi ke Word.")
    finally:
        probe_doc.close()

    if on_progress:
        on_progress(15)

    try:
        from pdf2docx import Converter

        cv = Converter(str(input_path))
        try:
            cv.convert(str(output_path))
        finally:
            cv.close()
        if output_path.is_file() and output_path.stat().st_size > 0:
            return
    except Exception:
        output_path.unlink(missing_ok=True)

    # Fallback ekstraksi teks + gambar halaman jika layout kompleks gagal di pdf2docx
    import docx
    from docx.shared import Inches

    doc_out = docx.Document()
    pdf_doc = fitz.open(str(input_path))
    try:
        for idx, page in enumerate(pdf_doc):
            text = page.get_text("text").strip()
            if text:
                for line in text.splitlines():
                    if line.strip():
                        doc_out.add_paragraph(line.strip())
            else:
                pix = page.get_pixmap(matrix=fitz.Matrix(1.5, 1.5), alpha=False)
                img_stream = io.BytesIO(pix.tobytes("png"))
                doc_out.add_picture(img_stream, width=Inches(6.0))
            if idx < len(pdf_doc) - 1:
                doc_out.add_page_break()
        doc_out.save(str(output_path))
    finally:
        pdf_doc.close()


def _convert_pdf_to_images(input_path: Path, output_base: Path, target: str, quality_name: str, on_progress=None) -> tuple[Path, str]:
    import fitz
    from PIL import Image

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi.")
        total = len(doc)
        if total == 0:
            raise RuntimeError("File PDF kosong.")
        if total > 60:
            raise RuntimeError("Konversi PDF ke gambar dibatasi maksimal 60 halaman per file.")

        scale = 2.0 if quality_name == "high" else (1.5 if quality_name == "standard" else 1.15)
        if total == 1:
            pix = doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=(target in {"png", "webp"}))
            img = Image.frombytes("RGBA" if pix.alpha else "RGB", (pix.width, pix.height), pix.samples)
            out_path = output_base.with_suffix(f".{target}")
            _save_pillow_image(img, out_path, target, quality_name)
            return out_path, target

        zip_path = output_base.with_suffix(".zip")
        temp_img = output_base.parent / f"{output_base.name}_tmp.{target}"
        try:
            with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                for i, page in enumerate(doc):
                    pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=(target in {"png", "webp"}))
                    img = Image.frombytes("RGBA" if pix.alpha else "RGB", (pix.width, pix.height), pix.samples)
                    _save_pillow_image(img, temp_img, target, quality_name)
                    archive.write(temp_img, arcname=f"halaman-{i + 1:03d}.{target}")
                    if on_progress:
                        on_progress(min(95, int((i + 1) / total * 95)))
        finally:
            temp_img.unlink(missing_ok=True)
        return zip_path, "zip"
    finally:
        doc.close()


def _convert_document_sync(input_path: Path, ext: str, output_base: Path, target: str, quality_name: str, on_progress=None) -> tuple[Path, str]:
    if ext == ".pdf":
        if target == "docx":
            out = output_base.with_suffix(".docx")
            _convert_pdf_to_docx(input_path, out, on_progress=on_progress)
            return out, "docx"
        if target in {"png", "jpg", "webp"}:
            return _convert_pdf_to_images(input_path, output_base, target, quality_name, on_progress=on_progress)
        if target == "txt":
            import fitz

            doc = fitz.open(str(input_path))
            try:
                if doc.is_encrypted:
                    raise RuntimeError("File PDF terkunci kata sandi.")
                chunks = [page.get_text("text").strip() for page in doc]
            finally:
                doc.close()
            out = output_base.with_suffix(".txt")
            out.write_text("\n\n".join(c for c in chunks if c) or "(Tidak ada teks yang dapat diekstrak)", encoding="utf-8")
            return out, "txt"

    if ext == ".docx":
        if target == "pdf":
            out = output_base.with_suffix(".pdf")
            _render_docx_to_pdf(input_path, out)
            return out, "pdf"
        if target == "txt":
            import docx

            try:
                doc = docx.Document(str(input_path))
            except Exception as exc:
                raise RuntimeError("File Word (.docx) tidak valid.") from exc
            lines = [p.text for p in doc.paragraphs if p.text.strip()]
            for tbl in doc.tables:
                for row in tbl.rows:
                    lines.append("\t".join(cell.text.strip() for cell in row.cells))
            out = output_base.with_suffix(".txt")
            out.write_text("\n\n".join(lines), encoding="utf-8")
            return out, "txt"

    if ext in {".txt", ".md", ".csv"}:
        raw_text = input_path.read_text(encoding="utf-8", errors="replace")
        if target == "docx":
            import docx

            doc = docx.Document()
            for line in raw_text.splitlines():
                stripped = line.strip()
                if stripped.startswith("# "):
                    doc.add_heading(stripped[2:].strip(), level=1)
                elif stripped.startswith("## "):
                    doc.add_heading(stripped[3:].strip(), level=2)
                elif stripped.startswith("### "):
                    doc.add_heading(stripped[4:].strip(), level=3)
                else:
                    doc.add_paragraph(line)
            out = output_base.with_suffix(".docx")
            doc.save(str(out))
            return out, "docx"
        if target == "pdf":
            pdf, family, is_unicode = _new_fpdf()
            usable_w = pdf.w - pdf.l_margin - pdf.r_margin
            for line in raw_text.splitlines():
                stripped = line.strip()
                pdf.set_x(pdf.l_margin)
                if not stripped:
                    pdf.ln(3)
                elif stripped.startswith("# "):
                    pdf.set_font(family, "B", 15)
                    pdf.multi_cell(usable_w, 7.5, _safe_pdf_text(stripped[2:].strip(), is_unicode))
                    pdf.ln(1.5)
                elif stripped.startswith("## "):
                    pdf.set_font(family, "B", 13)
                    pdf.multi_cell(usable_w, 6.8, _safe_pdf_text(stripped[3:].strip(), is_unicode))
                    pdf.ln(1)
                else:
                    pdf.set_font(family, "", 10.5)
                    pdf.multi_cell(usable_w, 5.8, _safe_pdf_text(line, is_unicode))
            out = output_base.with_suffix(".pdf")
            pdf.output(str(out))
            return out, "pdf"

    raise RuntimeError(f"Konversi dari '{ext}' ke '{target.upper()}' tidak didukung.")


async def process_file_conversion(job_id: str, input_path: Path) -> None:
    from .job_manager import JOBS, update_job

    job = JOBS[job_id]
    ext = str(job.get("_input_ext") or input_path.suffix).lower()
    target = str(job["output_kind"]).lower()
    quality_name = str(job.get("quality") or "standard")
    output_base = OUTPUT_DIR / job_id

    update_job(job_id, status="processing", stage="Memeriksa berkas", progress=10, message=f"Menyiapkan konversi ke {target.upper()}.")

    def report(pct: int) -> None:
        update_job(job_id, stage=f"Mengonversi ke {target.upper()}", progress=pct)

    update_job(job_id, stage=f"Mengonversi ke {target.upper()}", progress=25, message=f"Sedang memproses berkas menjadi {target.upper()}.")

    if ext in IMAGE_INPUT_EXTS:
        final_path, actual_ext = await asyncio.to_thread(_convert_image_sync, input_path, ext, output_base, target, quality_name)
    elif ext in DOC_INPUT_EXTS:
        final_path, actual_ext = await asyncio.to_thread(_convert_document_sync, input_path, ext, output_base, target, quality_name, report)
    else:
        raise RuntimeError(f"Format berkas '{ext or 'tidak dikenal'}' belum didukung.")

    if not final_path.is_file() or final_path.stat().st_size == 0:
        final_path.unlink(missing_ok=True)
        raise RuntimeError("Gagal menghasilkan file keluaran.")
    if final_path.stat().st_size > MAX_OUTPUT_BYTES:
        final_path.unlink(missing_ok=True)
        raise RuntimeError("Hasil konversi melebihi batas ukuran output.")

    stem = clean_stem(job["filename"])
    job["_output_path"] = str(final_path)
    job["_media_type"] = MIME_TYPES.get(actual_ext, "application/octet-stream")
    update_job(
        job_id,
        status="completed",
        stage="Selesai",
        progress=100,
        message="Konversi selesai dan siap diunduh.",
        output_kind=actual_ext,
        output_name=f"{stem}.{actual_ext}",
        output_size=final_path.stat().st_size,
    )


def merge_pdfs_sync(input_paths: list[Path], output_path: Path) -> int:
    import fitz

    if len(input_paths) < 2:
        raise RuntimeError("Pilih minimal 2 file PDF untuk digabungkan.")
    if len(input_paths) > 30:
        raise RuntimeError("Maksimal 30 file PDF dapat digabungkan sekaligus.")

    merged = fitz.open()
    total_pages = 0
    try:
        for idx, path in enumerate(input_paths, start=1):
            try:
                src = fitz.open(str(path))
            except Exception as exc:
                raise RuntimeError(f"File PDF ke-{idx} tidak dapat dibaca atau rusak.") from exc
            try:
                if src.is_encrypted:
                    raise RuntimeError(f"File PDF ke-{idx} terkunci kata sandi.")
                pages = len(src)
                if pages == 0:
                    raise RuntimeError(f"File PDF ke-{idx} tidak memiliki halaman.")
                total_pages += pages
                if total_pages > 500:
                    raise RuntimeError("Total halaman gabungan dibatasi maksimal 500 halaman.")
                merged.insert_pdf(src)
            finally:
                src.close()
        merged.save(str(output_path), deflate=True, garbage=3)
    finally:
        merged.close()
    return total_pages


def render_pdf_page_preview_sync(input_path: Path, page_num: int = 1) -> dict:
    import fitz

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi.")
        total = len(doc)
        if total == 0:
            raise RuntimeError("File PDF kosong.")
        safe_page = max(1, min(total, int(page_num)))
        page = doc[safe_page - 1]
        rect = page.rect
        scale = min(1.5, 900.0 / max(rect.width, 1.0))
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        png_b64 = base64.b64encode(pix.tobytes("png")).decode("ascii")
        return {
            "page": safe_page,
            "total_pages": total,
            "width": pix.width,
            "height": pix.height,
            "image": f"data:image/png;base64,{png_b64}",
        }
    finally:
        doc.close()


def sign_pdf_sync(
    input_path: Path,
    sig_bytes: bytes,
    output_path: Path,
    page_num: int,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    import fitz
    from PIL import Image

    if not sig_bytes:
        raise RuntimeError("Gambar tanda tangan kosong.")

    try:
        sig_img = Image.open(io.BytesIO(sig_bytes)).convert("RGBA")
        buf = io.BytesIO()
        sig_img.save(buf, format="PNG")
        clean_sig = buf.getvalue()
    except Exception as exc:
        raise RuntimeError("Gambar tanda tangan tidak valid. Gunakan gambar PNG/JPG.") from exc

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi.")
        total = len(doc)
        if total == 0:
            raise RuntimeError("File PDF kosong.")
        if page_num < 1 or page_num > total:
            raise RuntimeError(f"Nomor halaman harus antara 1 sampai {total}.")

        page = doc[page_num - 1]
        pw, ph = page.rect.width, page.rect.height

        nx = max(0.0, min(0.95, float(x)))
        ny = max(0.0, min(0.95, float(y)))
        nw = max(0.04, min(1.0 - nx, float(width)))
        nh = max(0.02, min(1.0 - ny, float(height)))

        target_rect = fitz.Rect(nx * pw, ny * ph, (nx + nw) * pw, (ny + nh) * ph)
        page.insert_image(target_rect, stream=clean_sig, keep_proportion=True, overlay=True)
        doc.save(str(output_path), deflate=True, garbage=3)
    finally:
        doc.close()


COMPRESS_LEVELS = {
    "light": {"jpg_q": 82, "webp_q": 82, "png_colors": 256, "max_dim": 2400, "pdf_max_dim": 1800, "pdf_q": 80},
    "balanced": {"jpg_q": 68, "webp_q": 68, "png_colors": 192, "max_dim": 1920, "pdf_max_dim": 1400, "pdf_q": 65},
    "strong": {"jpg_q": 50, "webp_q": 50, "png_colors": 128, "max_dim": 1400, "pdf_max_dim": 1000, "pdf_q": 48},
}


def _compress_image_bytes(raw: bytes, ext: str, cfg: dict) -> tuple[bytes, str]:
    from PIL import Image, ImageOps

    ext = ext.lower()
    if ext == ".svg":
        text = raw.decode("utf-8", errors="ignore")
        text = re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL)
        text = re.sub(r">\s+<", "><", text)
        text = re.sub(r"\s{2,}", " ", text).strip()
        out = text.encode("utf-8")
        return (out if len(out) < len(raw) else raw), "svg"

    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img)
    max_dim = cfg["max_dim"]
    if max(img.size) > max_dim:
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)

    buf = io.BytesIO()
    if ext in {".jpg", ".jpeg"}:
        if img.mode not in {"RGB", "L"}:
            img = img.convert("RGB")
        img.save(buf, format="JPEG", quality=cfg["jpg_q"], optimize=True, progressive=True)
        return buf.getvalue(), "jpg"

    if ext == ".webp":
        img.save(buf, format="WEBP", quality=cfg["webp_q"], method=6)
        return buf.getvalue(), "webp"

    if ext == ".png":
        has_alpha = img.mode in {"RGBA", "LA"} or (img.mode == "P" and "transparency" in img.info)
        if has_alpha:
            quant = img.convert("RGBA").quantize(colors=cfg["png_colors"], method=Image.Quantize.FASTOCTREE)
        else:
            quant = img.convert("RGB").quantize(colors=cfg["png_colors"], method=Image.Quantize.MEDIANCUT)
        quant.save(buf, format="PNG", optimize=True, compress_level=9)
        return buf.getvalue(), "png"

    # BMP / TIFF / GIF -> compress as optimized JPG (opaque) or PNG (transparent)
    if img.mode in {"RGBA", "LA"}:
        quant = img.convert("RGBA").quantize(colors=cfg["png_colors"], method=Image.Quantize.FASTOCTREE)
        quant.save(buf, format="PNG", optimize=True, compress_level=9)
        return buf.getvalue(), "png"
    img.convert("RGB").save(buf, format="JPEG", quality=cfg["jpg_q"], optimize=True, progressive=True)
    return buf.getvalue(), "jpg"


def _compress_pdf_sync(input_path: Path, output_path: Path, cfg: dict) -> None:
    import fitz
    from PIL import Image

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi.")
        if len(doc) == 0:
            raise RuntimeError("File PDF kosong.")

        seen_xrefs: set[int] = set()
        for page in doc:
            for img_info in page.get_images(full=True):
                xref = img_info[0]
                if xref in seen_xrefs:
                    continue
                seen_xrefs.add(xref)
                try:
                    base_img = doc.extract_image(xref)
                    img_bytes = base_img.get("image")
                    if not img_bytes or len(img_bytes) < 12_000:
                        continue
                    # Skip images with soft masks (transparency) to avoid artifacts
                    if img_info[1] != 0:
                        continue
                    pil_img = Image.open(io.BytesIO(img_bytes))
                    if pil_img.mode in {"RGBA", "LA"}:
                        continue
                    if pil_img.mode not in {"RGB", "L"}:
                        pil_img = pil_img.convert("RGB")
                    max_dim = cfg["pdf_max_dim"]
                    if max(pil_img.size) > max_dim:
                        pil_img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                    out_buf = io.BytesIO()
                    pil_img.save(out_buf, format="JPEG", quality=cfg["pdf_q"], optimize=True)
                    new_bytes = out_buf.getvalue()
                    if len(new_bytes) < len(img_bytes) * 0.92:
                        page.replace_image(xref, stream=new_bytes)
                except Exception:
                    continue

        doc.set_metadata({})
        doc.save(str(output_path), garbage=4, deflate=True, clean=True)
    finally:
        doc.close()


def _compress_ooxml_sync(input_path: Path, output_path: Path, cfg: dict) -> None:
    """Recompress embedded images inside .docx, .pptx, or .xlsx and repack with max deflate."""
    try:
        with zipfile.ZipFile(input_path, "r") as zin:
            with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
                for info in zin.infolist():
                    data = zin.read(info.filename)
                    lower = info.filename.lower()
                    ext = Path(lower).suffix
                    if "/media/" in lower and ext in {".jpg", ".jpeg", ".png", ".webp"} and len(data) >= 12_000:
                        try:
                            recompressed, _ = _compress_image_bytes(data, ext, cfg)
                            if len(recompressed) < len(data):
                                data = recompressed
                        except Exception:
                            pass
                    zout.writestr(info, data)
    except zipfile.BadZipFile as exc:
        raise RuntimeError("File dokumen Office rusak atau tidak valid.") from exc


def compress_file_sync(
    input_path: Path,
    original_name: str,
    output_base: Path,
    level: str = "balanced",
    target_kb: int | None = None,
) -> tuple[Path, str]:
    """Compress PDF, images (incl. HEIC), Office docs (.docx/.pptx/.xlsx), SVG, or archive other docs to ZIP."""
    cfg = COMPRESS_LEVELS.get(level, COMPRESS_LEVELS["balanced"])
    ext = Path(original_name or input_path.name).suffix.lower()
    orig_size = input_path.stat().st_size
    target_bytes = int(target_kb) * 1024 if target_kb and int(target_kb) >= 20 else None

    if ext == ".pdf":
        out = output_base.with_suffix(".pdf")
        if target_bytes and orig_size > target_bytes:
            # Try progressive levels to fit under target_kb
            for try_cfg in (
                cfg,
                {"pdf_max_dim": 1100, "pdf_q": 50},
                {"pdf_max_dim": 850, "pdf_q": 38},
                {"pdf_max_dim": 650, "pdf_q": 28},
            ):
                _compress_pdf_sync(input_path, out, try_cfg)
                if out.stat().st_size <= target_bytes:
                    break
        else:
            _compress_pdf_sync(input_path, out, cfg)
        if out.stat().st_size >= orig_size:
            shutil.copy2(input_path, out)
        return out, "pdf"

    if ext in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".svg", ".heic", ".heif"}:
        raw = input_path.read_bytes()
        try:
            if target_bytes and ext != ".svg":
                from PIL import Image, ImageOps
                pil = ImageOps.exif_transpose(Image.open(io.BytesIO(raw)))
                if pil.mode not in {"RGB", "L"}:
                    if pil.mode in {"RGBA", "LA"}:
                        bg = Image.new("RGB", pil.size, (255, 255, 255))
                        bg.paste(pil, mask=pil.split()[-1])
                        pil = bg
                    else:
                        pil = pil.convert("RGB")
                best = None
                for max_d in (1800, 1400, 1100, 850, 640, 480):
                    work = pil.copy()
                    if max(work.size) > max_d:
                        work.thumbnail((max_d, max_d), Image.Resampling.LANCZOS)
                    for q in (80, 65, 50, 38, 28, 20):
                        b = io.BytesIO()
                        work.save(b, format="JPEG", quality=q, optimize=True, progressive=True)
                        cand = b.getvalue()
                        best = cand
                        if len(cand) <= target_bytes:
                            out = output_base.with_suffix(".jpg")
                            out.write_bytes(cand)
                            return out, "jpg"
                out = output_base.with_suffix(".jpg")
                out.write_bytes(best or raw)
                return out, "jpg"

            comp_bytes, out_ext = _compress_image_bytes(raw, ext, cfg)
        except Exception as exc:
            raise RuntimeError("File gambar tidak dapat dibaca atau rusak.") from exc
        out = output_base.with_suffix(f".{out_ext}")
        if out_ext == ext.lstrip(".") and len(comp_bytes) >= len(raw):
            out.write_bytes(raw)
        else:
            out.write_bytes(comp_bytes)
        return out, out_ext

    if ext in {".docx", ".pptx", ".xlsx"}:
        out = output_base.with_suffix(ext)
        _compress_ooxml_sync(input_path, out, cfg)
        if out.stat().st_size >= orig_size:
            shutil.copy2(input_path, out)
        return out, ext.lstrip(".")

    # Any other document (TXT, CSV, JSON, HTML, MD, XML, RTF, ODT, etc.) -> maximum-compression ZIP
    out = output_base.with_suffix(".zip")
    arc_name = Path(original_name or "dokumen").name
    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zout:
        zout.write(input_path, arcname=arc_name)
    return out, "zip"


def _parse_page_spec(spec: str, total: int) -> list[int]:
    """Parse '1-3, 5, 7-8' into 0-based page indices."""
    indices: list[int] = []
    for part in (spec or "").replace(";", ",").split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            a_s, b_s = token.split("-", 1)
            if not a_s.strip().isdigit() or not b_s.strip().isdigit():
                raise RuntimeError(f"Rentang halaman '{token}' tidak valid. Contoh: 1-3, 5")
            a, b = int(a_s.strip()), int(b_s.strip())
            if a < 1 or b < 1 or a > total or b > total:
                raise RuntimeError(f"Nomor halaman harus antara 1 sampai {total}.")
            step = 1 if a <= b else -1
            for p in range(a, b + step, step):
                indices.append(p - 1)
        else:
            if not token.isdigit():
                raise RuntimeError(f"Nomor halaman '{token}' tidak valid.")
            p = int(token)
            if p < 1 or p > total:
                raise RuntimeError(f"Nomor halaman harus antara 1 sampai {total}.")
            indices.append(p - 1)
    return indices


def organize_pdf_sync(
    input_path: Path,
    output_path: Path,
    mode: str = "extract",
    pages_spec: str = "",
    rotate_deg: int = 0,
) -> int:
    """Split/extract pages, delete pages, or rotate pages in a PDF."""
    import fitz

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi. Buka kuncinya terlebih dahulu.")
        total = len(doc)
        if total == 0:
            raise RuntimeError("File PDF kosong.")

        rot = int(rotate_deg) % 360
        if rot not in {0, 90, 180, 270}:
            rot = 0

        if mode == "rotate":
            targets = _parse_page_spec(pages_spec, total) if pages_spec.strip() else list(range(total))
            for idx in set(targets):
                doc[idx].set_rotation((doc[idx].rotation + rot) % 360)
            doc.save(str(output_path), deflate=True, garbage=3)
            return len(doc)

        parsed = _parse_page_spec(pages_spec, total)
        if not parsed:
            raise RuntimeError(f"Masukkan nomor halaman (1 sampai {total}), misalnya: 1-3, 5.")

        if mode == "delete":
            to_remove = set(parsed)
            keep = [i for i in range(total) if i not in to_remove]
            if not keep:
                raise RuntimeError("Tidak boleh menghapus seluruh halaman PDF.")
            doc.select(keep)
        else:
            # extract / split
            doc.select(parsed)

        if rot:
            for page in doc:
                page.set_rotation((page.rotation + rot) % 360)

        doc.save(str(output_path), deflate=True, garbage=3)
        return len(doc)
    finally:
        doc.close()


def protect_unlock_pdf_sync(input_path: Path, output_path: Path, action: str, password: str) -> None:
    """Encrypt PDF with AES-256 password or decrypt an encrypted PDF using the provided password."""
    import fitz

    pwd = (password or "").strip()
    if not pwd:
        raise RuntimeError("Masukkan kata sandi PDF terlebih dahulu.")

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if action == "unlock":
            if not doc.is_encrypted:
                doc.save(str(output_path), deflate=True)
                return
            if not doc.authenticate(pwd):
                raise RuntimeError("Kata sandi salah. PDF tidak dapat dibuka.")
            doc.save(str(output_path), encryption=fitz.PDF_ENCRYPT_NONE, deflate=True, garbage=3)
        else:
            if doc.is_encrypted:
                raise RuntimeError("PDF ini sudah terkunci kata sandi.")
            perms = fitz.PDF_PERM_PRINT | fitz.PDF_PERM_COPY
            doc.save(
                str(output_path),
                encryption=fitz.PDF_ENCRYPT_AES_256,
                user_pw=pwd,
                owner_pw=pwd,
                permissions=perms,
                deflate=True,
                garbage=3,
            )
    finally:
        doc.close()


def watermark_pdf_sync(
    input_path: Path,
    output_path: Path,
    watermark_text: str = "",
    add_page_numbers: bool = False,
) -> int:
    """Stamp subtle text watermark and/or bottom-center page numbers onto every page of a PDF."""
    import fitz

    wm = (watermark_text or "").strip()[:80]
    if not wm and not add_page_numbers:
        raise RuntimeError("Isi teks watermark atau aktifkan nomor halaman.")

    try:
        doc = fitz.open(str(input_path))
    except Exception as exc:
        raise RuntimeError("File PDF tidak dapat dibaca atau rusak.") from exc

    try:
        if doc.is_encrypted:
            raise RuntimeError("File PDF terkunci kata sandi.")
        total = len(doc)
        if total == 0:
            raise RuntimeError("File PDF kosong.")

        for idx, page in enumerate(doc, start=1):
            pw, ph = page.rect.width, page.rect.height
            if wm:
                font_size = max(24.0, min(56.0, pw / max(len(wm) * 0.72, 6.0)))
                tw = fitz.get_text_length(wm, fontname="helv", fontsize=font_size)
                pt = fitz.Point((pw - tw) / 2.0, ph / 2.0)
                page.insert_text(
                    pt,
                    wm,
                    fontname="helv",
                    fontsize=font_size,
                    color=(0.45, 0.45, 0.52),
                    fill_opacity=0.22,
                    overlay=True,
                )
            if add_page_numbers:
                label = f"{idx} / {total}"
                box = fitz.Rect(0, ph - 32, pw, ph - 10)
                page.insert_textbox(
                    box,
                    label,
                    fontname="helv",
                    fontsize=10,
                    color=(0.35, 0.35, 0.42),
                    align=fitz.TEXT_ALIGN_CENTER,
                    overlay=True,
                )
        doc.save(str(output_path), deflate=True, garbage=3)
        return total
    finally:
        doc.close()


RESIZE_PRESETS = {
    "3x4": (354, 472),
    "4x6": (472, 709),
    "2x3": (236, 354),
    "ig_square": (1080, 1080),
    "hd": (1920, 1080),
}


def resize_image_sync(
    input_path: Path,
    original_name: str,
    output_base: Path,
    preset: str = "3x4",
    width: int = 0,
    height: int = 0,
    output_format: str = "jpg",
) -> tuple[Path, str]:
    """Resize & smart center-crop image for pas foto (3x4, 4x6, 2x3) or custom pixel dimensions."""
    from PIL import Image, ImageOps

    target_fmt = output_format if output_format in {"jpg", "png", "webp"} else "jpg"
    if preset in RESIZE_PRESETS:
        tw, th = RESIZE_PRESETS[preset]
    else:
        tw, th = max(32, min(4096, int(width or 1080))), max(32, min(4096, int(height or 1080)))

    try:
        img = ImageOps.exif_transpose(Image.open(input_path))
    except Exception as exc:
        raise RuntimeError("File gambar tidak dapat dibaca atau rusak.") from exc

    fitted = ImageOps.fit(img, (tw, th), method=Image.Resampling.LANCZOS, centering=(0.5, 0.38))
    out = output_base.with_suffix(f".{target_fmt}")
    _save_pillow_image(fitted, out, target_fmt, "high")
    return out, target_fmt


def images_to_pdf_sync(input_paths: list[Path], output_path: Path, page_size: str = "a4") -> int:
    """Combine 1..50 images (JPG/PNG/WebP/BMP/GIF/TIFF/SVG) into a multi-page PDF."""
    import fitz
    from PIL import Image, ImageOps

    if not input_paths:
        raise RuntimeError("Pilih minimal 1 gambar untuk diubah menjadi PDF.")
    if len(input_paths) > 50:
        raise RuntimeError("Maksimal 50 gambar dapat digabungkan menjadi PDF sekaligus.")

    pdf = fitz.open()
    try:
        for idx, path in enumerate(input_paths, start=1):
            ext = path.suffix.lower()
            try:
                if ext == ".svg":
                    raw_svg = _sanitize_svg(path.read_bytes())
                    svg_doc = fitz.open(stream=raw_svg, filetype="svg")
                    try:
                        pix = svg_doc[0].get_pixmap(matrix=fitz.Matrix(2.0, 2.0), alpha=True)
                        pil_img = Image.frombytes("RGBA", (pix.width, pix.height), pix.samples)
                    finally:
                        svg_doc.close()
                else:
                    pil_img = Image.open(path)
                    pil_img = ImageOps.exif_transpose(pil_img)
            except Exception as exc:
                raise RuntimeError(f"Gambar ke-{idx} tidak dapat dibaca atau rusak.") from exc

            if pil_img.mode in {"RGBA", "LA"} or (pil_img.mode == "P" and "transparency" in pil_img.info):
                rgba = pil_img.convert("RGBA")
                bg = Image.new("RGB", rgba.size, (255, 255, 255))
                bg.paste(rgba, mask=rgba.split()[-1])
                rgb = bg
            else:
                rgb = pil_img.convert("RGB")

            iw, ih = rgb.size
            if max(iw, ih) > 2400:
                rgb.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
                iw, ih = rgb.size

            buf = io.BytesIO()
            rgb.save(buf, format="JPEG", quality=88, optimize=True)
            img_bytes = buf.getvalue()

            if page_size == "original":
                # 72 pt per inch, cap around reasonable PDF dimensions while keeping aspect ratio
                scale = 72.0 / 96.0
                pw, ph = max(72.0, iw * scale), max(72.0, ih * scale)
                page = pdf.new_page(width=pw, height=ph)
                page.insert_image(fitz.Rect(0, 0, pw, ph), stream=img_bytes)
            else:
                # A4 auto-oriented (portrait or landscape) with 28pt clean margin
                pw, ph = (841.89, 595.28) if iw > ih else (595.28, 841.89)
                margin = 28.0
                avail_w, avail_h = pw - 2 * margin, ph - 2 * margin
                ratio = min(avail_w / max(iw, 1), avail_h / max(ih, 1))
                dw, dh = iw * ratio, ih * ratio
                x0 = (pw - dw) / 2.0
                y0 = (ph - dh) / 2.0
                page = pdf.new_page(width=pw, height=ph)
                page.insert_image(fitz.Rect(x0, y0, x0 + dw, y0 + dh), stream=img_bytes)

        pdf.save(str(output_path), deflate=True, garbage=3)
        return len(pdf)
    finally:
        pdf.close()
