"""
Whisper service — transcribes teacher narration audio to timestamped text segments.
Supports mathematical terminology, pause handling, and phrase-level timestamping.
"""

import asyncio
import logging
from pathlib import Path
from typing import Optional, List
import whisper

from app.config.settings import settings
from app.models.schemas import TranscriptResponse, TranscriptSegment

logger = logging.getLogger(__name__)

# Cached model instance in memory
_whisper_model: Optional[whisper.Whisper] = None

# Math domain prompt to guide Whisper towards correct educational & algebraic terminology
MATH_INITIAL_PROMPT = (
    "Educational lecture, teacher explaining math and science problems step by step. "
    "Equations, algebraic expressions: 2x + 5 = 15, x = 5, plus, minus, times, "
    "divided by, equals, squared, subtract from both sides, divide both sides, "
    "simplify both sides, step one, step two, final answer."
)


def get_whisper_model() -> whisper.Whisper:
    """Load and cache the Whisper model."""
    global _whisper_model
    if _whisper_model is None:
        model_name = settings.WHISPER_MODEL or "base"
        logger.info(f"Loading Whisper model '{model_name}'...")
        _whisper_model = whisper.load_model(model_name)
        logger.info(f"Whisper model '{model_name}' loaded successfully.")
    return _whisper_model


def _run_transcription_sync(audio_path: str) -> dict:
    """Synchronous Whisper transcription run in a background thread."""
    model = get_whisper_model()
    # Transcribe with language detection and math prompt (fp16=False for CPU safety)
    result = model.transcribe(
        audio_path,
        initial_prompt=MATH_INITIAL_PROMPT,
        verbose=False,
        word_timestamps=True,
        fp16=False,
    )
    return result


async def transcribe_audio_file(
    audio_path: Path,
    session_id: str,
    audio_file_id: str,
) -> TranscriptResponse:
    """
    Transcribe audio file into structured timestamped segments.
    Runs non-blocking in a thread pool.
    """
    if not audio_path.exists():
        raise FileNotFoundError(f"Audio file does not exist: {audio_path}")

    # Run CPU/GPU bound Whisper in worker thread
    result = await asyncio.to_thread(_run_transcription_sync, str(audio_path))

    raw_segments = result.get("segments", [])
    language = result.get("language", "en")
    full_text = result.get("text", "").strip()

    parsed_segments: List[TranscriptSegment] = []
    seg_id = 1

    for seg in raw_segments:
        text = seg.get("text", "").strip()
        # Filter out empty or whitespace-only artifacts
        if not text:
            continue

        start_time = round(float(seg.get("start", 0.0)), 2)
        end_time = round(float(seg.get("end", 0.0)), 2)

        # Ignore zero-duration glitches
        if end_time <= start_time:
            continue

        # Extract word timestamps if present
        words_list = []
        for w in seg.get("words", []):
            word_str = w.get("word", "").strip()
            if word_str:
                words_list.append({
                    "word": word_str,
                    "start": round(float(w.get("start", start_time)), 2),
                    "end": round(float(w.get("end", end_time)), 2),
                })

        parsed_segments.append(
            TranscriptSegment(
                id=seg_id,
                start=start_time,
                end=end_time,
                text=text,
                words=words_list if words_list else None,
            )
        )
        seg_id += 1

    # If no segments detected (e.g. pure silence)
    if not parsed_segments:
        parsed_segments.append(
            TranscriptSegment(
                id=1,
                start=0.0,
                end=1.0,
                text="(No speech detected in audio)",
                words=None,
            )
        )

    # Determine total duration from last segment or file
    duration = parsed_segments[-1].end if parsed_segments else 0.0

    return TranscriptResponse(
        session_id=session_id,
        audio_file_id=audio_file_id,
        duration=duration,
        language=language,
        segments=parsed_segments,
        full_text=full_text,
    )
