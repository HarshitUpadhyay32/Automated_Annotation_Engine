"""
Transcription routes — trigger Whisper transcription and manage transcript editing.
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from app.models.schemas import APIResponse, TranscriptUpdateRequest
from app.utils.file_handler import find_audio_file, find_normalized_audio_file, load_transcript, save_transcript
from app.utils.validators import validate_session_id

router = APIRouter(prefix="/transcription", tags=["Transcription"])


@router.post("/transcribe")
async def transcribe_audio(
    audio_file_id: str,
    session_id: str,
    background_tasks: BackgroundTasks
):
    """
    Trigger Whisper transcription for a given audio file.
    Returns a session-linked timestamped transcript.
    """
    from app.services.whisper_service import transcribe_audio_file

    validate_session_id(session_id)

    audio_path = find_normalized_audio_file(audio_file_id) or find_audio_file(audio_file_id)
    if not audio_path:
        raise HTTPException(status_code=404, detail=f"Audio file not found: {audio_file_id}")

    try:
        transcript = await transcribe_audio_file(audio_path, session_id, audio_file_id)
        save_transcript(session_id, transcript.model_dump())
        return APIResponse(
            success=True,
            message="Transcription completed successfully.",
            data=transcript.model_dump()
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Transcription failed: {str(e)}")


@router.get("/transcript/{session_id}")
async def get_transcript(session_id: str):
    """Retrieve a saved transcript by session ID."""
    validate_session_id(session_id)
    transcript = load_transcript(session_id)
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found.")
    return APIResponse(success=True, message="Transcript retrieved.", data=transcript)


@router.put("/transcript/{session_id}")
async def update_transcript(session_id: str, request: TranscriptUpdateRequest):
    """
    Allow the user to correct transcription errors before video generation.
    Saves the corrected transcript, overwriting the Whisper output.
    """
    validate_session_id(session_id)
    existing = load_transcript(session_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Original transcript not found. Run transcription first.")

    # Merge correction into existing transcript
    updated = {**existing, "segments": [s.model_dump() for s in request.segments]}
    save_transcript(session_id, updated)

    return APIResponse(
        success=True,
        message="Transcript updated successfully.",
        data=updated
    )
