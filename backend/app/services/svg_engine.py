"""
SVG Annotation Engine — converts structured annotation plans into progressive,
animated, humanized handwriting SVG graphics.
Supports progressive left-to-right pen-writing reveal, hand-drawn underlines,
equations, highlights, arrows, shapes, labels, and diagrams.
"""

import html
import logging
from typing import List, Dict, Any, Optional
from app.config.settings import settings
from app.models.schemas import (
    SVGAnimationPlan,
    SVGFrame,
    AnnotationType,
)

logger = logging.getLogger(__name__)

HANDWRITING_FONT = "Caveat, 'Patrick Hand', Kalam, 'DejaVu Sans', cursive"

_UNICODE_TO_ASCII_MATH = {
    "√": "sqrt",
    "²": "^2",
    "³": "^3",
    "¹": "^1",
    "⁰": "^0",
    "➜": "=>",
    "→": "->",
    "⇒": "=>",
    "×": "x",
    "÷": "/",
    "±": "+/-",
    "≠": "!=",
    "≤": "<=",
    "≥": ">=",
    "≈": "~",
    "∞": "inf",
    "π": "pi",
    "θ": "theta",
    "α": "alpha",
    "β": "beta",
    "Δ": "delta ",
}


def _sanitize_math_text(text: str) -> str:
    """Replace Unicode math/arrow glyphs missing in handwriting fonts with clean ASCII."""
    for sym, ascii_eq in _UNICODE_TO_ASCII_MATH.items():
        if sym in text:
            text = text.replace(sym, ascii_eq)
    return text


def escape_svg_text(text: str) -> str:
    """Escape special XML characters for safe SVG inclusion."""
    return html.escape(text)


def _estimate_text_width(text: str, font_size: float) -> float:
    """Estimate rendered width of a handwritten string in pixels."""
    return max(len(text) * font_size * 0.56 + 16.0, 40.0)


