FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Local CPU Silero TTS v5 multi-speaker Russian Deep Dive engine"
LABEL org.opencontainers.image.licenses="MIT"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/deepdive

RUN pip install --no-cache-dir \
    --index-url https://download.pytorch.org/whl/cpu \
    torch \
    && pip install --no-cache-dir \
    numpy \
    soundfile

RUN pip install --no-cache-dir scipy

# Pre-bake Silero TTS v5 Russian model (5 speakers: aidar, baya, kseniya, xenia, eugene @ 48kHz)
RUN mkdir -p /opt/deepdive/models \
    && curl -fsSL -o /opt/deepdive/models/v5_ru.pt \
        "https://models.silero.ai/models/tts/ru/v5_ru.pt"

COPY common.py /opt/deepdive/common.py
COPY engines/silero/runner.py /opt/deepdive/runner.py
RUN chmod +x /opt/deepdive/runner.py

WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/deepdive/runner.py"]
