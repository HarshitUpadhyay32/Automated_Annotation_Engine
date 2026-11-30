"""
Pydantic data models — shared across routes and services.
All data passed between layers is typed and validated here.
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Any
from enum import Enum


# ── Enums ─────────────────────────────────────────────────────────────────────

class AnnotationType(str, Enum):
    HANDWRITING = "handwriting"
    EQUATION = "equation"
    HIGHLIGHT = "highlight"
    UNDERLINE = "underline"
    ARROW = "arrow"
    LABEL = "label"
    DIAGRAM = "diagram"
    SHAPE = "shape"


class ValidationStatus(str, Enum):
    VALID = "valid"
    INVALID = "invalid"
    NEEDS_REVIEW = "needs_review"
    NOT_APPLICABLE = "not_applicable"


class ProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


# ── Upload ────────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    file_id: str
    filename: str
    file_type: str
    size_bytes: int
    message: str


# ── Transcription ─────────────────────────────────────────────────────────────

class TranscriptSegment(BaseModel):
    id: int
    start: float = Field(..., description="Start timestamp in seconds")
    end: float = Field(..., description="End timestamp in seconds")
    text: str
    words: Optional[List[dict]] = None  # word-level timestamps if available


class TranscriptResponse(BaseModel):
    session_id: str
    audio_file_id: str
    duration: float
    language: str
    segments: List[TranscriptSegment]
    full_text: str


class TranscriptUpdateRequest(BaseModel):
    session_id: str
    segments: List[TranscriptSegment]


# ── Annotation Position & Style ───────────────────────────────────────────────

class Position(BaseModel):
    x: float
    y: float
    width: Optional[float] = None
    height: Optional[float] = None
    x2: Optional[float] = None  # for arrows and lines
    y2: Optional[float] = None


class AnnotationStyle(BaseModel):
    color: str = "#FF0000"
    stroke_width: float = 2.0
    font_size: float = 18.0
    font_family: str = "Kalam, 'Patrick Hand', Caveat, 'DejaVu Sans', cursive"
    opacity: float = 1.0
    fill: Optional[str] = None
    dash_array: Optional[str] = None


# ── Annotation Plan ───────────────────────────────────────────────────────────

class AnnotationItem(BaseModel):
    annotation_id: str
    segment_id: int
    start: float
    end: float
    type: AnnotationType
    content: str
    explanation: str
    position: Position
    style: AnnotationStyle
    depends_on: Optional[str] = None
    inferred: bool = False


class ImageUnderstanding(BaseModel):
    question_text: str
    expressions: List[str]
    diagrams: List[str]
    labels: List[str]
    topic: str
    problem_type: str
    available_space: List[Position]
    flags: List[str] = []  # ambiguity flags


class AnnotationPlanResponse(BaseModel):
    session_id: str
    image_file_id: str
    transcript_session_id: str
    image_understanding: ImageUnderstanding
    annotations: List[AnnotationItem]
    flags: List[str] = []


# ── Step Plan ─────────────────────────────────────────────────────────────────

class AnnotationStep(BaseModel):
    step: int
    start: float
    end: float
    action: str
    content: str
    explanation: str
    rule_used: Optional[str] = None
    highlights: List[str] = []
    depends_on: Optional[int] = None
    inferred: bool = False
    annotation_ids: List[str] = []


class StepPlanResponse(BaseModel):
    session_id: str
    total_steps: int
    total_duration: float
    steps: List[AnnotationStep]


# ── Validation ────────────────────────────────────────────────────────────────

class StepValidation(BaseModel):
    step: int
    expression: str
    status: ValidationStatus
    equivalent_to_previous: Optional[bool] = None
    error: Optional[str] = None
    manual_review_required: bool = False


class ValidationReport(BaseModel):
    session_id: str
    is_math_subject: bool
    overall_valid: bool
    validations: List[StepValidation]
    warnings: List[str] = []


# ── SVG ───────────────────────────────────────────────────────────────────────

class SVGFrame(BaseModel):
    timestamp: float
    svg_content: str
    active_annotations: List[str]


class SVGAnimationPlan(BaseModel):
    session_id: str
    canvas_width: int
    canvas_height: int
    frames: List[SVGFrame]
    total_duration: float


# ── Timeline ──────────────────────────────────────────────────────────────────

class TimelineEntry(BaseModel):
    time: float
    action: str  # "draw" | "remove" | "highlight"
    annotation_id: str
    duration: float
    persist: bool = True


class TimelineResponse(BaseModel):
    session_id: str
    total_duration: float
    audio_file_id: str
    entries: List[TimelineEntry]


# ── Video ─────────────────────────────────────────────────────────────────────

class VideoRenderRequest(BaseModel):
    session_id: str
    image_file_id: str
    audio_file_id: str


class VideoRenderResponse(BaseModel):
    session_id: str
    video_id: str
    status: ProcessingStatus
    progress: float = 0.0
    video_url: Optional[str] = None
    download_url: Optional[str] = None
    duration: Optional[float] = None
    error: Optional[str] = None


# ── Session ───────────────────────────────────────────────────────────────────

class SessionStatus(BaseModel):
    session_id: str
    image_file_id: Optional[str] = None
    audio_file_id: Optional[str] = None
    transcript_ready: bool = False
    annotation_plan_ready: bool = False
    validation_ready: bool = False
    video_ready: bool = False
    current_stage: str = "upload"
    error: Optional[str] = None


# ── API Response Wrapper ──────────────────────────────────────────────────────

class APIResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Any] = None
    error: Optional[str] = None
