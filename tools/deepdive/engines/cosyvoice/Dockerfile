FROM ubuntu:24.04 AS builder

ARG AUDIOCPP_COMMIT=e1f9ed3a9437c6c9ed3fc576aae2b73c4397d0f5

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      ca-certificates \
      cmake \
      git \
      ninja-build \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /src

RUN git clone --recurse-submodules https://github.com/0xShug0/audio.cpp.git /src/audio.cpp \
    && cd /src/audio.cpp \
    && git checkout "${AUDIOCPP_COMMIT}" \
    && git submodule update --init --recursive

RUN cd /src/audio.cpp \
    && cmake -S . -B build -G Ninja \
      -DCMAKE_BUILD_TYPE=Release \
      -DAUDIOCPP_MODEL_SET=custom \
      -DAUDIOCPP_MODELS=cosyvoice3 \
      -DAUDIOCPP_DEPLOYMENT_BUILD=ON \
      -DENGINE_ENABLE_CUDA=OFF \
      -DENGINE_ENABLE_VULKAN=OFF \
      -DENGINE_ENABLE_HIP=OFF \
      -DENGINE_ENABLE_WEBGPU=OFF \
      -DENGINE_ENABLE_CPU_ALL_VARIANTS=ON \
      -DENGINE_BUILD_TESTS=OFF \
      -DENGINE_BUILD_EXAMPLES=OFF \
    && cmake --build build --target audiocpp_cli --parallel "$(nproc)" \
    && mkdir -p /opt/audiocpp \
    && cp -L build/bin/audiocpp_cli /opt/audiocpp/audiocpp_cli \
    && find build -maxdepth 4 \( -name 'libggml*.so*' -o -name 'libengine*.so*' -o -name 'libaudiocpp*.so*' \) -exec cp -a {} /opt/audiocpp/ \; \
    && ls -lh /opt/audiocpp/

FROM ubuntu:24.04

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Local CPU Fun-CosyVoice3-0.5B (audio.cpp GGML Q8_0) Deep Dive TTS engine"
LABEL org.opencontainers.image.licenses="Apache-2.0"

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache \
    DEEPDIVE_MODELS_DIR=/opt/deepdive/models-cache \
    AUDIOCPP_CLI=/opt/audiocpp/audiocpp_cli \
    LD_LIBRARY_PATH=/opt/audiocpp

RUN apt-get update && apt-get install -y --no-install-recommends \
      ca-certificates \
      curl \
      ffmpeg \
      libgomp1 \
      python3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/deepdive

COPY --from=builder /opt/audiocpp /opt/audiocpp
COPY common.py /opt/deepdive/common.py
COPY pronunciation.toml /opt/deepdive/pronunciation.toml
COPY engines/cosyvoice/runner.py /opt/deepdive/runner.py
COPY engines/cosyvoice/voices /opt/deepdive/voices

RUN mkdir -p /opt/deepdive/models-cache \
    && (getent group 1000 >/dev/null || groupadd -g 1000 deepdive) \
    && (id -u 1000 >/dev/null 2>&1 || useradd -u 1000 -g 1000 -M -d /tmp -s /bin/sh deepdive) \
    && chmod +x /opt/deepdive/runner.py /opt/audiocpp/audiocpp_cli \
    && chmod -R a+rX /opt/deepdive /opt/audiocpp \
    && chown 1000:1000 /opt/deepdive/models-cache

USER 1000:1000
WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/deepdive/runner.py"]
