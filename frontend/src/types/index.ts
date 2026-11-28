// ── Shared TypeScript interfaces for the Automated Annotation System ──────────

// ── Upload ────────────────────────────────────────────────────────────────────

export interface FilePageInfo {
  page_number: number;
  filename: string;
  preview_url: string;
}

export interface UploadedFile {
  fileId: string;
  filename: string;
  fileType: string;
  sizeBytes: number;
  previewUrl?: string; // object URL for image preview / audio src
  detectedFormat?: string;
  totalPages?: number;
  selectedPage?: number;
  pages?: FilePageInfo[];
  processingStatus?: string;
  duration?: number;
  normalized?: boolean;
}

export interface UploadState {
  image: UploadedFile | null;
  audio: UploadedFile | null;
  imageUploading: boolean;
  audioUploading: boolean;
  imageError: string | null;
  audioError: string | null;
}

// ── Transcript ────────────────────────────────────────────────────────────────

export interface TranscriptSegment {
  id: number;
  start: number;
  end: number;
  text: string;
  words?: WordTimestamp[];
}

export interface WordTimestamp {
  word: string;
  start: number;
  end: number;
}

export interface Transcript {
  sessionId: string;
  audioFileId: string;
  duration: number;
  language: string;
  segments: TranscriptSegment[];
  fullText: string;
}

// ── Annotation ────────────────────────────────────────────────────────────────

export type AnnotationType =
  | 'handwriting'
  | 'equation'
  | 'highlight'
  | 'underline'
  | 'arrow'
  | 'label'
  | 'diagram'
  | 'shape';

export interface Position {
  x: number;
  y: number;
  width?: number;
  height?: number;
  x2?: number;
  y2?: number;
}

export interface AnnotationStyle {
  color: string;
  strokeWidth: number;
  fontSize: number;
  fontFamily: string;
  opacity: number;
  fill?: string;
  dashArray?: string;
}

export interface AnnotationItem {
  annotationId: string;
  segmentId: number;
  start: number;
  end: number;
  type: AnnotationType;
  content: string;
  explanation: string;
  position: Position;
  style: AnnotationStyle;
  dependsOn: string | null;
  inferred: boolean;
}

export interface ImageUnderstanding {
  questionText: string;
  expressions: string[];
  diagrams: string[];
  labels: string[];
  topic: string;
  problemType: string;
  availableSpace: Position[];
  flags: string[];
}

export interface AnnotationPlan {
  sessionId: string;
  imageFileId: string;
  transcriptSessionId: string;
  imageUnderstanding: ImageUnderstanding;
  annotations: AnnotationItem[];
  flags: string[];
}

// ── Step Plan ─────────────────────────────────────────────────────────────────

export interface AnnotationStep {
  step: number;
  start: number;
  end: number;
  action: string;
  content: string;
  explanation: string;
  ruleUsed?: string;
  highlights: string[];
  dependsOn?: number;
  inferred: boolean;
  annotationIds: string[];
}

export interface StepPlan {
  sessionId: string;
  totalSteps: number;
  totalDuration: number;
  steps: AnnotationStep[];
}

// ── Validation ────────────────────────────────────────────────────────────────

export type ValidationStatus = 'valid' | 'invalid' | 'needs_review' | 'not_applicable';

export interface StepValidation {
  step: number;
  expression: string;
  status: ValidationStatus;
  equivalentToPrevious: boolean | null;
  error: string | null;
  manualReviewRequired: boolean;
}

export interface ValidationReport {
  sessionId: string;
  isMathSubject: boolean;
  overallValid: boolean;
  validations: StepValidation[];
  warnings: string[];
}

// ── Timeline ──────────────────────────────────────────────────────────────────

export interface TimelineEntry {
  time: number;
  action: 'draw' | 'remove' | 'highlight';
  annotationId: string;
  duration: number;
  persist: boolean;
}

export interface Timeline {
  sessionId: string;
  totalDuration: number;
  audioFileId: string;
  entries: TimelineEntry[];
}

// ── Video ─────────────────────────────────────────────────────────────────────

export type ProcessingStatus =
  | 'idle'
  | 'uploading'
  | 'transcribing'
  | 'understanding'
  | 'planning'
  | 'validating'
  | 'rendering'
  | 'completed'
  | 'failed';

export interface VideoRenderStatus {
  videoId: string;
  status: ProcessingStatus;
  progress: number;
  videoUrl: string | null;
  downloadUrl: string | null;
  error: string | null;
}

// ── API Response wrapper ──────────────────────────────────────────────────────

export interface APIResponse<T = unknown> {
  success: boolean;
  message: string;
  data?: T;
  error?: string;
}

// ── App-level session state ───────────────────────────────────────────────────

export interface AppSession {
  sessionId: string;
  imageFileId: string | null;
  audioFileId: string | null;
  transcript: Transcript | null;
  annotationPlan: AnnotationPlan | null;
  stepPlan: StepPlan | null;
  validationReport: ValidationReport | null;
  timeline: Timeline | null;
  videoStatus: VideoRenderStatus | null;
  currentStage: ProcessingStatus;
  error: string | null;
}

// ── Processing stage labels ───────────────────────────────────────────────────

export const STAGE_LABELS: Record<ProcessingStatus, string> = {
  idle: 'Ready',
  uploading: 'Uploading files...',
  transcribing: 'Transcribing audio with Whisper...',
  understanding: 'Analyzing image with Gemini...',
  planning: 'Building annotation plan...',
  validating: 'Validating math with SymPy...',
  rendering: 'Rendering video with FFmpeg...',
  completed: 'Video ready!',
  failed: 'Something went wrong',
};
