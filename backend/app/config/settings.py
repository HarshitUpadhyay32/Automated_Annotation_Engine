"""
Application configuration — loads all settings from environment variables.
Never hardcode API keys or secrets here.
"""

from pydantic_settings import BaseSettings
from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parent.parent.parent  # backend/


class Settings(BaseSettings):
    # ── App ──────────────────────────────────────────────────────────────────
    APP_NAME: str = "Automated Annotation System"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # ── API Keys ──────────────────────────────────────────────────────────────
    GEMINI_API_KEY: str = ""

    # ── CORS ─────────────────────────────────────────────────────────────────
    FRONTEND_URL: str = "http://localhost:3000"
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # ── File Storage ──────────────────────────────────────────────────────────
    UPLOAD_DIR: Path = BASE_DIR / "uploads"
    UPLOAD_IMAGES_DIR: Path = BASE_DIR / "uploads" / "images"
    UPLOAD_AUDIO_DIR: Path = BASE_DIR / "uploads" / "audio"
    GENERATED_DIR: Path = BASE_DIR / "generated"
    GENERATED_TRANSCRIPTS_DIR: Path = BASE_DIR / "generated" / "transcripts"
    GENERATED_PLANS_DIR: Path = BASE_DIR / "generated" / "plans"
    GENERATED_SVG_DIR: Path = BASE_DIR / "generated" / "svg"
    GENERATED_VIDEOS_DIR: Path = BASE_DIR / "generated" / "videos"
    GENERATED_CONVERTED_DIR: Path = BASE_DIR / "generated" / "converted"

    # ── File Limits ───────────────────────────────────────────────────────────
    MAX_IMAGE_SIZE_MB: int = 50
    MAX_AUDIO_SIZE_MB: int = 100
    ALLOWED_IMAGE_TYPES: list[str] = [
        "image/png",
        "image/jpeg",
        "image/jpg",
        "image/webp",
        "image/gif",
        "image/bmp",
        "image/x-ms-bmp",
        "image/tiff",
        "image/svg+xml",
        "image/heic",
        "image/heif",
        "image/avif",
        "application/pdf",
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-powerpoint",
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/vnd.oasis.opendocument.presentation",
    ]
    ALLOWED_AUDIO_TYPES: list[str] = [
        "audio/mpeg",
        "audio/mp3",
        "audio/wav",
        "audio/x-wav",
        "audio/wave",
        "audio/mp4",
        "audio/m4a",
        "audio/x-m4a",
        "audio/aac",
        "audio/x-aac",
        "audio/flac",
        "audio/x-flac",
        "audio/ogg",
        "audio/opus",
        "audio/webm",
        "audio/x-ms-wma",
        "audio/aiff",
        "audio/x-aiff",
        "audio/amr",
        "audio/x-caf",
    ]

    # ── Whisper ───────────────────────────────────────────────────────────────
    WHISPER_MODEL: str = "base"  # tiny | base | small | medium | large

    # ── Video ─────────────────────────────────────────────────────────────────
    VIDEO_FPS: int = 30
    VIDEO_WIDTH: int = 1280
    VIDEO_HEIGHT: int = 720

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    def ensure_directories(self) -> None:
        """Create all required directories on startup."""
        dirs = [
            self.UPLOAD_DIR,
            self.UPLOAD_IMAGES_DIR,
            self.UPLOAD_AUDIO_DIR,
            self.GENERATED_DIR,
            self.GENERATED_TRANSCRIPTS_DIR,
            self.GENERATED_PLANS_DIR,
            self.GENERATED_SVG_DIR,
            self.GENERATED_VIDEOS_DIR,
            self.GENERATED_CONVERTED_DIR,
        ]
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
