"""
Upload routes — universal visual/document/presentation & audio upload endpoints.
"""

import asyncio
import json
import shutil
import uuid
from typing import Optional
from fastapi import APIRouter, UploadFile, File, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.config.settings import settings
from app.models.schemas import APIResponse
from app.utils.file_handler import (
    save_uploaded_image,
    save_uploaded_audio,
    find_image_file,
    find_audio_file,
    load_conversion_metadata,
    get_converted_page_path,
)
from app.utils.validators import validate_image_file, validate_audio_file
from app.services.file_converter import (
    process_uploaded_visual_or_doc,
    probe_and_normalize_audio,
)

router = APIRouter(prefix="/upload", tags=["Upload"])


class SelectPageRequest(BaseModel):
    file_id: str
    page_number: int


@router.post("/image", response_model=APIResponse)
async def upload_image(file: UploadFile = File(...)):
    """
    Upload any visual content, document, or presentation:
    - Visual: PNG, JPG, JPEG, WEBP, GIF, BMP, TIFF, SVG, HEIC, HEIF, AVIF
    - Documents: PDF, DOC, DOCX
    - Presentations: PPT, PPTX, ODP
    Validates file signature, converts to previewable PNG pages/slides, and sets page 1 active.
    """
    detected_format = await validate_image_file(file)

    file_id = str(uuid.uuid4())
    saved_path = await save_uploaded_image(file, file_id)
    size_bytes = saved_path.stat().st_size

    try:
        meta = process_uploaded_visual_or_doc(
            saved_path=saved_path,
            file_id=file_id,
            converted_base_dir=settings.GENERATED_CONVERTED_DIR,
            active_images_dir=settings.UPLOAD_IMAGES_DIR,
        )
    except Exception as e:
        # Clean up failed file
        saved_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"Failed to process {detected_format} file: {str(e)}",
        )

    return APIResponse(
        success=True,
        message=f"{detected_format} processed successfully ({meta['total_pages']} page(s)).",
        data={
            "file_id": file_id,
            "filename": file.filename or "document",
            "file_type": file.content_type or "application/octet-stream",
            "detected_format": detected_format,
            "size_bytes": size_bytes,
            "total_pages": meta["total_pages"],
            "selected_page": meta["selected_page"],
            "pages": meta["pages"],
            "preview_url": f"/api/v1/upload/preview/{file_id}?page=1",
            "processing_status": "converted",
            "message": "Ready for annotation and video rendering.",
        },
    )


@router.get("/pages/{file_id}", response_model=APIResponse)
async def get_file_pages(file_id: str):
    """List extracted pages/slides for an uploaded document or presentation."""
    meta = load_conversion_metadata(file_id)
    if not meta:
        img = find_image_file(file_id)
        if not img:
            raise HTTPException(status_code=404, detail=f"File not found: {file_id}")
        return APIResponse(
            success=True,
            message="Single-page image.",
            data={
                "file_id": file_id,
                "total_pages": 1,
                "selected_page": 1,
                "pages": [{"page_number": 1, "filename": img.name, "preview_url": f"/api/v1/upload/preview/{file_id}"}],
            },
        )
    return APIResponse(success=True, message="Pages retrieved.", data=meta)


@router.post("/select-page", response_model=APIResponse)
async def select_page(req: SelectPageRequest):
    """Select a specific page or slide from a multi-page PDF/DOCX/PPTX/ODP as the active canvas."""
    page_path = get_converted_page_path(req.file_id, req.page_number)
    if not page_path or not page_path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Page {req.page_number} not found for file {req.file_id}.",
        )

    active_png = settings.UPLOAD_IMAGES_DIR / f"{req.file_id}.png"
    shutil.copyfile(page_path, active_png)

    meta = load_conversion_metadata(req.file_id) or {}
    meta["selected_page"] = req.page_number
    (settings.GENERATED_CONVERTED_DIR / f"{req.file_id}.json").write_text(json.dumps(meta, indent=2))

    return APIResponse(
        success=True,
        message=f"Selected page {req.page_number} as active canvas.",
        data={
            "file_id": req.file_id,
            "selected_page": req.page_number,
            "preview_url": f"/api/v1/upload/preview/{req.file_id}?page={req.page_number}",
        },
    )


