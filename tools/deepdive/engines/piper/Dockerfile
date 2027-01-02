FROM python:3.12-slim

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Local CPU Piper ONNX multi-speaker Deep Dive TTS engine (RU + EN)"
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
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/deepdive

RUN pip install --no-cache-dir piper-tts

# Pre-bake RU (irina, dmitri, denis) and EN (lessac, ryan, amy) medium ONNX voice models
RUN mkdir -p /opt/deepdive/voices \
    && for spec in \
        "ru/ru_RU/irina/medium/ru_RU-irina-medium" \
        "ru/ru_RU/dmitri/medium/ru_RU-dmitri-medium" \
        "ru/ru_RU/denis/medium/ru_RU-denis-medium" \
        "en/en_US/lessac/medium/en_US-lessac-medium" \
        "en/en_US/ryan/medium/en_US-ryan-medium" \
        "en/en_US/amy/medium/en_US-amy-medium"; do \
        base=$(basename "$spec"); \
        curl -fsSL -o "/opt/deepdive/voices/${base}.onnx" \
            "https://huggingface.co/rhasspy/piper-voices/resolve/main/${spec}.onnx"; \
        curl -fsSL -o "/opt/deepdive/voices/${base}.onnx.json" \
            "https://huggingface.co/rhasspy/piper-voices/resolve/main/${spec}.onnx.json"; \
    done

COPY common.py /opt/deepdive/common.py
COPY engines/piper/runner.py /opt/deepdive/runner.py
RUN chmod +x /opt/deepdive/runner.py

WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/deepdive/runner.py"]
