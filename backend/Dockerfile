FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    WHISPER_MODEL=tiny

# Install FFmpeg, Cairo (for CairoSVG), and fontconfig for custom fonts
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    shared-mime-info \
    fontconfig \
    fonts-dejavu-core \
    fonts-comic-neue \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN pip install --no-cache-dir --upgrade pip

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Pre-download faster-whisper tiny int8 model so first /transcribe request is instant
RUN python -c "from faster_whisper import WhisperModel; WhisperModel('tiny', device='cpu', compute_type='int8')"

COPY . .

# Install genuine handwriting fonts (Caveat, Patrick Hand, Kalam) into Linux system fonts
RUN mkdir -p /usr/share/fonts/truetype/handwriting && \
    cp /app/app/fonts/*.ttf /usr/share/fonts/truetype/handwriting/ && \
    fc-cache -fv

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