def render_annotation_element(
    ann: dict,
    is_active: bool = False,
    progress: float = 1.0,
) -> str:
    """
    Generate SVG XML markup for an individual annotation item.
    `progress` in [0.0, 1.0] controls the live-writing animation state.
    """
    progress = max(0.0, min(1.0, float(progress)))
    if progress <= 0.0:
        return ""

    ann_id = str(ann.get("annotation_id", "ann")).replace('"', "")
    ann_type = ann.get("type", "handwriting")
    content = _sanitize_math_text(str(ann.get("content", "")))
    pos = ann.get("position", {})
    style = ann.get("style", {})

    x = float(pos.get("x", 100))
    y = float(pos.get("y", 100))
    width = float(pos.get("width", 150)) if pos.get("width") is not None else 150
    height = float(pos.get("height", 40)) if pos.get("height") is not None else 40
    x2 = float(pos.get("x2", x + 100)) if pos.get("x2") is not None else x + 100
    y2 = float(pos.get("y2", y)) if pos.get("y2") is not None else y

    color = style.get("color", "#4437B8")
    stroke_width = float(style.get("stroke_width", 2.5))
    font_size = float(style.get("font_size", 24.0))
    font_family = style.get("font_family", HANDWRITING_FONT)
    if "system-ui" in font_family or "sans-serif" in font_family:
        font_family = HANDWRITING_FONT
    opacity = float(style.get("opacity", 1.0))
    fill = style.get("fill")

    escaped = escape_svg_text(content)

    if ann_type == AnnotationType.HIGHLIGHT or ann_type == "highlight":
        fill_color = fill or color
        cur_w = max(4.0, width * progress)
        return (
            f'<rect x="{x}" y="{y}" width="{cur_w:.1f}" height="{height}" '
            f'rx="8" fill="{fill_color}" fill-opacity="0.28" stroke="{color}" '
            f'stroke-width="{stroke_width}" stroke-dasharray="5 3"/>'
        )

    elif ann_type == AnnotationType.UNDERLINE or ann_type == "underline":
        dash_array = style.get("dash_array")
        cur_x2 = x + (x2 - x) * progress
        cur_y2 = y + (y2 - y) * progress
        if dash_array:
            # Straight dotted/dashed divider line
            return (
                f'<line x1="{x:.1f}" y1="{y:.1f}" x2="{cur_x2:.1f}" y2="{cur_y2:.1f}" '
                f'stroke="{color}" stroke-width="{stroke_width}" '
                f'stroke-dasharray="{dash_array}" stroke-linecap="round" opacity="{opacity}"/>'
            )
        # Hand-drawn slightly curved underline animated from x -> x2
        mid_x = (x + cur_x2) / 2.0
        mid_y = (y + cur_y2) / 2.0 + 3.2  # subtle natural hand arc
        pen_dot = (
            f'<circle cx="{cur_x2:.1f}" cy="{cur_y2:.1f}" r="3.5" fill="{color}" opacity="0.85"/>'
            if progress < 0.99 else ""
        )
        return (
            f'<g>'
            f'<path d="M {x:.1f} {y:.1f} Q {mid_x:.1f} {mid_y:.1f} {cur_x2:.1f} {cur_y2:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="{stroke_width + 1.0}" '
            f'stroke-linecap="round" opacity="{opacity}"/>'
            f'{pen_dot}'
            f'</g>'
        )

    elif ann_type == AnnotationType.ARROW or ann_type == "arrow":
        cur_x2 = x + (x2 - x) * progress
        cur_y2 = y + (y2 - y) * progress
        marker_id = f"arrow_{abs(hash(color)) % 10000}"
        marker_attr = f' marker-end="url(#{marker_id})"' if progress > 0.85 else ""
        return (
            f'<defs>'
            f'<marker id="{marker_id}" markerWidth="8" markerHeight="6" refX="7" refY="3" orient="auto">'
            f'<polygon points="0 0, 8 3, 0 6" fill="{color}"/>'
            f'</marker>'
            f'</defs>'
            f'<line x1="{x}" y1="{y}" x2="{cur_x2:.1f}" y2="{cur_y2:.1f}" '
            f'stroke="{color}" stroke-width="{stroke_width}" stroke-linecap="round"{marker_attr}/>'
        )

    elif ann_type == AnnotationType.SHAPE or ann_type == "shape":
        perim = 2.0 * (width + height)
        dash_offset = perim * (1.0 - progress)
        if width == height and width < 80:
            r = width / 2
            circ = 2.0 * 3.14159 * r
            return (
                f'<circle cx="{x + r}" cy="{y + r}" r="{r}" '
                f'fill="none" stroke="{color}" stroke-width="{stroke_width}" stroke-linecap="round" '
                f'stroke-dasharray="{circ:.1f}" stroke-dashoffset="{circ * (1.0 - progress):.1f}"/>'
            )
        return (
            f'<rect x="{x}" y="{y}" width="{width}" height="{height}" '
            f'rx="12" fill="none" stroke="{color}" stroke-width="{stroke_width}" stroke-linecap="round" '
            f'stroke-dasharray="{perim:.1f}" stroke-dashoffset="{dash_offset:.1f}"/>'
        )

    elif ann_type == AnnotationType.LABEL or ann_type == "label":
        # Human teacher handwritten heading with hand-drawn underline
        est_w = _estimate_text_width(content, font_size)
        clip_w = max(2.0, est_w * progress)
        clip_id = f"clip_{ann_id}"
        line_x2 = x + min(est_w - 8.0, 120.0) * progress
        return (
            f'<g>'
            f'<defs><clipPath id="{clip_id}">'
            f'<rect x="{x - 6}" y="{y - font_size * 1.2}" width="{clip_w:.1f}" height="{font_size * 1.8}"/>'
            f'</clipPath></defs>'
            f'<text x="{x}" y="{y}" fill="{color}" opacity="{opacity}" '
            f'font-family="{font_family}" font-size="{font_size}" font-weight="bold" '
            f'clip-path="url(#{clip_id})">{escaped}</text>'
            f'<path d="M {x:.1f} {y + 6:.1f} Q {(x + line_x2)/2:.1f} {y + 9:.1f} {line_x2:.1f} {y + 5:.1f}" '
            f'fill="none" stroke="{color}" stroke-width="2.2" stroke-linecap="round" opacity="0.85"/>'
            f'</g>'
        )

    elif ann_type == AnnotationType.DIAGRAM or ann_type == "diagram":
        return (
            f'<path d="M {x} {y} L {x} {y + height} L {x + width} {y + height}" '
            f'fill="none" stroke="{color}" stroke-width="{stroke_width}" stroke-linecap="round"/>'
        )

    else:
        # Handwriting or Equation text — progressive left-to-right pen writing reveal
        est_w = _estimate_text_width(content, font_size)
        if progress >= 0.99:
            return (
                f'<text x="{x}" y="{y}" fill="{color}" opacity="{opacity}" '
                f'font-family="{font_family}" font-size="{font_size}" font-weight="bold">'
                f'{escaped}</text>'
            )

        clip_w = max(2.0, est_w * progress)
        clip_id = f"clip_{ann_id}"
        pen_x = x + (est_w - 12.0) * progress
        pen_y = y - font_size * 0.28
        return (
            f'<g>'
            f'<defs><clipPath id="{clip_id}">'
            f'<rect x="{x - 6}" y="{y - font_size * 1.25}" width="{clip_w:.1f}" height="{font_size * 1.75}"/>'
            f'</clipPath></defs>'
            f'<text x="{x}" y="{y}" fill="{color}" opacity="{opacity}" '
            f'font-family="{font_family}" font-size="{font_size}" font-weight="bold" '
            f'clip-path="url(#{clip_id})">{escaped}</text>'
            f'<circle cx="{pen_x:.1f}" cy="{pen_y:.1f}" r="4.0" fill="{color}" opacity="0.9"/>'
            f'<circle cx="{pen_x:.1f}" cy="{pen_y:.1f}" r="8.0" fill="{color}" opacity="0.22"/>'
            f'</g>'
        )


