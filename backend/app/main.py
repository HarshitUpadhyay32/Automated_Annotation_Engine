"""
FastAPI application entry point.
Configures CORS, mounts all routers, and exposes a health check.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from app.config.settings import settings
from app.routes import upload, transcription, annotation, video


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure all required directories exist on startup."""
    settings.ensure_directories()
    print(f"✅ {settings.APP_NAME} v{settings.APP_VERSION} started")
    print(f"   Upload dir  : {settings.UPLOAD_DIR}")
    print(f"   Generated   : {settings.GENERATED_DIR}")
    yield
    print("👋 Server shutting down.")


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Automated Annotation System — converts teacher narration + question image "
        "into a synchronized educational MP4 video with progressive annotations."
    ),
    lifespan=lifespan,
)

# ── CORS ──────────────────────────────────────────────────────────────────────
cors_origins = list(dict.fromkeys([
    *settings.ALLOWED_ORIGINS,
    settings.FRONTEND_URL.rstrip("/"),
]))
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"https://.*\.netlify\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(upload.router, prefix="/api/v1")
app.include_router(transcription.router, prefix="/api/v1")
app.include_router(annotation.router, prefix="/api/v1")
app.include_router(video.router, prefix="/api/v1")

# ── Static file serving for generated videos ──────────────────────────────────
app.mount(
    "/generated",
    StaticFiles(directory=str(settings.GENERATED_DIR)),
    name="generated"
)


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/", tags=["Health"])
async def root():
    return {
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/api/v1/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "gemini_configured": bool(settings.GEMINI_API_KEY),
        "whisper_model": settings.WHISPER_MODEL,
    }
