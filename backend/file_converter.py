import asyncio
import base64
import io
import os
import re
import shutil
import zipfile
from pathlib import Path

from .config import MAX_OUTPUT_BYTES, OUTPUT_DIR

IMAGE_INPUT_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".bmp", ".gif", ".tiff", ".tif", ".ico"}
DOC_INPUT_EXTS = {".pdf", ".docx", ".txt", ".md"}

IMAGE_OUTPUTS = {"png", "jpg", "webp", "svg", "ico", "bmp", "pdf"}
DOC_OUTPUTS = {"pdf", "docx", "png", "jpg", "webp", "txt"}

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
    if ext in {".txt", ".md"}:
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

    if ext in {".txt", ".md"}:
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
