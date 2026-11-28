"""
Annotation routes — Gemini understanding, planning, and SymPy validation.
"""

from fastapi import APIRouter, HTTPException
from app.models.schemas import APIResponse
from app.utils.file_handler import (
    find_image_file, load_transcript,
    save_annotation_plan, load_annotation_plan
)
from app.utils.validators import validate_session_id

router = APIRouter(prefix="/annotation", tags=["Annotation"])


@router.post("/understand")
async def understand_image_and_transcript(
    session_id: str,
    image_file_id: str,
):
    """
    Send the question image + timestamped transcript to Gemini.
    Returns a structured annotation plan.
    """
    from app.services.gemini_service import analyze_image_and_transcript
    from app.services.planner_service import build_step_plan
    from app.services.math_validator import validate_steps

    validate_session_id(session_id)

    image_path = find_image_file(image_file_id)
    if not image_path:
        raise HTTPException(status_code=404, detail=f"Image file not found: {image_file_id}")

    transcript = load_transcript(session_id)
    if not transcript:
        raise HTTPException(status_code=404, detail="Transcript not found. Run transcription first.")

    try:
        # Step 1: Gemini understands image + transcript
        annotation_plan = await analyze_image_and_transcript(
            image_path=image_path,
            transcript=transcript,
            session_id=session_id,
            image_file_id=image_file_id,
        )

        # Step 2: Build ordered step plan
        step_plan = await build_step_plan(annotation_plan, transcript)

        # Step 3: SymPy validation
        validation_report = await validate_steps(step_plan)

        result = {
            "annotation_plan": annotation_plan.model_dump(),
            "step_plan": step_plan.model_dump(),
            "validation_report": validation_report.model_dump(),
        }

        save_annotation_plan(session_id, result)

        return APIResponse(
            success=True,
            message="Annotation plan generated and validated.",
            data=result
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Annotation generation failed: {str(e)}")


@router.get("/plan/{session_id}")
async def get_annotation_plan(session_id: str):
    """Retrieve a saved annotation plan."""
    validate_session_id(session_id)
    plan = load_annotation_plan(session_id)
    if not plan:
        raise HTTPException(status_code=404, detail="Annotation plan not found.")
    return APIResponse(success=True, message="Annotation plan retrieved.", data=plan)


@router.post("/timeline/{session_id}")
async def generate_timeline(session_id: str, audio_file_id: str):
    """
    Generate the synchronized animation timeline from the annotation plan.
    """
    from app.services.sync_engine import build_timeline
    from app.services.svg_engine import generate_svg_animations

    validate_session_id(session_id)

    plan_data = load_annotation_plan(session_id)
    if not plan_data:
        raise HTTPException(status_code=404, detail="Annotation plan not found.")

    try:
        svg_plan = await generate_svg_animations(plan_data, session_id)
        timeline = await build_timeline(plan_data, svg_plan, audio_file_id, session_id)

        return APIResponse(
            success=True,
            message="Timeline generated.",
            data={
                "svg_plan": svg_plan.model_dump(),
                "timeline": timeline.model_dump()
            }
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Timeline generation failed: {str(e)}")
