"""
Video routes — render, preview, and download the final MP4.
"""

import uuid
from fastapi import APIRouter, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from app.models.schemas import APIResponse, VideoRenderRequest, ProcessingStatus
from app.utils.file_handler import find_image_file, find_audio_file, load_annotation_plan, get_video_path
from app.utils.validators import validate_session_id

router = APIRouter(prefix="/video", tags=["Video"])

# In-memory render job tracker (replace with Redis/DB for production)
render_jobs: dict = {}


@router.post("/render")
async def render_video(request: VideoRenderRequest, background_tasks: BackgroundTasks):
    """
    Start MP4 video rendering using FFmpeg.
    Returns a video_id to poll for progress.
    """
    from app.services.video_renderer import render_mp4

    validate_session_id(request.session_id)

    image_path = find_image_file(request.image_file_id)
    if not image_path:
        raise HTTPException(status_code=404, detail="Image file not found.")

    audio_path = find_audio_file(request.audio_file_id)
    if not audio_path:
        raise HTTPException(status_code=404, detail="Audio file not found.")

    plan_data = load_annotation_plan(request.session_id)
    if not plan_data:
        raise HTTPException(status_code=404, detail="Annotation plan not found.")

    video_id = str(uuid.uuid4())
    render_jobs[video_id] = {"status": ProcessingStatus.PENDING, "progress": 0.0}

    # Run FFmpeg rendering in the background
    background_tasks.add_task(
        render_mp4,
        video_id=video_id,
        session_id=request.session_id,
        image_path=image_path,
        audio_path=audio_path,
        plan_data=plan_data,
        render_jobs=render_jobs,
    )

    return APIResponse(
        success=True,
        message="Video rendering started.",
        data={"video_id": video_id, "status": ProcessingStatus.PROCESSING}
    )


@router.get("/status/{video_id}")
async def get_render_status(video_id: str):
    """Poll render progress for a given video_id."""
    if video_id not in render_jobs:
        raise HTTPException(status_code=404, detail="Render job not found.")

    job = render_jobs[video_id]
    video_url = None
    download_url = None

    if job["status"] == ProcessingStatus.COMPLETED:
        video_url = f"/api/v1/video/stream/{video_id}"
        download_url = f"/api/v1/video/download/{video_id}"

    return APIResponse(
        success=True,
        message="Render status retrieved.",
        data={
            "video_id": video_id,
            "status": job["status"],
            "progress": job.get("progress", 0.0),
            "video_url": video_url,
            "download_url": download_url,
            "error": job.get("error"),
        }
    )


@router.get("/stream/{video_id}")
async def stream_video(video_id: str):
    """Stream the generated video for in-browser preview."""
    video_path = get_video_path(video_id)
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video not found.")
    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename=f"annotation_{video_id}.mp4"
    )


@router.get("/download/{video_id}")
async def download_video(video_id: str):
    """Download the final MP4 video."""
    video_path = get_video_path(video_id)
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Video not found.")
    return FileResponse(
        path=str(video_path),
        media_type="video/mp4",
        filename="educational_annotation.mp4",
        headers={"Content-Disposition": "attachment; filename=educational_annotation.mp4"}
    )
