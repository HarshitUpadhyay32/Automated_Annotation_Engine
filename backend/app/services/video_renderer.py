"""
Video Renderer Service — composites progressive SVG annotations over background image
and muxes original teacher audio using FFmpeg into a downloadable MP4 video.
"""

import os
import shutil
import asyncio
import logging
import subprocess
from pathlib import Path
from typing import Dict, Any, List
from PIL import Image
import cairosvg

from app.config.settings import settings
from app.models.schemas import ProcessingStatus
from app.services.svg_engine import build_svg_document

logger = logging.getLogger(__name__)


def get_audio_duration_seconds(audio_path: Path) -> float:
    """Extract audio duration using ffprobe."""
    try:
        cmd = [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(audio_path),
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return float(res.stdout.strip())
    except Exception as e:
        logger.warning(f"Could not get duration via ffprobe ({e}), defaulting to 30.0s")
        return 30.0


def _render_frames_and_encode(
    video_id: str,
    session_id: str,
    image_path: Path,
    audio_path: Path,
    plan_data: dict,
    render_jobs: dict,
) -> None:
    """
    Synchronous worker executed in a background thread to render frames and run FFmpeg.
    """
    tmp_dir = settings.GENERATED_DIR / "temp" / video_id
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out_video_path = settings.GENERATED_VIDEOS_DIR / f"{video_id}.mp4"

    try:
        render_jobs[video_id]["progress"] = 10.0
        render_jobs[video_id]["status"] = ProcessingStatus.PROCESSING

        # 1. Prepare base background image resized to 1280x720 canvas
        width, height = settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT
        base_canvas = Image.new("RGBA", (width, height), (15, 23, 42, 255))  # slate-900

        with Image.open(image_path) as src_img:
            src_rgba = src_img.convert("RGBA")
            # Calculate aspect-ratio preserving dimensions
            ratio = min(width / src_rgba.width, height / src_rgba.height)
            new_w = int(src_rgba.width * ratio)
            new_h = int(src_rgba.height * ratio)
            resized_src = src_rgba.resize((new_w, new_h), Image.Resampling.LANCZOS)
            # Center on canvas
            offset_x = (width - new_w) // 2
            offset_y = (height - new_h) // 2
            base_canvas.paste(resized_src, (offset_x, offset_y), resized_src)

        render_jobs[video_id]["progress"] = 25.0

        # 2. Extract annotations and build fast keyframe timeline (1 keyframe per step)
        ann_plan = plan_data.get("annotation_plan", {})
        annotations = ann_plan.get("annotations", [])
        annotations = sorted(annotations, key=lambda a: float(a.get("start", 0.0)))

        audio_duration = get_audio_duration_seconds(audio_path)
        logger.info(f"Rendering video for session {session_id}, audio duration: {audio_duration:.2f}s")

        # Collect exact timestamps when each annotation appears (instant step-by-step sync)
        boundaries = {0.0}
        for ann in annotations:
            s = max(0.0, float(ann.get("start", 0.0)))
            if s < audio_duration:
                boundaries.add(round(s, 2))
        sample_times: List[float] = sorted(boundaries) or [0.0]

        render_jobs[video_id]["progress"] = 40.0

        # 3. Render one crisp composited frame per annotation step
        concat_entries: List[str] = []
        import io
        total_samples = len(sample_times)

        for idx, t_curr in enumerate(sample_times):
            t_next = sample_times[idx + 1] if idx + 1 < total_samples else audio_duration
            seg_duration = max(t_next - t_curr, 0.05)

            visible_anns = [
                ann for ann in annotations
                if max(0.0, float(ann.get("start", 0.0))) <= t_curr + 0.01
            ]
            progress_map = {str(ann.get("annotation_id", "")): 1.0 for ann in visible_anns}
            active_id = str(visible_anns[-1].get("annotation_id", "")) if visible_anns else None

            svg_str = build_svg_document(
                visible_anns,
                width,
                height,
                active_id=active_id,
                progress_map=progress_map,
            )

            png_bytes = cairosvg.svg2png(bytestring=svg_str.encode("utf-8"), output_width=width, output_height=height)

            frame_img = base_canvas.copy()
            with Image.open(io.BytesIO(png_bytes)) as overlay_img:
                frame_img.paste(overlay_img, (0, 0), overlay_img)

            frame_filename = f"frame_{idx:04d}.bmp"
            frame_filepath = tmp_dir / frame_filename
            frame_img.convert("RGB").save(frame_filepath, format="BMP")

            concat_entries.append(f"file '{frame_filename}'\nduration {seg_duration:.3f}")
            if idx % 5 == 0:
                render_jobs[video_id]["progress"] = 40.0 + (idx / max(total_samples, 1)) * 30.0

        # Final hold frame for ffmpeg concat demuxer
        if concat_entries:
            last_frame = f"frame_{total_samples - 1:04d}.bmp"
            concat_entries.append(f"file '{last_frame}'")

        concat_txt_path = tmp_dir / "concat.txt"
        concat_txt_path.write_text("ffconcat version 1.0\n" + "\n".join(concat_entries))

        render_jobs[video_id]["progress"] = 70.0

        # 4. Run FFmpeg command to composite video + audio into MP4 (optimized for 0.1 vCPU)
        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_txt_path),
            "-i", str(audio_path),
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "stillimage",
            "-crf", "30",
            "-threads", "2",
            "-pix_fmt", "yuv420p",
            "-r", "2",
            "-c:a", "aac",
            "-b:a", "64k",
            "-movflags", "+faststart",
            "-shortest",
            str(out_video_path),
        ]

        logger.info(f"Running FFmpeg: {' '.join(ffmpeg_cmd)}")
        res = subprocess.run(ffmpeg_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if res.returncode != 0:
            raise RuntimeError(f"FFmpeg error: {res.stderr[-500:]}")

        render_jobs[video_id]["progress"] = 100.0
        render_jobs[video_id]["status"] = ProcessingStatus.COMPLETED
        render_jobs[video_id]["video_path"] = str(out_video_path)
        logger.info(f"Successfully generated video: {out_video_path}")

    except Exception as e:
        logger.error(f"Video rendering failed: {e}", exc_info=True)
        render_jobs[video_id]["status"] = ProcessingStatus.FAILED
        render_jobs[video_id]["error"] = str(e)

    finally:
        # Clean up temporary frames folder
        shutil.rmtree(tmp_dir, ignore_errors=True)


async def render_mp4(
    video_id: str,
    session_id: str,
    image_path: Path,
    audio_path: Path,
    plan_data: dict,
    render_jobs: dict,
) -> None:
    """Asynchronous entry point for video rendering background task."""
    await asyncio.to_thread(
        _render_frames_and_encode,
        video_id=video_id,
        session_id=session_id,
        image_path=image_path,
        audio_path=audio_path,
        plan_data=plan_data,
        render_jobs=render_jobs,
    )
