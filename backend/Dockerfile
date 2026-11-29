FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    WHISPER_MODEL=tiny

# Install system dependencies: FFmpeg, Cairo, build tools (for whisper/tiktoken)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libcairo2 \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgdk-pixbuf-2.0-0 \
    shared-mime-info \
    fonts-dejavu-core \
    fonts-comic-neue \
    gcc \
    g++ \
    make \
    rustc \
    cargo \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python deps (pin setuptools<81 so openai-whisper's setup.py finds pkg_resources)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir "setuptools<81" wheel

# Install torch CPU-only (much smaller than GPU version)
RUN pip install --no-cache-dir torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

# Build openai-whisper without build isolation so it uses setuptools<81 (with pkg_resources)
RUN pip install --no-cache-dir --no-build-isolation openai-whisper==20240930

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Clean up build tools to reduce image size
RUN apt-get purge -y gcc g++ make rustc cargo && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*

# Pre-download Whisper tiny model so first /transcribe request is fast and fits 512MB RAM
RUN python -c "import whisper; whisper.load_model('tiny')"

COPY . .

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
