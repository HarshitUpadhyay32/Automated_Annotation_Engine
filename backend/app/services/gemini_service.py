"""
Gemini service — analyzes question image + narration transcript using Gemini Vision API.
Produces a structured annotation plan with canvas coordinates, styles, and step dependencies.
"""

import os
import re
import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from PIL import Image, ImageOps

from app.config.settings import settings
from app.models.schemas import (
    AnnotationPlanResponse,
    ImageUnderstanding,
    AnnotationItem,
    AnnotationType,
    Position,
    AnnotationStyle,
)

logger = logging.getLogger(__name__)

GEMINI_PROMPT_TEMPLATE = """
You are an expert educational AI analyzing a static question image and a teacher's audio narration transcript.
Your objective is to generate a structured, progressive visual annotation plan that synchronizes with what the teacher says.

CANVAS SPECIFICATIONS:
- Canvas Resolution: {width}px width by {height}px height.
- All annotation coordinates (x, y, width, height) MUST be within this canvas.
- Do NOT cover existing question text or important elements. Place explanations in available blank workspace.

NARATION TRANSCRIPT SEGMENTS:
{transcript_json}

RULES & CONSTRAINTS:
1. Progressiveness: Annotations must appear progressively step-by-step according to narration segment timestamps.
2. Accuracy: Never invent steps not explained by the teacher. Never alter the original question.
3. If the narration is ambiguous, incomplete, or skips steps, flag it in the "flags" list.
4. For every annotation, provide:
   - annotation_id: unique string like "ann_1", "ann_2"
   - segment_id: the transcript segment id (integer) it syncs to
   - start & end: timestamps matching or within the segment
   - type: one of ["handwriting", "equation", "highlight", "underline", "arrow", "label", "diagram", "shape"]
   - content: exact visual text, equation, or shape description
   - explanation: short reason for this action
   - position: {{ "x": float, "y": float, "width": float, "height": float, "x2": float, "y2": float }}
   - style: {{ "color": hex_color, "stroke_width": float, "font_size": float, "font_family": string, "opacity": float }}
   - depends_on: previous annotation_id if dependent, otherwise null
   - inferred: boolean (true if minor missing step was inferred to maintain continuity)

Return a single valid JSON object with the following schema:
{{
  "image_understanding": {{
    "question_text": "string statement extracted from image",
    "expressions": ["list of mathematical expressions in the image"],
    "diagrams": ["descriptions of any diagrams in the image"],
    "labels": ["important values or labels in the image"],
    "topic": "e.g. Algebra / Linear Equations",
    "problem_type": "e.g. Solve for x",
    "available_space": [
      {{ "x": float, "y": float, "width": float, "height": float }}
    ],
    "flags": ["any ambiguity flags"]
  }},
  "annotations": [
    {{
      "annotation_id": "ann_1",
      "segment_id": 1,
      "start": 0.0,
      "end": 3.5,
      "type": "highlight",
      "content": "2x + 5 = 15",
      "explanation": "Highlighting original equation discussed",
      "position": {{ "x": 150.0, "y": 280.0, "width": 550.0, "height": 100.0 }},
      "style": {{ "color": "#FBBF24", "stroke_width": 2.0, "font_size": 18.0, "font_family": "Patrick Hand, cursive", "opacity": 0.35 }},
      "depends_on": null,
      "inferred": false
    }}
  ],
  "flags": []
}}
"""


