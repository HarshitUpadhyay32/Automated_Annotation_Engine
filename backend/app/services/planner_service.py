"""
Planner service — converts Gemini annotation plan into ordered step-by-step visual actions.
Enforces progressive disclosure, mathematical rule attribution, and dependencies.
"""

import logging
from typing import List, Dict, Optional
from app.models.schemas import (
    AnnotationPlanResponse,
    StepPlanResponse,
    AnnotationStep,
    AnnotationType,
)

logger = logging.getLogger(__name__)

# Mathematical rule catalog for educational clarity
MATH_RULES: Dict[str, str] = {
    "subtract": "Subtraction Property of Equality (subtracting equal values preserves equality)",
    "minus": "Additive Inverse Property (canceling terms)",
    "add": "Addition Property of Equality (adding equal values preserves equality)",
    "divide": "Division Property of Equality (dividing both sides by a non-zero constant)",
    "multiply": "Multiplication Property of Equality",
    "simplify": "Arithmetic Simplification of Like Terms",
    "isolate": "Variable Isolation Principle",
    "substitute": "Substitution Property for Verification",
    "factor": "Factoring / Distributive Property",
    "square root": "Radical Property of Equality",
}


def _detect_math_rule(content: str, explanation: str) -> Optional[str]:
    """Detect the algebraic rule or property applied in this step."""
    combined = f"{content} {explanation}".lower()
    for keyword, rule_name in MATH_RULES.items():
        if keyword in combined:
            return rule_name
    return None


async def build_step_plan(
    annotation_plan: AnnotationPlanResponse,
    transcript: dict,
) -> StepPlanResponse:
    """
    Transforms the raw annotation plan into an ordered, progressive step plan.
    - Strictly preserves the teacher's explanation chronology.
    - One step at a time — never dumps the entire solution at once.
    - Associates mathematical rules and reasons for each step.
    - Supports step-level dependencies.
    """
    annotations = sorted(annotation_plan.annotations, key=lambda a: (a.start, a.segment_id))

    steps: List[AnnotationStep] = []
    step_num = 1
    ann_to_step_map: Dict[str, int] = {}

    # Track highlights on the question
    question_expressions = annotation_plan.image_understanding.expressions

    for ann in annotations:
        rule = _detect_math_rule(ann.content, ann.explanation)

        # Determine action keyword
        if ann.type == AnnotationType.EQUATION:
            action = "write_equation"
        elif ann.type == AnnotationType.HIGHLIGHT:
            action = "highlight"
        elif ann.type == AnnotationType.UNDERLINE:
            action = "underline"
        elif ann.type == AnnotationType.ARROW:
            action = "draw_arrow"
        elif ann.type == AnnotationType.DIAGRAM:
            action = "draw_diagram"
        elif ann.type == AnnotationType.SHAPE:
            action = "add_shape"
        elif ann.type == AnnotationType.LABEL:
            action = "add_label"
        else:
            action = "handwriting"

        # Resolve depends_on to step number if linked
        dep_step = None
        if ann.depends_on and ann.depends_on in ann_to_step_map:
            dep_step = ann_to_step_map[ann.depends_on]
        elif step_num > 1:
            dep_step = step_num - 1

        # Relevant highlights for this step
        step_highlights = []
        if ann.type == AnnotationType.HIGHLIGHT:
            step_highlights.append(ann.content)
        elif question_expressions:
            step_highlights.append(question_expressions[0])

        step_obj = AnnotationStep(
            step=step_num,
            start=round(ann.start, 2),
            end=round(ann.end, 2),
            action=action,
            content=ann.content,
            explanation=ann.explanation or f"Step {step_num}: {ann.content}",
            rule_used=rule,
            highlights=step_highlights,
            depends_on=dep_step,
            inferred=ann.inferred,
            annotation_ids=[ann.annotation_id],
        )

        steps.append(step_obj)
        ann_to_step_map[ann.annotation_id] = step_num
        step_num += 1

    total_duration = max([s.end for s in steps]) if steps else 0.0

    return StepPlanResponse(
        session_id=annotation_plan.session_id,
        total_steps=len(steps),
        total_duration=round(total_duration, 2),
        steps=steps,
    )
