# System Architecture — Automated Annotation System

## Overview

The Automated Annotation System is a full-stack AI pipeline that converts a static educational question image and a teacher's narration audio into a professional educational MP4 video with progressive, synchronized annotations.

## Component Architecture

```
┌─────────────────────────────────────────────────────────┐
│                   FRONTEND (Next.js)                     │
│                                                          │
│  ImageUploader  AudioUploader  ProgressTracker           │
│  TranscriptViewer  AnnotationPreview  Timeline           │
│  VideoPlayer                                             │
│                                                          │
│  services/api.ts ──────────────────────────────────────┐ │
└───────────────────────────────────────────────────────┼─┘
                                                        │
                              REST API (HTTP/JSON)      │
                                                        ▼
┌─────────────────────────────────────────────────────────┐
│                   BACKEND (FastAPI)                      │
│                                                          │
│  POST /upload/image    POST /upload/audio                │
│  POST /transcription/transcribe                          │
│  POST /annotation/understand                             │
│  POST /annotation/timeline                               │
│  POST /video/render    GET /video/status                 │
│                                                          │
│  ┌────────────────────────────────────────────────────┐  │
│  │                  SERVICE LAYER                      │  │
│  │                                                     │  │
│  │  whisper_service.py   → openai-whisper              │  │
│  │  gemini_service.py    → google-generativeai         │  │
│  │  planner_service.py   → custom logic                │  │
│  │  math_validator.py    → sympy                       │  │
│  │  svg_engine.py        → custom SVG generation       │  │
│  │  sync_engine.py       → timeline builder            │  │
│  │  video_renderer.py    → ffmpeg-python               │  │
│  └────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

## Data Flow

```
Input Image + Audio
       │
       ▼
  [Upload Service]
  Validates file types, sizes
  Stores in /uploads/{images,audio}/
  Returns file_ids
       │
       ▼
  [Whisper Service]
  Transcribes audio → segments with timestamps
  { id, start, end, text } × N
       │
       ▼
  [Gemini Service]
  Receives: image (base64) + transcript segments
  Returns: structured annotation plan
  { annotation_id, type, content, position, style, timestamp, depends_on }
       │
       ▼
  [Planner Service]
  Orders annotations into step sequence
  Respects teacher's explanation order
  Marks inferred steps
       │
       ▼
  [Math Validator (SymPy)]
  Parses math expressions
  Checks algebraic equivalence
  Returns validation report per step
       │
       ▼
  [SVG Engine]
  Generates SVG elements per annotation
  Adds stroke-dashoffset animation for handwriting
  Creates frame sequence with timestamps
       │
       ▼
  [Sync Engine]
  Aligns SVG frames with Whisper timestamps
  Builds unified timeline { time, action, duration, persist }
       │
       ▼
  [Video Renderer (FFmpeg)]
  SVG frames → PNG sequence
  Composite over background image
  Mux with original audio
  Output: H.264 + AAC MP4
       │
       ▼
  Final MP4 (streamed + downloadable)
```

## Key Design Decisions

### 1. Stateless File-Based Storage
Uploaded files and generated outputs are stored on disk (not in a database) for the MVP. Each session uses a UUID-based session_id to track state across API calls.

### 2. Validation Before Trust
Gemini's output is never accepted blindly. SymPy validates all mathematical transformations. Unparseable expressions are flagged as `needs_review` rather than silently accepted.

### 3. Progressive Annotation Principle
The annotation planner enforces that steps appear one at a time in the order the teacher explains them. The `depends_on` field ensures dependent annotations wait for their prerequisites.

### 4. Source of Truth Preservation
The original question image is never modified. It is used as the video background. The original audio is preserved and muxed unchanged into the final MP4.

### 5. No Frontend API Key Exposure
The Gemini API key is loaded only from the backend `.env` file. The frontend communicates exclusively with the FastAPI backend — never directly with external AI services.
