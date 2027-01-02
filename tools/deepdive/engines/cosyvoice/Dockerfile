FROM python:3.10-slim

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Local CPU Fun-CosyVoice3-0.5B multilingual Deep Dive TTS engine (Russian default)"
LABEL org.opencontainers.image.licenses="Apache-2.0"

ARG COSYVOICE_COMMIT=06becc8476ae40d1cb9afe8143e7311e650a301c

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache \
    HF_HOME=/tmp/.cache/huggingface \
    MPLCONFIGDIR=/tmp/.cache/matplotlib \
    NUMBA_CACHE_DIR=/tmp/.cache/numba \
    COSYVOICE_REPO=/opt/deepdive/CosyVoice \
    DEEPDIVE_MODELS_DIR=/opt/deepdive/models-cache

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      ffmpeg \
      git \
      libsndfile1 \
      sox \
      libsox-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/deepdive

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir \
      --extra-index-url https://download.pytorch.org/whl/cpu \
      torch==2.3.1+cpu \
      torchaudio==2.3.1+cpu

RUN pip install --no-cache-dir \
      conformer==0.3.2 \
      diffusers==0.29.0 \
      gdown==5.1.0 \
      hydra-core==1.3.2 \
      HyperPyYAML==1.2.3 \
      inflect==7.3.1 \
      librosa==0.10.2 \
      lightning==2.2.4 \
      matplotlib==3.7.5 \
      networkx==3.1 \
      numpy==1.26.4 \
      omegaconf==2.3.0 \
      onnxruntime==1.18.0 \
      "openai-whisper>=20240930" \
      protobuf==4.25 \
      pydantic==2.7.0 \
      rich==13.7.1 \
      scipy \
      soundfile==0.12.1 \
      tqdm \
      transformers==4.51.3 \
      wget==3.2 \
      x-transformers==2.11.24

# Pin FunAudioLLM/CosyVoice + Matcha-TTS submodule (model weights live in host cache ~/.cache/deepdive/models)
RUN git clone --recurse-submodules https://github.com/FunAudioLLM/CosyVoice.git /opt/deepdive/CosyVoice \
    && cd /opt/deepdive/CosyVoice \
    && git checkout "${COSYVOICE_COMMIT}" \
    && git submodule update --init --recursive \
    && rm -rf /opt/deepdive/CosyVoice/.git /opt/deepdive/CosyVoice/third_party/Matcha-TTS/.git

RUN pip install --no-cache-dir tomli

COPY common.py /opt/deepdive/common.py
COPY engines/cosyvoice/runner.py /opt/deepdive/runner.py
COPY engines/cosyvoice/voices /opt/deepdive/voices

RUN mkdir -p /opt/deepdive/models-cache \
    && groupadd -g 1000 deepdive \
    && useradd -u 1000 -g 1000 -M -d /tmp -s /bin/sh deepdive \
    && chmod +x /opt/deepdive/runner.py \
    && chmod -R a+rX /opt/deepdive \
    && chown 1000:1000 /opt/deepdive/models-cache

USER 1000:1000
WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/deepdive/runner.py"]
