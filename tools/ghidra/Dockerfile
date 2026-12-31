ARG BASE_IMAGE=ghcr.io/clearbluejar/pyghidra-mcp:latest
FROM ${BASE_IMAGE}

LABEL org.opencontainers.image.source="https://github.com/oldienki/agentic"
LABEL org.opencontainers.image.description="Headless Ghidra MCP server with incremental binary/header import and readable C/struct export helpers"
LABEL org.opencontainers.image.licenses="MIT"

USER root

RUN mkdir -p \
    /opt/agentic-ghidra/scripts \
    /workspace/repo \
    /workspace/binaries \
    /workspace/headers \
    /workspace/projects \
    /workspace/exports

COPY scripts/import_binary.py /opt/agentic-ghidra/scripts/import_binary.py
COPY scripts/import_headers.py /opt/agentic-ghidra/scripts/import_headers.py
COPY scripts/export_readable.py /opt/agentic-ghidra/scripts/export_readable.py
RUN chmod +x \
    /opt/agentic-ghidra/scripts/import_binary.py \
    /opt/agentic-ghidra/scripts/import_headers.py \
    /opt/agentic-ghidra/scripts/export_readable.py

ENV AGENTIC_GHIDRA_SCRIPTS="/opt/agentic-ghidra/scripts"

EXPOSE 8000

ENTRYPOINT ["pyghidra-mcp"]
CMD [ \
    "--transport", "streamable-http", \
    "--host", "0.0.0.0", \
    "--port", "8000", \
    "--project-path", "/workspace/projects" \
]
