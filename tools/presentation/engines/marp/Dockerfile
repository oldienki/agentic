FROM node:22-bookworm-slim

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Marp + Mermaid headless presentation renderer with Cyrillic fonts and slide overflow checks"
LABEL org.opencontainers.image.licenses="MIT"

ENV DEBIAN_FRONTEND=noninteractive \
    PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true \
    PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium \
    CHROME_PATH=/usr/bin/chromium \
    NODE_PATH=/opt/presentation-marp/node_modules

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    chromium \
    fontconfig \
    fonts-dejavu-core \
    fonts-inter \
    fonts-jetbrains-mono \
    fonts-liberation \
    fonts-noto-color-emoji \
    fonts-noto-core \
    python3 \
    webp \
    && fc-cache -f \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /opt/presentation-marp

RUN npm init -y >/dev/null 2>&1 \
    && npm install --no-audit --no-fund \
        @marp-team/marp-cli@^4.1.2 \
        @mermaid-js/mermaid-cli@^11.4.2 \
        puppeteer-core@^23.11.1 \
    && npm cache clean --force

COPY deck_structure.py /opt/presentation-marp/deck_structure.py
COPY engines/marp/themes/ /opt/presentation-marp/themes/
COPY engines/marp/check_overflow.mjs /opt/presentation-marp/check_overflow.mjs
COPY engines/marp/runner.py /opt/presentation-marp/runner.py
RUN chmod +x /opt/presentation-marp/runner.py

# Ensure binaries are on PATH and non-root --user runs have writable temp/config dirs
ENV PATH="/opt/presentation-marp/node_modules/.bin:${PATH}" \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache \
    XDG_CONFIG_HOME=/tmp/.config

WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/presentation-marp/runner.py"]
