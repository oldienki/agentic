FROM node:22-bookworm-slim

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Typst + Mermaid + SVGO pure-vector dual-theme SVG slidecast presentation renderer"
LABEL org.opencontainers.image.licenses="MIT"

ARG TYPST_VERSION=0.13.1

ENV DEBIAN_FRONTEND=noninteractive \
    PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true \
    PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium \
    CHROME_PATH=/usr/bin/chromium \
    NODE_PATH=/opt/presentation-typst/node_modules

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    chromium \
    curl \
    fontconfig \
    fonts-dejavu-core \
    fonts-inter \
    fonts-jetbrains-mono \
    fonts-liberation \
    fonts-noto-color-emoji \
    fonts-noto-core \
    python3 \
    xz-utils \
    && fc-cache -f \
    && rm -rf /var/lib/apt/lists/*

RUN set -eux; \
    arch="$(uname -m)"; \
    case "${arch}" in \
        x86_64) typst_target="x86_64-unknown-linux-musl" ;; \
        aarch64|arm64) typst_target="aarch64-unknown-linux-musl" ;; \
        *) echo "Unsupported architecture: ${arch}" >&2; exit 1 ;; \
    esac; \
    url="https://github.com/typst/typst/releases/download/v${TYPST_VERSION}/typst-${typst_target}.tar.xz"; \
    curl -fsSL "${url}" -o /tmp/typst.tar.xz; \
    tar -xJf /tmp/typst.tar.xz -C /tmp; \
    install -m 0755 "/tmp/typst-${typst_target}/typst" /usr/local/bin/typst; \
    rm -rf /tmp/typst.tar.xz "/tmp/typst-${typst_target}"; \
    typst --version

WORKDIR /opt/presentation-typst

RUN npm init -y >/dev/null 2>&1 \
    && npm install --no-audit --no-fund \
        @mermaid-js/mermaid-cli@^11.4.2 \
        puppeteer-core@^23.11.1 \
        svgo@^4.0.0 \
    && npm cache clean --force

COPY deck_structure.py /opt/presentation-typst/deck_structure.py
COPY engines/typst/md_to_typst.py /opt/presentation-typst/md_to_typst.py
COPY engines/typst/md_to_html.py /opt/presentation-typst/md_to_html.py
COPY engines/typst/themes/ /opt/presentation-typst/themes/
COPY engines/typst/runner.py /opt/presentation-typst/runner.py
RUN chmod +x /opt/presentation-typst/runner.py

ENV PATH="/opt/presentation-typst/node_modules/.bin:${PATH}" \
    HOME=/tmp \
    XDG_CACHE_HOME=/tmp/.cache \
    XDG_CONFIG_HOME=/tmp/.config

WORKDIR /workspace/repo

ENTRYPOINT ["python3", "/opt/presentation-typst/runner.py"]