@router.post("/audio", response_model=APIResponse)
async def upload_audio(file: UploadFile = File(...)):
    """
    Upload teacher narration audio in any FFmpeg-supported format:
    MP3, WAV, M4A, AAC, FLAC, OGG, OPUS, WMA, AIFF, AMR, CAF, WEBM, etc.
    - Preserves original audio for final MP4 video rendering.
    - Normalizes audio via FFmpeg (16kHz mono WAV + loudnorm) for Whisper transcription.
    """
    detected_format = await validate_audio_file(file)

    file_id = str(uuid.uuid4())
    saved_path = await save_uploaded_audio(file, file_id)
    size_bytes = saved_path.stat().st_size
    normalized_wav = settings.UPLOAD_AUDIO_DIR / f"{file_id}_whisper.wav"

    try:
        audio_info = await asyncio.to_thread(probe_and_normalize_audio, saved_path, normalized_wav)
    except Exception as e:
        saved_path.unlink(missing_ok=True)
        normalized_wav.unlink(missing_ok=True)
        raise HTTPException(
            status_code=400,
            detail=f"Audio validation/normalization failed: {str(e)}",
        )

    return APIResponse(
        success=True,
        message=f"{detected_format} uploaded & normalized via FFmpeg.",
        data={
            "file_id": file_id,
            "filename": file.filename or "audio",
            "file_type": file.content_type or "audio/mpeg",
            "detected_format": detected_format,
            "codec": audio_info["codec"],
            "duration": audio_info["duration"],
            "normalized": True,
            "size_bytes": size_bytes,
            "processing_status": "normalized",
            "message": "Original narration preserved; FFmpeg-normalized audio ready for Whisper.",
        },
    )


@router.post("/sample", response_model=APIResponse)
async def load_sample_data():
    """
    Load pre-packaged Physics Wallah sample question image and narration audio.
    Enables instant one-click pipeline testing.
    """
    from pathlib import Path

    root_dir = Path(__file__).resolve().parent.parent.parent.parent
    sample_img = root_dir / "sample_data" / "question.png"
    sample_aud = root_dir / "sample_data" / "narration.mp3"

    if not sample_img.exists() or not sample_aud.exists():
        raise HTTPException(status_code=404, detail="Sample data files not found on server.")

    img_id = str(uuid.uuid4())
    aud_id = str(uuid.uuid4())

    dest_img = settings.UPLOAD_IMAGES_DIR / f"{img_id}.png"
    dest_aud = settings.UPLOAD_AUDIO_DIR / f"{aud_id}.mp3"

    shutil.copy(sample_img, dest_img)
    shutil.copy(sample_aud, dest_aud)

    return APIResponse(
        success=True,
        message="Physics Wallah sample question and narration loaded successfully.",
        data={
            "image": {
                "file_id": img_id,
                "filename": "question.png",
                "file_type": "image/png",
                "detected_format": "PNG Image",
                "size_bytes": dest_img.stat().st_size,
                "total_pages": 1,
                "selected_page": 1,
                "preview_url": f"/api/v1/upload/preview/{img_id}",
            },
            "audio": {
                "file_id": aud_id,
                "filename": "narration.mp3",
                "file_type": "audio/mpeg",
                "detected_format": "MP3 Audio",
                "size_bytes": dest_aud.stat().st_size,
            },
        },
    )


@router.get("/preview/{file_id}")
async def get_image_preview(file_id: str, page: Optional[int] = Query(default=None, ge=1)):
    """Serve an uploaded image or specific converted page/slide for UI preview."""
    if page is not None:
        page_path = get_converted_page_path(file_id, page)
        if page_path and page_path.exists():
            return FileResponse(str(page_path), media_type="image/png")

    path = find_image_file(file_id)
    if not path or not path.exists():
        raise HTTPException(status_code=404, detail="Image not found.")
    return FileResponse(str(path))


@router.get("/status/{file_id}")
async def check_upload_status(file_id: str):
    """Check whether an uploaded file exists."""
    image_path = find_image_file(file_id)
    audio_path = find_audio_file(file_id)

    if image_path:
        return APIResponse(success=True, message="Image file found.", data={"type": "image", "file_id": file_id})
    if audio_path:
        return APIResponse(success=True, message="Audio file found.", data={"type": "audio", "file_id": file_id})

    raise HTTPException(status_code=404, detail=f"No file found with ID: {file_id}")
