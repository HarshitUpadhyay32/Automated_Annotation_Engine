"""
Universal File Converter & Signature Validator Service.
Handles visual images, PDFs, Word documents, presentations, and all FFmpeg-supported audio formats.
"""

import io
import os
import re
import json
import shutil
import zipfile
import logging
import subprocess
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont
import cairosvg

# Register HEIF/HEIC/AVIF support if available
try:
    import pillow_heif
    pillow_heif.register_heif_opener()
    HEIF_AVAILABLE = True
except ImportError:
    HEIF_AVAILABLE = False

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False

try:
    from pptx import Presentation
    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False

try:
    import docx
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False

logger = logging.getLogger(__name__)


# ── File Signature (Magic Bytes) Detection ────────────────────────────────────

def detect_visual_or_doc_signature(header: bytes, ext: str) -> Tuple[bool, str]:
    """
    Validate file magic bytes against expected visual/document/presentation formats.
    Returns (is_valid, detected_format_label).
    """
    if not header or len(header) < 4:
        return False, "Empty or truncated file"

    # PNG
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return True, "PNG Image"
    # JPEG / JPG
    if header.startswith(b"\xff\xd8\xff"):
        return True, "JPEG Image"
    # GIF
    if header.startswith((b"GIF87a", b"GIF89a")):
        return True, "GIF Image"
    # BMP
    if header.startswith(b"BM"):
        return True, "BMP Image"
    # WEBP (RIFF....WEBP)
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
        return True, "WEBP Image"
    # TIFF (little-endian II*\x00 or big-endian MM\x00*)
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return True, "TIFF Image"
    # HEIC / HEIF / AVIF (ISO Base Media File Format: ....ftyp)
    if len(header) >= 12 and header[4:8] == b"ftyp":
        brand = header[8:12].decode("ascii", errors="ignore").lower()
        if brand in ("heic", "heix", "hevc", "hevx", "mif1", "msf1"):
            return True, "HEIC/HEIF Image"
        if brand in ("avif", "avis"):
            return True, "AVIF Image"
        if ext in (".heic", ".heif"):
            return True, "HEIC/HEIF Image"
        if ext == ".avif":
            return True, "AVIF Image"
    # SVG (XML or <svg tag)
    text_head = header[:512].decode("utf-8", errors="ignore").lstrip().lower()
    if ext == ".svg" and ("<svg" in text_head or text_head.startswith("<?xml")):
        return True, "SVG Vector"
    # PDF
    if header.startswith(b"%PDF-"):
        return True, "PDF Document"
    # ZIP-based formats: DOCX, PPTX, ODP
    if header.startswith((b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")):
        if ext == ".docx":
            return True, "DOCX Document"
        if ext == ".pptx":
            return True, "PPTX Presentation"
        if ext == ".odp":
            return True, "ODP Presentation"
        return True, "ZIP Document"
    # Legacy OLE2 binary Office: DOC, PPT
    if header.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        if ext == ".doc":
            return True, "DOC Document"
        if ext == ".ppt":
            return True, "PPT Presentation"
        return True, "Legacy Office Document"
    # RTF or plain-text .doc
    if ext == ".doc" and (header.startswith(b"{\\rtf") or text_head.isprintable()):
        return True, "DOC/RTF Document"

    return False, f"Unrecognized or corrupted file signature for '{ext}'"


def detect_audio_signature(header: bytes, ext: str) -> Tuple[bool, str]:
    """
    Validate audio file magic bytes. Returns (is_valid, detected_format_label).
    """
    if not header or len(header) < 4:
        return False, "Empty or truncated audio file"

    # MP3 (ID3 tag or MPEG frame sync)
    if header.startswith(b"ID3") or (header[0] == 0xFF and (header[1] & 0xE0) == 0xE0):
        return True, "MP3 Audio"
    # WAV (RIFF....WAVE)
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WAVE":
        return True, "WAV Audio"
    # AIFF / AIFC
    if header.startswith(b"FORM") and len(header) >= 12 and header[8:12] in (b"AIFF", b"AIFC"):
        return True, "AIFF Audio"
    # FLAC
    if header.startswith(b"fLaC"):
        return True, "FLAC Audio"
    # OGG / OPUS
    if header.startswith(b"OggS"):
        return True, "OGG/OPUS Audio"
    # WEBM / Matroska
    if header.startswith(b"\x1a\x45\xdf\xa3"):
        return True, "WEBM Audio"
    # M4A / MP4 / AAC in MP4 container
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return True, "M4A/AAC Audio"
    # Raw ADTS AAC
    if header[0] == 0xFF and (header[1] & 0xF6) == 0xF0:
        return True, "AAC Audio"
    # WMA / ASF
    if header.startswith(b"\x30\x26\xb2\x75\x8e\x66\xcf\x11"):
        return True, "WMA Audio"
    # AMR
    if header.startswith((b"#!AMR\n", b"#!AMR-WB\n")):
        return True, "AMR Audio"
    # CAF (Core Audio Format)
    if header.startswith(b"caff"):
        return True, "CAF Audio"

    # Allow other FFmpeg-supported formats to be verified by ffprobe
    if ext in {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".wma", ".aiff", ".aif", ".amr", ".caf", ".webm", ".mp4", ".3gp", ".ac3", ".dts", ".mka", ".mpeg", ".mpg", ".mpga"}:
        return True, f"{ext.lstrip('.').upper()} Audio"

    return False, f"Unrecognized or corrupted audio signature for '{ext}'"


# ── Font & Canvas Helpers for Document/Slide Rendering ────────────────────────

def _get_font(size: int = 24, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a clean system font on macOS/Linux with fallback."""
    candidates = [
        "/System/Library/Fonts/Helvetica.ttc",
        "/System/Library/Fonts/SFNS.ttf",
        "/Library/Fonts/Arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _render_text_blocks_to_pages(
    pages_content: List[Dict[str, Any]],
    out_dir: Path,
    canvas_size: Tuple[int, int] = (1280, 720),
    is_slide: bool = True,
) -> List[Path]:
    """
    Render structured text/title/image blocks onto clean white 1280x720 (or document) PNGs.
    Each item in pages_content: {"title": str, "lines": List[str], "images": List[bytes]}
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered_paths: List[Path] = []
    w, h = canvas_size

    title_font = _get_font(34 if is_slide else 30, bold=True)
    body_font = _get_font(22 if is_slide else 20, bold=False)
    footer_font = _get_font(14, bold=False)

    if not pages_content:
        pages_content = [{"title": "Document Preview", "lines": ["(No extractable text found in this document)"], "images": []}]

    for idx, page in enumerate(pages_content, start=1):
        img = Image.new("RGB", (w, h), (255, 255, 255))
        draw = ImageDraw.Draw(img)

        # Subtle top PW Royal Blue accent bar
        draw.rectangle([0, 0, w, 8], fill=(90, 75, 218))

        y_cursor = 36
        margin_x = 56
        max_text_w = w - margin_x * 2

        title = (page.get("title") or "").strip()
        if title:
            wrapped_title = textwrap.wrap(title, width=55)
            for tline in wrapped_title[:3]:
                draw.text((margin_x, y_cursor), tline, fill=(26, 26, 46), font=title_font)
                y_cursor += 42
            # Divider line
            draw.line([(margin_x, y_cursor + 4), (w - margin_x, y_cursor + 4)], fill=(234, 236, 239), width=2)
            y_cursor += 22

        # Draw embedded image if present (e.g. from PPTX/DOCX)
        images = page.get("images") or []
        text_area_w = max_text_w
        if images:
            try:
                emb = Image.open(io.BytesIO(images[0])).convert("RGBA")
                max_img_w = int(w * 0.42)
                max_img_h = h - y_cursor - 60
                ratio = min(max_img_w / max(1, emb.width), max_img_h / max(1, emb.height), 1.0)
                new_iw, new_ih = max(1, int(emb.width * ratio)), max(1, int(emb.height * ratio))
                emb_resized = emb.resize((new_iw, new_ih), Image.Resampling.LANCZOS)
                img_x = w - margin_x - new_iw
                img.paste(emb_resized, (img_x, y_cursor), emb_resized)
                text_area_w = w - margin_x * 2 - new_iw - 24
            except Exception as e:
                logger.warning(f"Failed to embed image on page {idx}: {e}")

        # Draw body lines
        chars_per_line = max(35, int(text_area_w / 12))
        for raw_line in page.get("lines") or []:
            raw_line = raw_line.strip()
            if not raw_line:
                y_cursor += 12
                continue
            for wline in textwrap.wrap(raw_line, width=chars_per_line):
                if y_cursor > h - 55:
                    break
                draw.text((margin_x, y_cursor), wline, fill=(55, 65, 81), font=body_font)
                y_cursor += 30
            y_cursor += 6
            if y_cursor > h - 55:
                break

        # Page/slide indicator footer
        label = f"Slide {idx} of {len(pages_content)}" if is_slide else f"Page {idx} of {len(pages_content)}"
        draw.text((margin_x, h - 34), label, fill=(107, 114, 128), font=footer_font)

        out_path = out_dir / f"page_{idx}.png"
        img.save(out_path, format="PNG")
        rendered_paths.append(out_path)

    return rendered_paths


# ── Visual / Document / Presentation Converters ───────────────────────────────

def convert_visual_to_png(input_path: Path, out_png: Path) -> List[Path]:
    """Convert any supported visual image format (PNG, JPG, WEBP, GIF, BMP, TIFF, SVG, HEIC, HEIF, AVIF) to PNG."""
    ext = input_path.suffix.lower()
    out_png.parent.mkdir(parents=True, exist_ok=True)

    if ext == ".svg":
        cairosvg.svg2png(url=str(input_path), write_to=str(out_png), output_width=1280)
        return [out_png]

    with Image.open(input_path) as img:
        # For animated GIFs/WEBPs, take the first frame cleanly
        if getattr(img, "is_animated", False):
            img.seek(0)
        rgba = img.convert("RGBA")
        # Composite onto white background so transparent PNGs/SVGs look crisp
        bg = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        bg.paste(rgba, (0, 0), rgba)
        bg.convert("RGB").save(out_png, format="PNG")

    return [out_png]


def convert_pdf_to_pages(pdf_path: Path, out_dir: Path) -> List[Path]:
    """Render each page of a PDF to PNG using PyMuPDF."""
    if not PYMUPDF_AVAILABLE:
        raise RuntimeError("PyMuPDF (fitz) is not installed on the server.")
    out_dir.mkdir(parents=True, exist_ok=True)
    rendered: List[Path] = []

    doc = fitz.open(str(pdf_path))
    try:
        if len(doc) == 0:
            raise ValueError("PDF file contains 0 pages.")
        # Render at 2x scale (~144 DPI) for sharp math/diagrams
        matrix = fitz.Matrix(2.0, 2.0)
        for i, page in enumerate(doc, start=1):
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            out_path = out_dir / f"page_{i}.png"
            pix.save(str(out_path))
            rendered.append(out_path)
    finally:
        doc.close()

    return rendered


def convert_pptx_to_pages(pptx_path: Path, out_dir: Path) -> List[Path]:
    """Extract slides from PPTX and render each slide to a 1280x720 PNG."""
    if not PPTX_AVAILABLE:
        raise RuntimeError("python-pptx is not installed on the server.")
    prs = Presentation(str(pptx_path))
    if len(prs.slides) == 0:
        raise ValueError("PPTX presentation contains 0 slides.")

    pages_content: List[Dict[str, Any]] = []
    for idx, slide in enumerate(prs.slides, start=1):
        title_text = ""
        lines: List[str] = []
        images: List[bytes] = []

        if slide.shapes.title and slide.shapes.title.has_text_frame:
            title_text = slide.shapes.title.text_frame.text.strip()

        for shape in slide.shapes:
            if shape == slide.shapes.title:
                continue
            if shape.has_text_frame:
                for p in shape.text_frame.paragraphs:
                    txt = p.text.strip()
                    if txt:
                        lines.append(txt)
            if shape.has_table:
                for row in shape.table.rows:
                    row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                    if row_txt:
                        lines.append(row_txt)
            # Extract embedded image if present
            if shape.shape_type == 13:  # PICTURE
                try:
                    images.append(shape.image.blob)
                except Exception:
                    pass

        pages_content.append({
            "title": title_text or f"Slide {idx}",
            "lines": lines or ["(Slide content)"],
            "images": images,
        })

    return _render_text_blocks_to_pages(pages_content, out_dir, canvas_size=(1280, 720), is_slide=True)


def convert_odp_to_pages(odp_path: Path, out_dir: Path) -> List[Path]:
    """Extract slides from ODP (OpenDocument Presentation ZIP) and render to PNGs."""
    pages_content: List[Dict[str, Any]] = []
    with zipfile.ZipFile(odp_path, "r") as zf:
        if "content.xml" not in zf.namelist():
            raise ValueError("Invalid ODP file: missing content.xml")
        xml_bytes = zf.read("content.xml")
        root = ET.fromstring(xml_bytes)

        # Find all draw:page elements regardless of namespace prefix
        draw_pages = [el for el in root.iter() if el.tag.endswith("}page") or el.tag == "page"]
        if not draw_pages:
            raise ValueError("ODP presentation contains 0 slides.")

        for idx, page_el in enumerate(draw_pages, start=1):
            texts: List[str] = []
            images: List[bytes] = []
            for el in page_el.iter():
                if el.tag.endswith("}p") or el.tag.endswith("}h"):
                    txt = "".join(el.itertext()).strip()
                    if txt:
                        texts.append(txt)
                if el.tag.endswith("}image"):
                    href = next((v for k, v in el.attrib.items() if k.endswith("href")), None)
                    if href and href in zf.namelist():
                        try:
                            images.append(zf.read(href))
                        except Exception:
                            pass

            title = texts[0] if texts else f"Slide {idx}"
            lines = texts[1:] if len(texts) > 1 else (texts if texts else ["(Slide content)"])
            pages_content.append({"title": title, "lines": lines, "images": images})

    return _render_text_blocks_to_pages(pages_content, out_dir, canvas_size=(1280, 720), is_slide=True)


def convert_docx_to_pages(docx_path: Path, out_dir: Path) -> List[Path]:
    """Extract text, tables, and embedded images from DOCX and paginate into PNG pages."""
    if not DOCX_AVAILABLE:
        raise RuntimeError("python-docx is not installed on the server.")
    document = docx.Document(str(docx_path))

    all_lines: List[str] = []
    doc_images: List[bytes] = []

    for para in document.paragraphs:
        txt = para.text.strip()
        if txt:
            all_lines.append(txt)

    for table in document.tables:
        for row in table.rows:
            row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_txt:
                all_lines.append(row_txt)

    # Extract embedded images from docx archive
    try:
        with zipfile.ZipFile(docx_path, "r") as zf:
            for name in zf.namelist():
                if name.startswith("word/media/") and name.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")):
                    doc_images.append(zf.read(name))
    except Exception:
        pass

    # Paginate (~16 lines per page)
    lines_per_page = 16
    pages_content: List[Dict[str, Any]] = []
    if not all_lines and not doc_images:
        pages_content.append({"title": docx_path.stem, "lines": ["(Empty document)"], "images": []})
    else:
        chunks = [all_lines[i:i + lines_per_page] for i in range(0, max(1, len(all_lines)), lines_per_page)]
        for i, chunk in enumerate(chunks):
            pages_content.append({
                "title": docx_path.stem if i == 0 else f"{docx_path.stem} (cont.)",
                "lines": chunk,
                "images": [doc_images[i]] if i < len(doc_images) else [],
            })

    return _render_text_blocks_to_pages(pages_content, out_dir, canvas_size=(1280, 720), is_slide=False)


def convert_legacy_office_to_pages(file_path: Path, out_dir: Path) -> List[Path]:
    """
    Convert legacy .doc or .ppt files.
    Uses macOS textutil for .doc, or LibreOffice soffice if available, with clean text extraction fallback.
    """
    ext = file_path.suffix.lower()
    extracted_text = ""

    # Try LibreOffice if installed
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if soffice and PYMUPDF_AVAILABLE:
        try:
            tmp_pdf_dir = out_dir / "_tmp_pdf"
            tmp_pdf_dir.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(tmp_pdf_dir), str(file_path)],
                check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30
            )
            pdf_files = list(tmp_pdf_dir.glob("*.pdf"))
            if pdf_files:
                pages = convert_pdf_to_pages(pdf_files[0], out_dir)
                shutil.rmtree(tmp_pdf_dir, ignore_errors=True)
                return pages
        except Exception as e:
            logger.warning(f"LibreOffice conversion failed: {e}")

    # Try macOS textutil for .doc
    if ext == ".doc" and os.path.exists("/usr/bin/textutil"):
        try:
            res = subprocess.run(
                ["/usr/bin/textutil", "-convert", "txt", "-stdout", str(file_path)],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True, timeout=15
            )
            extracted_text = res.stdout.strip()
        except Exception as e:
            logger.warning(f"textutil failed for {file_path}: {e}")

    # Fallback: extract readable UTF-8/ASCII strings from binary .ppt/.doc
    if not extracted_text:
        raw = file_path.read_bytes()
        # Try UTF-16LE strings (common in MS Office OLE2) and ASCII strings
        ascii_runs = re.findall(rb"[A-Za-z0-9 ,.;:?!()=+\-*/^]{8,}", raw)
        extracted_text = "\n".join(r.decode("ascii", errors="ignore").strip() for r in ascii_runs[:80])

    if not extracted_text:
        raise ValueError(f"Could not extract readable content from {ext.upper()} file. Please convert to PDF or {ext}x.")

    lines = [ln.strip() for ln in extracted_text.splitlines() if ln.strip()]
    lines_per_page = 15
    chunks = [lines[i:i + lines_per_page] for i in range(0, len(lines), lines_per_page)]
    pages_content = [
        {"title": file_path.stem if i == 0 else f"{file_path.stem} (Page {i+1})", "lines": chunk, "images": []}
        for i, chunk in enumerate(chunks)
    ]
    return _render_text_blocks_to_pages(pages_content, out_dir, canvas_size=(1280, 720), is_slide=(ext == ".ppt"))


def process_uploaded_visual_or_doc(
    saved_path: Path,
    file_id: str,
    converted_base_dir: Path,
    active_images_dir: Path,
) -> Dict[str, Any]:
    """
    Master dispatcher: converts any uploaded image, PDF, DOCX, DOC, PPTX, PPT, or ODP
    into one or more PNG pages, sets page 1 as the active PNG for the pipeline, and returns metadata.
    """
    ext = saved_path.suffix.lower()
    file_out_dir = converted_base_dir / file_id
    file_out_dir.mkdir(parents=True, exist_ok=True)
    active_png_path = active_images_dir / f"{file_id}.png"

    if ext in {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".svg", ".heic", ".heif", ".avif"}:
        page_paths = convert_visual_to_png(saved_path, file_out_dir / "page_1.png")
    elif ext == ".pdf":
        page_paths = convert_pdf_to_pages(saved_path, file_out_dir)
    elif ext == ".pptx":
        page_paths = convert_pptx_to_pages(saved_path, file_out_dir)
    elif ext == ".odp":
        page_paths = convert_odp_to_pages(saved_path, file_out_dir)
    elif ext == ".docx":
        page_paths = convert_docx_to_pages(saved_path, file_out_dir)
    elif ext in {".doc", ".ppt"}:
        page_paths = convert_legacy_office_to_pages(saved_path, file_out_dir)
    else:
        raise ValueError(f"Unsupported visual/document format: {ext}")

    if not page_paths:
        raise ValueError("Conversion produced 0 pages.")

    # Copy page 1 to active_images_dir/{file_id}.png so Gemini & VideoRenderer use it immediately
    shutil.copyfile(page_paths[0], active_png_path)

    pages_meta = [
        {
            "page_number": i,
            "filename": p.name,
            "preview_url": f"/api/v1/upload/preview/{file_id}?page={i}",
        }
        for i, p in enumerate(page_paths, start=1)
    ]

    metadata = {
        "file_id": file_id,
        "total_pages": len(page_paths),
        "selected_page": 1,
        "pages": pages_meta,
    }
    (converted_base_dir / f"{file_id}.json").write_text(json.dumps(metadata, indent=2))
    return metadata


# ── Audio Validation & FFmpeg Normalization ───────────────────────────────────

def probe_and_normalize_audio(input_path: Path, normalized_wav_path: Path) -> Dict[str, Any]:
    """
    1. Validate audio stream using ffprobe (detects corrupted/non-audio files).
    2. Normalize audio using FFmpeg to 16kHz mono PCM WAV for optimal Whisper transcription.
    3. Original input_path is preserved untouched for final video rendering.
    """
    probe_cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=codec_name,sample_rate,channels:format=duration,format_name",
        "-of", "json",
        str(input_path),
    ]
    probe_res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if probe_res.returncode != 0:
        raise ValueError(f"Corrupted or unsupported audio file: {probe_res.stderr.strip() or 'ffprobe failed'}")

    try:
        probe_data = json.loads(probe_res.stdout or "{}")
    except json.JSONDecodeError:
        probe_data = {}

    streams = probe_data.get("streams", [])
    if not streams:
        raise ValueError("No valid audio stream found in the uploaded file.")

    fmt_info = probe_data.get("format", {})
    stream_info = streams[0]
    duration = float(fmt_info.get("duration") or 0.0)
    codec = stream_info.get("codec_name", "unknown")

    # Normalize audio via FFmpeg for Whisper (16kHz mono, loudnorm)
    norm_cmd = [
        "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-vn",
        "-ar", "16000",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
        str(normalized_wav_path),
    ]
    norm_res = subprocess.run(norm_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if norm_res.returncode != 0 or not normalized_wav_path.exists():
        # Fallback without loudnorm filter if stream is very short (<0.5s)
        fallback_cmd = [
            "ffmpeg", "-y", "-i", str(input_path),
            "-vn", "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le",
            str(normalized_wav_path),
        ]
        fb_res = subprocess.run(fallback_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if fb_res.returncode != 0 or not normalized_wav_path.exists():
            raise ValueError(f"FFmpeg audio normalization failed: {fb_res.stderr[-300:]}")

    return {
        "duration": duration,
        "codec": codec,
        "normalized_path": str(normalized_wav_path),
    }
