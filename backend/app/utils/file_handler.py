"""
File management utilities — save, retrieve, and clean up uploaded/generated files.
"""

import uuid
import shutil
import json
from pathlib import Path
from typing import Optional
from fastapi import UploadFile

from app.config.settings import settings


def generate_file_id() -> str:
    """Generate a unique file identifier."""
    return str(uuid.uuid4())


def get_extension(filename: str) -> str:
    """Extract file extension (lowercase) from filename."""
    return Path(filename).suffix.lower()


async def save_uploaded_image(file: UploadFile, file_id: str) -> Path:
    """
    Save an uploaded visual/document/presentation file to the images upload directory.
    Returns the saved file path.
    """
    ext = get_extension(file.filename or "image.png")
    # Store raw original under uploads/images/{file_id}_orig{ext} if not already .png,
    # or directly if .png (conversion service will write active {file_id}.png).
    dest = settings.UPLOAD_IMAGES_DIR / f"{file_id}_orig{ext}"
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return dest


async def save_uploaded_audio(file: UploadFile, file_id: str) -> Path:
    """
    Save the original uploaded teacher narration audio to the audio upload directory.
    Returns the saved original file path.
    """
    ext = get_extension(file.filename or "audio.mp3")
    dest = settings.UPLOAD_AUDIO_DIR / f"{file_id}{ext}"
    with dest.open("wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return dest


def find_image_file(file_id: str) -> Optional[Path]:
    """Find the active PNG (or uploaded image) by its file_id."""
    for ext in [".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff", ".tif"]:
        path = settings.UPLOAD_IMAGES_DIR / f"{file_id}{ext}"
        if path.exists():
            return path
    return None


def find_audio_file(file_id: str) -> Optional[Path]:
    """Find the original teacher narration audio file by its file_id (preserves original quality)."""
    for ext in [
        ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus",
        ".wma", ".aiff", ".aif", ".amr", ".caf", ".webm", ".mp4",
        ".3gp", ".ac3", ".dts", ".mka", ".mpeg", ".mpg", ".mpga",
    ]:
        path = settings.UPLOAD_AUDIO_DIR / f"{file_id}{ext}"
        if path.exists():
            return path
    return None


def find_normalized_audio_file(file_id: str) -> Optional[Path]:
    """Find the FFmpeg-normalized 16kHz WAV file for Whisper transcription."""
    norm_path = settings.UPLOAD_AUDIO_DIR / f"{file_id}_whisper.wav"
    if norm_path.exists():
        return norm_path
    return find_audio_file(file_id)


def load_conversion_metadata(file_id: str) -> Optional[dict]:
    """Load conversion page/slide metadata for a visual/document/presentation file."""
    meta_path = settings.GENERATED_CONVERTED_DIR / f"{file_id}.json"
    if not meta_path.exists():
        return None
    return json.loads(meta_path.read_text())


def get_converted_page_path(file_id: str, page_number: int) -> Optional[Path]:
    """Return path to a specific converted page/slide PNG."""
    page_path = settings.GENERATED_CONVERTED_DIR / file_id / f"page_{page_number}.png"
    if page_path.exists():
        return page_path
    return None


def save_json(data: dict, directory: Path, name: str) -> Path:
    """Save a dict as JSON to the specified directory."""
    path = directory / f"{name}.json"
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return path


def load_json(directory: Path, name: str) -> Optional[dict]:
    """Load a JSON file from the specified directory."""
    path = directory / f"{name}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text())


def save_transcript(session_id: str, transcript: dict) -> Path:
    return save_json(transcript, settings.GENERATED_TRANSCRIPTS_DIR, session_id)


def load_transcript(session_id: str) -> Optional[dict]:
    return load_json(settings.GENERATED_TRANSCRIPTS_DIR, session_id)


def save_annotation_plan(session_id: str, plan: dict) -> Path:
    return save_json(plan, settings.GENERATED_PLANS_DIR, session_id)


def load_annotation_plan(session_id: str) -> Optional[dict]:
    return load_json(settings.GENERATED_PLANS_DIR, session_id)


def get_video_path(video_id: str) -> Path:
    return settings.GENERATED_VIDEOS_DIR / f"{video_id}.mp4"


def get_file_size_mb(path: Path) -> float:
    return path.stat().st_size / (1024 * 1024)


def delete_file(path: Path) -> bool:
    """Safely delete a file. Returns True if deleted."""
    try:
        if path.exists():
            path.unlink()
            return True
        return False
    except Exception:
        return False
