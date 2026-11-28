"""
Input validation utilities — validate file extensions, MIME types, sizes, and magic-byte signatures.
"""

from fastapi import UploadFile, HTTPException
from app.config.settings import settings
from app.services.file_converter import detect_visual_or_doc_signature, detect_audio_signature


ALLOWED_IMAGE_EXTENSIONS = {
    # Visual
    ".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif", ".svg", ".heic", ".heif", ".avif",
    # Documents
    ".pdf", ".doc", ".docx",
    # Presentations
    ".ppt", ".pptx", ".odp",
}

ALLOWED_AUDIO_EXTENSIONS = {
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus",
    ".wma", ".aiff", ".aif", ".amr", ".caf", ".webm", ".mp4",
    ".3gp", ".ac3", ".dts", ".mka", ".mpeg", ".mpg", ".mpga",
}


def get_file_extension(filename: str) -> str:
    if "." not in filename:
        return ""
    return "." + filename.rsplit(".", 1)[-1].lower()


async def validate_image_file(file: UploadFile) -> str:
    """
    Validate uploaded visual image, document, or presentation file.
    Checks extension, size, and magic-byte file signature.
    Returns the detected format label.
    """
    ext = get_file_extension(file.filename or "")
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file format '{ext or 'unknown'}'. "
                "Supported visual/document formats: PNG, JPG, JPEG, WEBP, GIF, BMP, TIFF, SVG, HEIC, HEIF, AVIF, "
                "PDF, DOC, DOCX, PPT, PPTX, ODP."
            ),
        )

    # Check file size
    file.file.seek(0, 2)
    size_bytes = file.file.tell()
    file.file.seek(0)

    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")

    max_bytes = settings.MAX_IMAGE_SIZE_MB * 1024 * 1024
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"File is too large ({size_bytes / 1024 / 1024:.1f} MB). Maximum allowed: {settings.MAX_IMAGE_SIZE_MB} MB.",
        )

    # Validate file signature (magic bytes)
    header = file.file.read(512)
    file.file.seek(0)
    is_valid, detected_format = detect_visual_or_doc_signature(header, ext)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid or corrupted file: {detected_format}. Please upload a valid {ext.upper().lstrip('.')} file.",
        )

    return detected_format


async def validate_audio_file(file: UploadFile) -> str:
    """
    Validate uploaded audio file (supports MP3, WAV, M4A, AAC, FLAC, OGG, OPUS, WMA, AIFF, AMR, CAF, etc.).
    Checks extension, size, and magic-byte signature.
    Returns detected format label.
    """
    ext = get_file_extension(file.filename or "")
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported audio format '{ext or 'unknown'}'. "
                "Supported audio formats: MP3, WAV, M4A, AAC, FLAC, OGG, OPUS, WMA, AIFF, AMR, CAF, WEBM."
            ),
        )

    file.file.seek(0, 2)
    size_bytes = file.file.tell()
    file.file.seek(0)

    if size_bytes == 0:
        raise HTTPException(status_code=400, detail="Uploaded audio file is empty (0 bytes).")

    max_bytes = settings.MAX_AUDIO_SIZE_MB * 1024 * 1024
    if size_bytes > max_bytes:
        raise HTTPException(
            status_code=400,
            detail=f"Audio file is too large ({size_bytes / 1024 / 1024:.1f} MB). Maximum allowed: {settings.MAX_AUDIO_SIZE_MB} MB.",
        )

    # Validate magic-byte signature
    header = file.file.read(64)
    file.file.seek(0)
    is_valid, detected_format = detect_audio_signature(header, ext)
    if not is_valid:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid or corrupted audio file: {detected_format}.",
        )

    return detected_format


def validate_session_id(session_id: str) -> None:
    """Ensure session_id is a non-empty string (UUID format expected)."""
    if not session_id or not isinstance(session_id, str):
        raise HTTPException(status_code=400, detail="Invalid session ID.")
    if len(session_id) > 100:
        raise HTTPException(status_code=400, detail="Session ID is too long.")