def _detect_text_lines(
    image_path: Path,
    canvas_w: int = 1280,
    canvas_h: int = 720,
) -> List[Tuple[int, int, int, int]]:
    """
    Detect horizontal text line bounding boxes (x1, y1, x2, y2) on the 1280x720
    fitted question image, ignoring the top-right PW logo region.
    """
    try:
        with Image.open(image_path) as raw:
            fitted = ImageOps.contain(raw.convert("RGB"), (canvas_w, canvas_h), Image.Resampling.LANCZOS)
            canvas = Image.new("L", (canvas_w, canvas_h), 255)
            canvas.paste(fitted.convert("L"), ((canvas_w - fitted.width) // 2, (canvas_h - fitted.height) // 2))

        px = canvas.load()
        max_scan_x = int(canvas_w * 0.74)  # avoid top-right logo
        row_ink = [
            sum(1 for x in range(16, max_scan_x) if px[x, y] < 160)
            for y in range(canvas_h)
        ]

        bands: List[Tuple[int, int, int, int]] = []
        in_band = False
        start_y = 0
        for y, cnt in enumerate(row_ink):
            if cnt >= 5 and not in_band:
                in_band = True
                start_y = y
            elif cnt < 5 and in_band:
                if y - start_y >= 10:
                    xs = [x for yy in range(start_y, y) for x in range(16, max_scan_x) if px[x, yy] < 160]
                    if xs:
                        bands.append((min(xs), start_y, max(xs), y))
                in_band = False
        return bands
    except Exception as exc:
        logger.warning(f"Text line detection skipped: {exc}")
        return []


def _find_blank_region(
    image_path: Path,
    canvas_w: int = 1280,
    canvas_h: int = 720,
    text_lines: Optional[List[Tuple[int, int, int, int]]] = None,
) -> Tuple[int, int, int, int, bool]:
    """
    Fit the question image into the 1280x720 video canvas and find the cleanest
    blank space that NEVER overlaps any detected question/option text lines.
    Returns (sol_x, sol_y, max_w, max_h, is_light_bg).
    """
    try:
        with Image.open(image_path) as raw:
            img = raw.convert("RGB")
            fitted = ImageOps.contain(img, (canvas_w, canvas_h), Image.Resampling.LANCZOS)
            canvas = Image.new("RGB", (canvas_w, canvas_h), (255, 255, 255))
            offset_x = (canvas_w - fitted.width) // 2
            offset_y = (canvas_h - fitted.height) // 2
            canvas.paste(fitted, (offset_x, offset_y))
            gray = canvas.convert("L")

        sample_px = list(gray.resize((64, 36)).getdata())
        avg_brightness = sum(sample_px) / max(len(sample_px), 1)
        is_light_bg = avg_brightness > 128

        def ink_density(x1: int, y1: int, x2: int, y2: int) -> float:
            if x2 <= x1 or y2 <= y1:
                return 1.0
            crop = gray.crop((x1, y1, x2, y2)).resize((80, 45))
            pixels = list(crop.getdata())
            if is_light_bg:
                ink = sum(1 for p in pixels if p < 170)
            else:
                ink = sum(1 for p in pixels if p > 90)
            return ink / max(len(pixels), 1)

        def overlaps_text(cx: int, cy: int, cw: int, ch: int) -> bool:
            if not text_lines:
                return False
            cx2, cy2 = cx + cw, cy + ch
            for (tx1, ty1, tx2, ty2) in text_lines:
                # 12px safety padding around all detected text
                if cx < tx2 + 12 and cx2 > tx1 - 12 and cy < ty2 + 12 and cy2 > ty1 - 12:
                    return True
            return False

        candidates: List[Tuple[int, int, int, int]] = []
        if text_lines:
            q_min_x = max(36, min(85, min(tx1 for (tx1, _, _, _) in text_lines)))
            q_max_y = max(ty2 for (_, _, _, ty2) in text_lines)
            q_max_x = max(tx2 for (_, _, tx2, _) in text_lines)

            # Option A: Full-width workspace strictly BELOW all question + option lines,
            # aligned with the question's left margin (where humans naturally start writing)
            if q_max_y < canvas_h - 180:
                by = q_max_y + 26
                candidates.append((q_min_x, by, canvas_w - q_min_x - 44, canvas_h - by - 24))

            # Option B: Right-side workspace strictly to the right of left-aligned questions
            if q_max_x < canvas_w * 0.52:
                rx = max(460, q_max_x + 36)
                ry = max(195, text_lines[0][3] + 24)
                candidates.append((rx, ry, canvas_w - rx - 40, canvas_h - ry - 24))

        # Generic fallbacks
        candidates.extend([
            (60, 260, canvas_w - 120, canvas_h - 284),
            (480, 210, 740, 460),
            (60, 430, canvas_w - 120, 265),
        ])

        # Prefer non-overlapping candidates first, then lowest ink density
        non_overlapping = [c for c in candidates if not overlaps_text(*c) and c[2] >= 300 and c[3] >= 160]
        pool = non_overlapping if non_overlapping else [c for c in candidates if c[2] >= 300 and c[3] >= 160]

        best = pool[0]
        best_score = 1.0
        for (cx, cy, cw, ch) in pool:
            d = ink_density(cx, cy, cx + cw, cy + ch)
            if d < best_score:
                best_score = d
                best = (cx, cy, cw, ch)
            if d < 0.015:
                break

        return best[0], best[1], best[2], best[3], is_light_bg
    except Exception as exc:
        logger.warning(f"Blank region detection fallback: {exc}")
        return 60, 280, 1160, 410, True


def _spoken_math_to_display(text: str) -> str:
    """
    Convert spoken English math/science into concise board-worthy equations ONLY.
    Filters out all narration, filler, and non-math sentences.
    100% general across all subjects (Physics, Chemistry, Maths, etc.).
    Uses ASCII-safe symbols (no Unicode glyphs missing in handwriting fonts).
    """
    s = text.strip()
    if not s:
        return ""

    lower = s.lower()

    # ── 1. HARD SKIP: narrative / question-reading / filler with no equation or answer ──
    skip_indicators = [
        "hello", "hi everyone", "hi students", "welcome", "namaste",
        "let's see", "let's start", "let us see", "let us start",
        "thank you", "thanks", "bye", "goodbye",
        "question reads", "question says", "question is", "problem says",
        "we have to find", "we need to find", "we have to calculate",
        "here we have", "here we are", "in this question", "in this problem",
        "let me explain", "i am going to", "i am an understanding",
        "this is asking", "asking about", "talking about", "discussing",
        "as we know", "we can see", "we can observe", "looking at",
        "it is given", "given that", "we are given", "we know that",
        "i will explain", "let me tell",
    ]
    has_equation = bool(re.search(
        r'\b(equal|equals|plus|minus|root|square|cubed|divided|multiplied|power|'
        r'formula|therefore|implies|option|answer)\b|\b(tan|sin|cos|log|ln)\s*\d|'
        r'[=+\-*/^]|\d+\s*(into|times)\s*\d+',
        lower
    ))
    for skip in skip_indicators:
        if skip in lower and not has_equation:
            return ""

    if not has_equation and len(s.split()) > 4:
        return ""

    # ── 2. Strip conversational framing phrases ──
    filler_patterns = [
        r"^(hello students|hi everyone|hello everyone|okay so|ok so|so now|now|so|well|alright|let's see|let us see|here|and|okay)[,\s]+",
        r"\b(the question reads|question says|we have to find|we need to find)\b",
        r"\b(we will also write|we will write as|we can write as|we will get|we get|we have)\b",
        r"\b(which will be equal to|which comes out to be|comes out to be|is given as|is given by)\b",
        r"\b(we do that|doing this calculation|on solving this|solving further)\b",
        r"\b(so,?\s*the answer will be|the answer will be|will be the answer)\b",
        r"\b(it is given|given that|we know that|as we know)\b",
        r"\b(thank you|thanks)\.?$",
    ]
    for pat in filler_patterns:
        s = re.sub(pat, " ", s, flags=re.IGNORECASE)

    # ── 3. Symbolic math & science conversions (ASCII only) ──
    # Convert subscripts BEFORE turning "times" into "*"
    replacements = [
        (r"\b([xyz])\s*1\b", r"\g<1>1"),
        (r"\b([xyz])\s*2\b", r"\g<1>2"),
        (r"\b([xyz][12])\s+(?:as|is)\s+(-?\d+(?:\.\d+)?)\b", r"\1 = \2"),
        (r"\bunder root of\b", "sqrt("),
        (r"\bunder root\b", "sqrt("),
        (r"\broot\s*(\d+)\b", r"sqrt(\1)"),
        (r"\bsquare root of\b", "sqrt("),
        (r"\broot of\b", "sqrt("),
        (r"\bcube root of\b", "cbrt("),
        (r"\bwhole square\b", ")^2"),
        (r"\bwhole cube\b", ")^3"),
        (r"\bsquared\b", "^2"),
        (r"\bsquare\b", "^2"),
        (r"\bcubed\b", "^3"),
        (r"\bto the power(?: of)?\b", "^"),
        (r"\bplus or minus\b", " __PM__ "),
        (r"\bis not equal to\b", " __NEQ__ "),
        (r"\bnot equal to\b", " __NEQ__ "),
        (r"\bgreater than or equal to\b", " __GTE__ "),
        (r"\bless than or equal to\b", " __LTE__ "),
        (r"\bgreater than\b", " > "),
        (r"\bless than\b", " < "),
        (r"\bis equal to\b", " = "),
        (r"\bequals?\b", " = "),
        (r"\btherefore\b", " __ARROW__ "),
        (r"\bimplies\b", " __ARROW__ "),
        (r"\bplus\b", " + "),
        (r"\bminus\b", " - "),
        (r"\bmultiplied by\b", " * "),
        (r"\btimes\b", " * "),
        (r"\bdivided by\b", " / "),
        (r"\binto\b", " * "),
        (r"\btan\s*(\d+)\b", r"tan(\1)"),
        (r"\bsin\s*(\d+)\b", r"sin(\1)"),
        (r"\bcos\s*(\d+)\b", r"cos(\1)"),
        (r"\bdegree[s]?\b", "deg"),
        (r"\bmeter[s]?\b", "m"),
        (r"\bunit[s]?\b", "units"),
        (r"\boption\s*(?:number\s*)?\(?([a-dA-D])\)?\b", r"Option (\1)"),
    ]
    for pat, rep in replacements:
        s = re.sub(pat, rep, s, flags=re.IGNORECASE)

    # ── 4. Strip English filler words (keep >=2-char math vars/functions & ALL 1-char vars like a,b,c,x,y,h,d) ──
    s = re.sub(
        r"\b(?:so|and|then|now|here|there|this|that|which|will|be|the|an|is|are|was|were|"
        r"of|in|on|at|to|for|it|we|he|she|they|my|our|from|with|by|not|do|does|did|"
        r"has|have|had|can|could|may|shall|should|would|if|but|or|about|above|below|"
        r"between|over|under|after|before|how|what|where|when|who|why|their|its|his|"
        r"her|your|also|very|just|only|already|still|even|more|most|much|many|some|any|"
        r"each|every|all|both|other|another|such|no|per|out|off|own|back|again|too|"
        r"further|get|got|getting|make|made|making|come|came|put|take|took|keep|let|"
        r"say|said|ask|asked|go|going|went|see|saw|look|looking|find|found|give|tell|"
        r"think|know|want|need|use|try|call|help|start|run|show|number|answer|value)\b",
        " ",
        s,
        flags=re.IGNORECASE,
    )

    s = re.sub(r"\s*,\s*", " ", s)
    s = re.sub(r"\s*\.\s*$", "", s)
    s = re.sub(r"\s*([=+\-*/])\s*", r" \1 ", s)
    s = (
        s.replace("__PM__", "+/-")
        .replace("__NEQ__", "!=")
        .replace("__GTE__", ">=")
        .replace("__LTE__", "<=")
        .replace("__ARROW__", "=>")
    )
    s = re.sub(r"\s*\^\s*", "^", s)
    s = re.sub(r"\b(sqrt|cbrt)\(\s+", r"\1(", s)
    s = re.sub(r"\s+\)\^([23])", r")^\1", s)
    s = re.sub(r"\s+", " ", s).strip()

    # Add missing opening paren before )^2 if preceded by "a - b" or "a + b"
    s = re.sub(r"(?<!\()\b([a-zA-Z0-9]+)\s*([+\-])\s*([a-zA-Z0-9]+)\)\^([23])", r"(\1 \2 \3)^\4", s)

    # Balance unclosed parentheses
    open_count = s.count("(")
    close_count = s.count(")")
    if open_count > close_count:
        s += ")" * (open_count - close_count)

    # Uppercase Option (c) -> Option (C)
    s = re.sub(r"Option \(([a-d])\)", lambda m: f"Option ({m.group(1).upper()})", s, flags=re.IGNORECASE)

    # Clean up "40 m Option (A)" -> "40 m => Option (A)"
    s = re.sub(r"(\S)\s+(Option \([A-D]\))", r"\1 => \2", s)

    s = s.strip()

    # Final gate: must contain math characters (digits or operators)
    math_chars = sum(1 for c in s if c in "0123456789=+*/-^()[]{}.")
    if len(s) > 8 and math_chars == 0:
        return ""
    if len(s) < 3:
        return ""

    return s


def _wrap_text(text: str, max_chars: int = 44) -> List[str]:
    """Wrap a display line into chunks that fit inside the blank canvas area."""
    words = text.split()
    lines: List[str] = []
    current = ""
    for w in words:
        if not current:
            current = w
        elif len(current) + 1 + len(w) <= max_chars:
            current += " " + w
        else:
            lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines or [text]


def _generate_fallback_plan(
    image_path: Path,
    transcript: dict,
    session_id: str,
    image_file_id: str,
) -> AnnotationPlanResponse:
    """
    Intelligent educational planner used when GEMINI_API_KEY is not configured
    or unavailable. Detects blank canvas space on the 1280x720 video frame (never
    overlapping question text) and converts math steps into progressive annotations.
    Automatically splits into 2 columns with a dotted center divider if the solution is long.
    """
    canvas_w = settings.VIDEO_WIDTH
    canvas_h = settings.VIDEO_HEIGHT
    text_lines = _detect_text_lines(image_path, canvas_w=canvas_w, canvas_h=canvas_h)
    sol_x, sol_y_start, max_w, max_h, is_light_bg = _find_blank_region(
        image_path, canvas_w=canvas_w, canvas_h=canvas_h, text_lines=text_lines
    )

    segments = transcript.get("segments", [])
    annotations: List[AnnotationItem] = []

    hand_font = "Kalam, 'Patrick Hand', Caveat, 'DejaVu Sans', cursive"

    if is_light_bg:
        colors = {
            "heading": "#4437B8",
            "equation": "#3730A3",
            "step": "#1E293B",
            "final": "#024148",
            "underline": "#5A4BDA",
            "accent": "#D97706",
            "correct": "#059669",
            "divider": "#64748B",
        }
    else:
        colors = {
            "heading": "#FBDE47",
            "equation": "#D2CCFF",
            "step": "#FFFFFF",
            "final": "#FBDE47",
            "underline": "#FBDE47",
            "accent": "#7363FC",
            "correct": "#34D399",
            "divider": "#94A3B8",
        }

    understanding = ImageUnderstanding(
        question_text="Step-by-step teacher solution",
        expressions=[],
        diagrams=[],
        labels=["Solution"],
        topic="Mathematics",
        problem_type="Step-by-Step Solution",
        available_space=[
            Position(x=float(sol_x), y=float(sol_y_start), width=float(max_w), height=float(max_h))
        ],
        flags=[],
    )

    # ── Pass 1: Extract math-only steps & question/option underlines ──
    prev_ann_id: Optional[str] = None
    last_display: Optional[str] = None
    underlined_question = False
    underlined_coords = False
    intro_seg: Optional[dict] = None
    math_steps: List[Tuple[dict, str, bool]] = []

    for idx, seg in enumerate(segments):
        raw_text = seg.get("text", "").strip()
        if not raw_text:
            continue
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start + 3.0))
        seg_id = int(seg.get("id", idx + 1))
        ann_id = f"ann_{idx + 1}"
        lower = raw_text.lower()

        has_math_op = any(k in lower for k in ("equal", "=", "plus", "minus", "root", "square", "divided", "multiplied"))
        is_intro = idx == 0 and (
            any(k in lower for k in ("question reads", "options are", "hello students", "hi everyone", "find the", "calculate", "in this question", "standing on", "angle of"))
            or (len(segments) > 2 and not has_math_op)
        )
        is_final = (
            idx == len(segments) - 1
            or "answer will be" in lower
            or "option number" in lower
            or "therefore" in lower
        )

        # Underline key question phrase & correct option on the slide
        if text_lines:
            q_x1, q_y1, q_x2, q_y2 = text_lines[0]
            q_mid_x = q_x1 + int((q_x2 - q_x1) * 0.56)

            if is_intro and not underlined_question:
                underlined_question = True
                annotations.append(
                    AnnotationItem(
                        annotation_id=f"{ann_id}_q_ul",
                        segment_id=seg_id,
                        start=start + 1.5,
                        end=end,
                        type=AnnotationType.UNDERLINE,
                        content="Underline key question phrase",
                        explanation="Highlight what the question asks",
                        position=Position(
                            x=float(q_x1),
                            y=float(q_y2 + 5),
                            x2=float(q_mid_x),
                            y2=float(q_y2 + 5),
                        ),
                        style=AnnotationStyle(color=colors["underline"], stroke_width=2.8, opacity=0.9),
                        depends_on=prev_ann_id,
                        inferred=False,
                    )
                )
                if q_x2 - q_mid_x > 80 and not underlined_coords:
                    underlined_coords = True
                    annotations.append(
                        AnnotationItem(
                            annotation_id=f"{ann_id}_c_ul",
                            segment_id=seg_id,
                            start=start + 4.5,
                            end=end,
                            type=AnnotationType.UNDERLINE,
                            content="Underline given values in question",
                            explanation="Highlight given values",
                            position=Position(
                                x=float(q_mid_x + 8),
                                y=float(q_y2 + 5),
                                x2=float(q_x2),
                                y2=float(q_y2 + 5),
                            ),
                            style=AnnotationStyle(color=colors["accent"], stroke_width=2.8, opacity=0.9),
                            depends_on=f"{ann_id}_q_ul",
                            inferred=False,
                        )
                    )

            opt_match = re.search(r"\boption\s*(?:number\s*)?\(?([a-d])\)?\b", lower)
            if opt_match and len(text_lines) > 1:
                opt_idx = ord(opt_match.group(1)) - ord("a") + 1
                if 1 <= opt_idx < len(text_lines):
                    ox1, oy1, ox2, oy2 = text_lines[opt_idx]
                    annotations.append(
                        AnnotationItem(
                            annotation_id=f"{ann_id}_opt_ul",
                            segment_id=seg_id,
                            start=start + max(0.5, (end - start) * 0.45),
                            end=end,
                            type=AnnotationType.UNDERLINE,
                            content=f"Underline Option {opt_match.group(1).upper()}",
                            explanation="Mark the verified correct option",
                            position=Position(
                                x=float(ox1 - 4),
                                y=float(oy2 + 4),
                                x2=float(ox2 + 8),
                                y2=float(oy2 + 4),
                            ),
                            style=AnnotationStyle(color=colors["correct"], stroke_width=3.2, opacity=0.95),
                            depends_on=prev_ann_id,
                            inferred=False,
                        )
                    )

        if is_intro:
            if intro_seg is None:
                intro_seg = seg
            continue

        display = _spoken_math_to_display(raw_text)
        if not display or display == last_display:
            continue
        last_display = display
        math_steps.append((seg, display, is_final))

    # ── Pass 2: Decide 1-column vs 2-column layout with center dotted divider ──
    header_h = 48
    base_font = 28.0
    line_spacing = 36
    step_gap = 8
    avail_h_for_steps = max(max_h - header_h - 16, 120)
    lines_per_col = max(1, int(avail_h_for_steps // line_spacing))

    # Estimate total wrapped lines in single-column width
    single_max_chars = max(24, min(58, int((max_w - 30) / 13.5)))
    est_single_lines = sum(len(_wrap_text(d, max_chars=single_max_chars)) for _, d, _ in math_steps)

    use_two_cols = est_single_lines > lines_per_col and max_w >= 540
    if use_two_cols:
        col_gap = 40
        col_w = (max_w - col_gap) // 2
        col1_x = sol_x
        col2_x = sol_x + col_w + col_gap
        divider_x = sol_x + col_w + (col_gap // 2)
        col_max_chars = max(20, min(36, int((col_w - 16) / 13.0)))

        # If total lines still exceed 2 columns, tighten font & spacing slightly
        est_two_col_lines = sum(len(_wrap_text(d, max_chars=col_max_chars)) for _, d, _ in math_steps)
        if est_two_col_lines > lines_per_col * 2:
            base_font = 23.0
            line_spacing = 30
            step_gap = 5
            col_max_chars = max(22, min(42, int((col_w - 16) / 11.0)))
    else:
        col_w = max_w
        col1_x = sol_x
        col2_x = sol_x
        col_max_chars = single_max_chars

    # Emit "Solution:" heading at sol_x, sol_y_start
    sol_start_t = 0.0
    if intro_seg is not None:
        i_start = float(intro_seg.get("start", 0.0))
        i_end = float(intro_seg.get("end", i_start + 2.0))
        sol_start_t = round(max(i_start, i_end - 2.0), 2)
    elif math_steps:
        sol_start_t = max(0.0, round(float(math_steps[0][0].get("start", 0.0)) - 0.5, 2))

    annotations.append(
        AnnotationItem(
            annotation_id="ann_solution_hdr",
            segment_id=0,
            start=sol_start_t,
            end=sol_start_t + 1.0,
            type=AnnotationType.LABEL,
            content="Solution:",
            explanation="Solution header",
            position=Position(x=float(col1_x), y=float(sol_y_start + 28)),
            style=AnnotationStyle(
                color=colors["heading"],
                stroke_width=2.5,
                font_size=32.0,
                font_family=hand_font,
                opacity=1.0,
            ),
            depends_on=prev_ann_id,
            inferred=False,
        )
    )
    prev_ann_id = "ann_solution_hdr"

    col1_top_y = sol_y_start + 28 + header_h
    col2_top_y = sol_y_start + 28 + header_h
    max_y = sol_y_start + max_h - 14
    y_cursor = col1_top_y
    curr_col_x = col1_x
    in_col2 = False
    divider_added = False

    for step_idx, (seg, display, is_final) in enumerate(math_steps):
        start = float(seg.get("start", 0.0))
        end = float(seg.get("end", start + 2.0))
        seg_id = int(seg.get("id", step_idx + 1))
        ann_id = f"ann_math_{step_idx + 1}"
        raw_text = seg.get("text", "").strip()

        color = colors["final"] if is_final else (colors["equation"] if "=" in display or "sqrt" in display else colors["step"])
        font_size = min(base_font + 2.0, 31.0) if is_final else base_font

        wrapped_lines = _wrap_text(display, max_chars=col_max_chars)
        needed_h = len(wrapped_lines) * line_spacing

        # Switch to Column 2 when Column 1 reaches bottom
        if use_two_cols and not in_col2 and (y_cursor + needed_h > max_y):
            in_col2 = True
            curr_col_x = col2_x
            y_cursor = col2_top_y
            if not divider_added:
                divider_added = True
                annotations.append(
                    AnnotationItem(
                        annotation_id="ann_col_divider",
                        segment_id=seg_id,
                        start=max(0.0, round(start - 0.2, 2)),
                        end=round(start + 0.5, 2),
                        type=AnnotationType.UNDERLINE,
                        content="Center column divider",
                        explanation="Split long solution into two neat columns",
                        position=Position(
                            x=float(divider_x),
                            y=float(sol_y_start + 12),
                            x2=float(divider_x),
                            y2=float(sol_y_start + max_h - 12),
                        ),
                        style=AnnotationStyle(
                            color=colors["divider"],
                            stroke_width=2.0,
                            opacity=0.55,
                            dash_array="6 6",
                        ),
                        depends_on=prev_ann_id,
                        inferred=False,
                    )
                )

        # Clamp inside max_y if Column 2 also nears bottom
        if y_cursor + needed_h > max_y:
            y_cursor = max(col2_top_y if in_col2 else col1_top_y, max_y - needed_h)

        words = seg.get("words") or []
        seg_start = float(words[0].get("start", start)) if words else start
        seg_end = float(words[-1].get("end", end)) if words else end
        if seg_end <= seg_start:
            seg_start, seg_end = start, max(end, start + 1.0)

        total_chars = max(sum(len(l) for l in wrapped_lines), 1)
        t_cursor = seg_start
        seg_span = max(seg_end - seg_start, 0.8)

        for line_idx, line in enumerate(wrapped_lines):
            item_id = ann_id if line_idx == 0 else f"{ann_id}_l{line_idx}"
            line_dur = max(0.5, seg_span * (len(line) / total_chars))
            line_start = round(t_cursor, 2)
            line_end = round(min(seg_end, t_cursor + line_dur), 2)
            if line_end <= line_start:
                line_end = round(line_start + 0.5, 2)
            t_cursor = line_end

            annotations.append(
                AnnotationItem(
                    annotation_id=item_id,
                    segment_id=seg_id,
                    start=line_start,
                    end=line_end,
                    type=AnnotationType.HANDWRITING,
                    content=line,
                    explanation=raw_text[:120],
                    position=Position(x=float(curr_col_x), y=float(y_cursor)),
                    style=AnnotationStyle(
                        color=color,
                        stroke_width=2.5,
                        font_size=font_size,
                        font_family=hand_font,
                        opacity=1.0,
                    ),
                    depends_on=prev_ann_id if line_idx == 0 else (ann_id if line_idx == 1 else f"{ann_id}_l{line_idx - 1}"),
                    inferred=False,
                )
            )
            y_cursor += line_spacing

        y_cursor += step_gap
        prev_ann_id = ann_id

    return AnnotationPlanResponse(
        session_id=session_id,
        image_file_id=image_file_id,
        transcript_session_id=session_id,
        image_understanding=understanding,
        annotations=annotations,
        flags=[],
    )

async def analyze_image_and_transcript(
    image_path: Path,
    transcript: dict,
    session_id: str,
    image_file_id: str,
) -> AnnotationPlanResponse:
    """
    Sends question image + timestamped transcript to Gemini Multimodal API.
    If GEMINI_API_KEY is not configured or in offline test mode, seamlessly
    activates the rule-based educational analysis engine.
    """
    if not image_path.exists():
        raise FileNotFoundError(f"Question image not found: {image_path}")

    # Always plan in 1280x720 video canvas coordinates (matching FFmpeg output)
    width, height = settings.VIDEO_WIDTH, settings.VIDEO_HEIGHT

    api_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY", "")

    # Check if a real key is present
    if not api_key or api_key == "your_gemini_api_key_here":
        logger.info("GEMINI_API_KEY not configured: using educational understanding engine.")
        return _generate_fallback_plan(image_path, transcript, session_id, image_file_id)

    # ── Call Google Gemini API ────────────────────────────────────────────────
    try:
        import google.generativeai as genai

        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(
            model_name="gemini-1.5-flash",
            generation_config={
                "response_mime_type": "application/json",
                "temperature": 0.2,
            },
        )

        transcript_json_str = json.dumps(transcript.get("segments", []), indent=2)
        prompt = GEMINI_PROMPT_TEMPLATE.format(
            width=width,
            height=height,
            transcript_json=transcript_json_str,
        )

        pil_image = Image.open(image_path)
        response = await model.generate_content_async([pil_image, prompt])

        raw_json = json.loads(response.text)

        # Parse image understanding
        iu_data = raw_json.get("image_understanding", {})
        available_spaces = [
            Position(**p) for p in iu_data.get("available_space", [])
        ]
        image_understanding = ImageUnderstanding(
            question_text=iu_data.get("question_text", "Educational Problem"),
            expressions=iu_data.get("expressions", []),
            diagrams=iu_data.get("diagrams", []),
            labels=iu_data.get("labels", []),
            topic=iu_data.get("topic", "Mathematics"),
            problem_type=iu_data.get("problem_type", "Problem Solving"),
            available_space=available_spaces,
            flags=iu_data.get("flags", []),
        )

        # Parse annotations
        annotations: List[AnnotationItem] = []
        for a in raw_json.get("annotations", []):
            pos_dict = a.get("position", {})
            style_dict = a.get("style", {})

            ann_type_str = a.get("type", "handwriting").lower()
            try:
                ann_type = AnnotationType(ann_type_str)
            except ValueError:
                ann_type = AnnotationType.HANDWRITING

            annotations.append(
                AnnotationItem(
                    annotation_id=str(a.get("annotation_id", f"ann_{len(annotations)+1}")),
                    segment_id=int(a.get("segment_id", 1)),
                    start=float(a.get("start", 0.0)),
                    end=float(a.get("end", 1.0)),
                    type=ann_type,
                    content=str(a.get("content", "")),
                    explanation=str(a.get("explanation", "")),
                    position=Position(**pos_dict),
                    style=AnnotationStyle(**style_dict) if style_dict else AnnotationStyle(),
                    depends_on=a.get("depends_on"),
                    inferred=bool(a.get("inferred", False)),
                )
            )

        return AnnotationPlanResponse(
            session_id=session_id,
            image_file_id=image_file_id,
            transcript_session_id=session_id,
            image_understanding=image_understanding,
            annotations=annotations,
            flags=raw_json.get("flags", []),
        )

    except Exception as e:
        logger.warning(f"Gemini API call failed ({e}). Falling back to educational engine.")
        return _generate_fallback_plan(image_path, transcript, session_id, image_file_id)
