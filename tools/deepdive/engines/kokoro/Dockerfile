FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Local CPU Kokoro-82M ONNX multi-speaker Deep Dive TTS engine"
LABEL org.opencontainers.image.licenses="MIT"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    espeak-ng \
    ffmpeg \
    libsndfile1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/deepdive

RUN pip install --no-cache-dir \
    kokoro-onnx \
    numpy \
    soundfile

RUN mkdir -p /opt/deepdive/models \
    && curl -fsSL -o /opt/deepdive/models/kokoro-v1.0.onnx \
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx" \
    && curl -fsSL -o /opt/deepdive/models/voices-v1.0.bin \
        "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin"

COPY common.py /opt/deepdive/common.py
COPY pronunciation.toml /opt/deepdive/pronunciation.toml
COPY engines/kokoro/runner.py /opt/deepdive/runner.py
RUN chmod +x /opt/deepdive/runner.py

WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/deepdive/runner.py"]
