"""
Sync engine — synchronizes annotations, SVG animations, and audio into an aligned timeline.
Preserves original audio timing and guarantees progressive visual disclosure.
"""

import logging
from typing import List
from app.models.schemas import (
    SVGAnimationPlan,
    TimelineResponse,
    TimelineEntry,
)

logger = logging.getLogger(__name__)

# Natural hesitation delay (seconds) before drawing when teacher pauses
PAUSE_WRITING_DELAY = 0.25


async def build_timeline(
    plan_data: dict,
    svg_plan: SVGAnimationPlan,
    audio_file_id: str,
    session_id: str,
) -> TimelineResponse:
    """
    Builds the unified synchronization timeline:
    - Aligns each visual annotation with the exact teacher speech timestamps.
    - Adds natural delay after pauses so speech and writing feel organic.
    - Sets persistence so equations and notes stay visible on the blackboard.
    """
    ann_plan = plan_data.get("annotation_plan", {})
    annotations = ann_plan.get("annotations", [])
    annotations = sorted(annotations, key=lambda a: float(a.get("start", 0.0)))

    entries: List[TimelineEntry] = []
    last_end = 0.0

    for idx, ann in enumerate(annotations):
        start = float(ann.get("start", 0.0))
        end = float(ann.get("end", start + 3.0))
        duration = max(end - start, 1.0)
        ann_id = str(ann.get("annotation_id", f"ann_{idx + 1}"))

        # If there was a silence pause between steps, add a small organic delay
        scheduled_time = start
        if start > last_end + 0.5:
            scheduled_time = min(start + PAUSE_WRITING_DELAY, end - 0.5)

        action = "draw"
        if ann.get("type") == "highlight":
            action = "highlight"

        entries.append(
            TimelineEntry(
                time=round(scheduled_time, 2),
                action=action,
                annotation_id=ann_id,
                duration=round(duration, 2),
                persist=True,  # Equations stay visible once drawn
            )
        )
        last_end = end

    total_duration = max([e.time + e.duration for e in entries]) if entries else svg_plan.total_duration

    return TimelineResponse(
        session_id=session_id,
        total_duration=round(total_duration, 2),
        audio_file_id=audio_file_id,
        entries=entries,
    )
