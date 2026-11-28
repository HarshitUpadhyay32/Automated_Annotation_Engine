# 🎓 Automated Annotation System

> Convert a teacher's narration audio + question image into a professional educational MP4 video with progressive, synchronized annotations — automatically.

---

## 🏗️ Architecture

```
Teacher Audio (MP3/WAV/M4A)  +  Question Image (PNG/JPG)
                    ↓
            FastAPI Backend
                    ├── Whisper          → Timestamped transcript
                    ├── Gemini API       → Structured annotation plan
                    ├── SymPy            → Math validation
                    ├── SVG Engine       → Progressive annotations
                    ├── Sync Engine      → Audio/annotation timeline
                    └── FFmpeg           → Final MP4
                    ↓
           Next.js Frontend
                    └── Preview + Download
```

---

## 📋 Prerequisites

| Tool | Version | Install |
|---|---|---|
| Node.js | ≥ 18 | https://nodejs.org |
| Python | ≥ 3.10 | https://python.org |
| FFmpeg | Latest | See below |
| Git | Latest | https://git-scm.com |

### FFmpeg Installation

**macOS:**
```bash
brew install ffmpeg
```

**Ubuntu/Debian:**
```bash
sudo apt update && sudo apt install ffmpeg
```

**Windows:**
Download from https://ffmpeg.org/download.html and add to PATH.

Verify: `ffmpeg -version`

---

## ⚡ Quick Start

### 1. Clone and configure environment

```bash
git clone <repo-url>
cd Automated-Annotation-System

# Copy environment template
cp backend/.env.example backend/.env
```

Edit `backend/.env` and set your Gemini API key:
```env
GEMINI_API_KEY=your_gemini_api_key_here
```

Get your Gemini API key: https://aistudio.google.com/app/apikey

---

### 2. Backend setup

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# macOS/Linux:
source venv/bin/activate
# Windows:
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run the FastAPI server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at: http://localhost:8000
Interactive docs: http://localhost:8000/docs

---

### 3. Frontend setup

```bash
cd frontend

# Install dependencies
npm install

# Create local env file
echo "NEXT_PUBLIC_API_URL=http://localhost:8000" > .env.local

# Run the Next.js dev server
npm run dev
```

The app will be available at: http://localhost:3000

---

## 🌍 Environment Variables

### Backend (`backend/.env`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `GEMINI_API_KEY` | ✅ Yes | — | Google Gemini API key |
| `WHISPER_MODEL` | No | `base` | Whisper model size: `tiny/base/small/medium/large` |
| `DEBUG` | No | `false` | Enable debug mode |
| `FRONTEND_URL` | No | `http://localhost:3000` | Frontend URL for CORS |
| `MAX_IMAGE_SIZE_MB` | No | `20` | Max image upload size |
| `MAX_AUDIO_SIZE_MB` | No | `100` | Max audio upload size |
| `VIDEO_FPS` | No | `30` | Output video frame rate |

### Frontend (`frontend/.env.local`)

| Variable | Required | Default | Description |
|---|---|---|---|
| `NEXT_PUBLIC_API_URL` | No | `http://localhost:8000` | FastAPI backend URL |

---

## 🔧 Whisper Setup

Whisper downloads model weights automatically on first run.

```bash
# Install whisper
pip install openai-whisper

# Test it works
python -c "import whisper; m = whisper.load_model('base'); print('Whisper OK')"
```

Model size guide:
- `tiny` → Fastest, less accurate (~39MB)
- `base` → Good balance (~74MB) — **recommended for development**
- `small` → Better accuracy (~244MB)
- `medium` → High accuracy (~769MB)
- `large` → Best accuracy (~1.5GB)

---

## 📂 Project Structure

```
Automated-Annotation-System/
├── frontend/                     # Next.js + TypeScript
│   ├── src/
│   │   ├── app/                  # Next.js app router
│   │   ├── components/           # UI components
│   │   ├── services/api.ts       # FastAPI communication
│   │   └── types/index.ts        # TypeScript types
│   └── package.json
│
├── backend/                      # Python + FastAPI
│   ├── app/
│   │   ├── main.py               # Entry point
│   │   ├── routes/               # API endpoints
│   │   ├── services/             # Business logic
│   │   ├── models/schemas.py     # Pydantic models
│   │   ├── utils/                # File handling, validation
│   │   └── config/settings.py   # Environment configuration
│   ├── uploads/                  # Uploaded files
│   ├── generated/                # Output files
│   └── requirements.txt
│
├── sample_data/                  # Test inputs
├── docs/                         # Architecture docs
├── .gitignore
└── README.md
```

