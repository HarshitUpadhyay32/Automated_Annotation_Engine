# 🎓 Automated Annotation System

### AI-Powered Educational Video Annotation Studio

Transform a teacher's narration and a question image into a synchronized educational video with progressive, step-by-step annotations.

<p align="center">
  <a href="https://pwannotationengine.netlify.app/">
    <strong>🚀 Live Demo — Try the Application</strong>
  </a>
</p>

<p align="center">
  <a href="https://github.com/HarshitUpadhyay32/Automated_Annotation_Engine">GitHub Repository</a> •
  <a href="https://pwannotationengine.netlify.app/">Live Website</a>
</p>

---

## 📌 Overview

The **Automated Annotation System** is an AI-powered educational video generation platform designed to simplify the creation of teaching videos.

Users can upload a question image and teacher narration audio. The system processes the inputs, transcribes the narration, understands the educational content, generates progressive annotations, synchronizes them with the audio, and renders an MP4 video.

The platform combines Gemini AI with a rule-based fallback engine to support annotation planning when Gemini is unavailable.

## ✨ Key Features

- **Question Image Upload:** Upload educational questions, documents, or slides.
- **Audio Upload:** Upload teacher narration in supported audio formats.
- **Direct Voice Recording:** Record narration directly through the browser.
- **Speech Recognition:** Convert narration into timestamped text using Whisper.
- **AI-Powered Understanding:** Use Google Gemini to understand images and narration.
- **Fallback Annotation Engine:** Use rule-based annotation planning if Gemini is unavailable or an API request fails.
- **Progressive Annotations:** Generate step-by-step educational explanations.
- **Mathematical Validation:** Validate mathematical expressions using SymPy.
- **Audio Synchronization:** Align annotations with narration timing.
- **Video Rendering:** Generate educational MP4 videos using FFmpeg.
- **Preview and Download:** Preview and download generated videos.

## 🖥️ Live Application

**Try the application here:**

https://pwannotationengine.netlify.app/

The application interface supports:
- Question image or document upload
- Teacher narration upload
- Browser-based audio recording
- One-click demo workflow

## 🏗️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | Next.js, TypeScript |
| Backend | Python, FastAPI |
| AI Understanding | Google Gemini API |
| AI Fallback | Rule-based annotation engine |
| Speech Recognition | OpenAI Whisper |
| Mathematical Validation | SymPy |
| Image Processing | Pillow |
| Vector Graphics | SVG, CairoSVG |
| Video Processing | FFmpeg |
| Frontend Hosting | Netlify |
| Backend Hosting | Render |

## ⚙️ System Architecture

```text
       Question Image + Teacher Audio
                    |
                    v
             Next.js Frontend
                    |
                    v
              FastAPI Backend
                    |
          +---------+---------+
          |         |         |
          v         v         v
       Whisper    Gemini    Image
      Transcribe    AI     Processing
          |         |
          |    Fallback Engine
          |         |
          +----+----+
               |
               v
       Annotation Planning
               |
               v
       Mathematical Validation
              (SymPy)
               |
               v
       Progressive SVG Annotations
               |
               v
       Audio Synchronization
               |
               v
         FFmpeg Rendering
               |
               v
         Final MP4 Video
               |
               v
        Preview and Download
```

## 📂 Project Structure

```text
Automated_Annotation_Engine/
│
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── routes/
│   │   ├── services/
│   │   ├── models/
│   │   ├── utils/
│   │   └── config/
│   │
│   ├── generated/
│   ├── uploads/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── services/
│   │   └── types/
│   └── package.json
│
├── docs/
├── sample_data/
├── netlify.toml
├── render.yaml
├── .gitignore
└── README.md
```

## 🚀 Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/HarshitUpadhyay32/Automated_Annotation_Engine.git

cd Automated_Annotation_Engine
```

### 2. Backend Setup

Navigate to the backend:

```bash
cd backend
```

Create a Python virtual environment:

```bash
python -m venv venv
```

Activate it:

**Windows:**
```bash
venv\Scripts\activate
```

**macOS / Linux:**
```bash
source venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Install FFmpeg if it is not already available.

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

Check installation:

```bash
ffmpeg -version
```

### 3. Configure Environment Variables

Create your local environment file:

```bash
cp .env.example .env
```

Configure the following values:

```env
GEMINI_API_KEY=your_gemini_api_key
DEBUG=false
APP_NAME=Automated Annotation System
APP_VERSION=1.0.0
FRONTEND_URL=http://localhost:3000
WHISPER_MODEL=base
MAX_IMAGE_SIZE_MB=20
MAX_AUDIO_SIZE_MB=100
VIDEO_FPS=30
VIDEO_WIDTH=1280
VIDEO_HEIGHT=720
```

Get a Gemini API key:

https://aistudio.google.com/app/apikey

**Security:** Never upload your actual API key to GitHub. Use environment variables for deployment secrets.

### 4. Run the Backend

From the `backend` directory:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Backend API:

```text
http://localhost:8000
```

Interactive API documentation:

```text
http://localhost:8000/docs
```

### 5. Frontend Setup

Open a new terminal and navigate to the frontend:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create `.env.local`:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Run the frontend:

```bash
npm run dev
```

Open:

```text
http://localhost:3000
```

## 🔐 Environment Variables

### Backend

| Variable | Description |
|---|---|
| `GEMINI_API_KEY` | Google Gemini API key |
| `DEBUG` | Enables or disables debug mode |
| `APP_NAME` | Application name |
| `APP_VERSION` | Application version |
| `FRONTEND_URL` | Frontend origin for CORS |
| `WHISPER_MODEL` | Whisper model size |
| `MAX_IMAGE_SIZE_MB` | Maximum image upload size |
| `MAX_AUDIO_SIZE_MB` | Maximum audio upload size |
| `VIDEO_FPS` | Output video frame rate |
| `VIDEO_WIDTH` | Output video width |
| `VIDEO_HEIGHT` | Output video height |

### Frontend

| Variable | Description |
|---|---|
| `NEXT_PUBLIC_API_URL` | URL of the deployed or local FastAPI backend |

## 🤖 Gemini AI + Fallback System

The application uses two annotation-planning paths:

**1. Gemini AI**

- Analyzes the question image and teacher narration.
- Generates a structured annotation plan.
- Helps create contextual, step-by-step educational explanations.

**2. Rule-Based Fallback**

- Activates when the Gemini API key is unavailable or an API request fails.
- Uses rule-based processing to generate an annotation plan.
- Supports transcript-based annotation and mathematical display formatting.

This fallback helps maintain a basic annotation workflow when Gemini cannot be used. It is not a replacement for Gemini's full multimodal understanding.

## 🔌 API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Backend health check |
| POST | `/api/v1/upload/image` | Upload question image |
| POST | `/api/v1/upload/audio` | Upload narration |
| POST | `/api/v1/transcription/transcribe` | Transcribe audio |
| PUT | `/api/v1/transcription/transcript/{id}` | Edit transcript |
| POST | `/api/v1/annotation/understand` | Understand educational content |
| POST | `/api/v1/annotation/timeline/{id}` | Generate synchronized timeline |
| POST | `/api/v1/video/render` | Render educational video |
| GET | `/api/v1/video/status/{id}` | Check rendering status |
| GET | `/api/v1/video/download/{id}` | Download generated video |

## 🌐 Deployment

| Service | Platform |
|---|---|
| Frontend | Netlify |
| Backend | Render |
| AI Service | Google Gemini API |

**Live Frontend:** https://pwannotationengine.netlify.app/

The frontend is deployed on Netlify. The backend deployment and API connection must be configured and verified separately for the complete generation pipeline to work in production.

For the Render backend, configure the `GEMINI_API_KEY` environment variable in the Render dashboard. Do not commit secrets to the repository.

After backend deployment, configure the frontend's `NEXT_PUBLIC_API_URL` with the actual backend URL and redeploy the frontend.

## 🔮 Future Improvements

- More advanced annotation personalization.
- Improved support for different educational subjects.
- Better handling of complex mathematical diagrams.
- Optimized video rendering and processing.
- More annotation styles and customization options.
- Improved deployment scalability.

## 👨‍💻 Author

**Harshit Upadhyay**

GitHub: https://github.com/HarshitUpadhyay32

Project: [Automated Annotation Engine](https://github.com/HarshitUpadhyay32/Automated_Annotation_Engine)

Live Demo: https://pwannotationengine.netlify.app/

## 📄 License

MIT License

---

<p align="center">
  <strong>Automated Annotation System</strong><br>
  Making educational video creation smarter with AI.
</p>