def build_svg_document(
    annotations: List[dict],
    width: int,
    height: int,
    active_id: Optional[str] = None,
    progress_map: Optional[Dict[str, float]] = None,
) -> str:
    """Build a complete, standalone SVG document for a given set of visible annotations."""
    elements = []
    for ann in annotations:
        ann_id = ann.get("annotation_id")
        is_active = (ann_id == active_id)
        prog = progress_map.get(ann_id, 1.0) if progress_map and ann_id else 1.0
        el = render_annotation_element(ann, is_active=is_active, progress=prog)
        if el:
            elements.append(el)

    elements_xml = "\n  ".join(elements)

    svg_content = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <defs>
    <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
      <feGaussianBlur stdDeviation="2.5" result="blur" />
      <feComposite in="SourceGraphic" in2="blur" operator="over" />
    </filter>
  </defs>
  {elements_xml}
</svg>"""
    return svg_content


async def generate_svg_animations(plan_data: dict, session_id: str) -> SVGAnimationPlan:
    """
    Transforms the plan into an ordered sequence of progressive SVG keyframes.
    Each frame contains the accumulated visual state at that timestamp.
    """
    ann_plan = plan_data.get("annotation_plan", {})
    annotations = ann_plan.get("annotations", [])
    annotations = sorted(annotations, key=lambda a: float(a.get("start", 0.0)))

    canvas_width = settings.VIDEO_WIDTH
    canvas_height = settings.VIDEO_HEIGHT

    frames: List[SVGFrame] = []
    total_duration = 0.0

    for idx, ann in enumerate(annotations):
        end_time = float(ann.get("end", 0.0))
        if end_time > total_duration:
            total_duration = end_time

        visible_so_far = annotations[: idx + 1]
        active_id = ann.get("annotation_id")
        svg_xml = build_svg_document(visible_so_far, canvas_width, canvas_height, active_id=active_id)

        frames.append(
            SVGFrame(
                timestamp=float(ann.get("start", 0.0)),
                svg_content=svg_xml,
                active_annotations=[active_id] if active_id else [],
            )
        )

    svg_dir = settings.GENERATED_SVG_DIR / session_id
    svg_dir.mkdir(parents=True, exist_ok=True)
    if frames:
        (svg_dir / "final_overlay.svg").write_text(frames[-1].svg_content, encoding="utf-8")

    return SVGAnimationPlan(
        session_id=session_id,
        canvas_width=canvas_width,
        canvas_height=canvas_height,
        total_duration=total_duration,
        frames=frames,
    )