---

## 🚀 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/health` | Health check |
| POST | `/api/v1/upload/image` | Upload question image |
| POST | `/api/v1/upload/audio` | Upload teacher narration |
| POST | `/api/v1/transcription/transcribe` | Transcribe audio (Whisper) |
| PUT | `/api/v1/transcription/transcript/{id}` | Edit transcript |
| POST | `/api/v1/annotation/understand` | Analyze with Gemini |
| POST | `/api/v1/annotation/timeline/{id}` | Generate sync timeline |
| POST | `/api/v1/video/render` | Start video rendering |
| GET | `/api/v1/video/status/{id}` | Poll render progress |
| GET | `/api/v1/video/download/{id}` | Download final MP4 |

---

## 📚 Development & Implementation Status (All 10 Parts Complete)

| Part | Component & Feature | Status | Notes |
|---|---|---|---|
| **1** | Project Setup & Modular Architecture | ✅ Complete | FastAPI backend, Next.js 15 App Router, Pydantic models |
| **2** | Image & Audio Upload + Direct Voice Recording | ✅ Complete | File upload + Web Audio API in-browser recorder with live visualizer |
| **3** | Whisper Transcription & In-Place Segment Editing | ✅ Complete | OpenAI Whisper base model with math prompt + UI inline editor |
| **4** | Gemini Multimodal Image & Narration Understanding | ✅ Complete | Gemini 1.5 Flash structured output + robust pedagogical fallback |
| **5** | Step-by-Step Progressive Annotation Planning | ✅ Complete | Chronological sequencing, rule attribution, and dependencies |
| **6** | SymPy Mathematical Validation Layer | ✅ Complete | Algebraic equality check & step equivalence verification |
| **7** | SVG Progressive Annotation Engine | ✅ Complete | Dynamic SVG primitives: equations, highlights, arrows, handwriting |
| **8** | Audio & Timeline Synchronization Engine | ✅ Complete | Timestamp matching, natural writing delays, state accumulation |
| **9** | FFmpeg MP4 Video Rendering & Download Pipeline | ✅ Complete | CairoSVG rasterization, Pillow compositing, FFmpeg H.264/AAC |
| **10** | End-to-End Integration, UI Polish & Documentation | ✅ Complete | Unified dashboard, live preview, progress tracker, export |

---

## 🎙️ Direct Web Audio Recording

Teachers can record their narration directly in their browser without any external recording software:
- **One-Click Microphone Capture**: Click "Record Narration" to start recording.
- **Real-Time Audio Visualizer**: Live animated frequency bars powered by Web Audio API `AnalyserNode`.
- **Live Elapsed Timer**: Visual recording duration with pulsing recording indicator.
- **In-Browser Audio Playback**: Listen back before submitting.
- **Direct Submission**: Automatically packages audio into `.webm`/`audio/webm` and uploads directly to the backend.

---

## 🧪 Testing the Complete Pipeline

Run the end-to-end integration test with the included sample data ($2x + 5 = 15$ question image and 30-second teacher narration):

```bash
# In backend directory with venv activated:
source venv/bin/activate
python -c "
import asyncio
from app.services.whisper_service import whisper_service
from app.services.gemini_service import gemini_service
from app.services.planner_service import planner_service
from app.services.math_validator import math_validator
from app.services.sync_engine import sync_engine
from app.services.video_renderer import video_renderer
import os

print('Testing full automated annotation pipeline...')
# Step 1: Transcribe
t = whisper_service.transcribe_file('sample_data/narration.mp3')
print(f'1. Whisper transcribed: {len(t[\"segments\"])} segments')
# Step 2: Understand
u = asyncio.run(gemini_service.understand_problem('sample_data/question.png', t['text']))
print(f'2. Problem understood: {u.problem_statement}')
# Step 3: Plan
p = planner_service.create_plan(u)
print(f'3. Plan created: {len(p.steps)} progressive steps')
# Step 4: Validate
v = math_validator.validate_plan(p)
print(f'4. SymPy validation: overall_valid={v.overall_valid}')
# Step 5: Sync
tl = sync_engine.create_timeline(p, t['segments'])
print(f'5. Timeline synced: {len(tl.entries)} timed events')
# Step 6: Render
output = 'backend/generated/videos/test_output.mp4'
video_renderer.render_video(
    image_path='sample_data/question.png',
    audio_path='sample_data/narration.mp3',
    timeline=tl,
    output_path=output
)
print(f'6. Video rendered: {output} (Size: {os.path.getsize(output)} bytes)')
"
```

---

## 📄 License

MIT
