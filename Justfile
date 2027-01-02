ghidra_image := env_var_or_default("GHIDRA_MCP_IMAGE", "ghcr.io/oldienki/ghidra-mcp:latest")
ghidra_port := env_var_or_default("GHIDRA_MCP_PORT", "8000")
presentation_image_prefix := env_var_or_default("PRESENTATION_IMAGE_PREFIX", "ghcr.io/oldienki/presentation")
presentation_marp_image := env_var_or_default("PRESENTATION_MARP_IMAGE", presentation_image_prefix + "-marp:latest")
deepdive_image_prefix := env_var_or_default("DEEPDIVE_IMAGE_PREFIX", "ghcr.io/oldienki/deepdive")
docker_push := env_var_or_default("DOCKER_PUSH_CMD", "docker push")

# List available targets
default:
    @just --list

# Rebuild the Ghidra MCP Docker image
build-ghidra-image:
    python3 tools/ghidra/ghidra-mcp.py build --image {{ghidra_image}}

# Build and publish the Ghidra MCP Docker image to ghcr.io
publish-ghidra-image: build-ghidra-image
    {{docker_push}} {{ghidra_image}}

# Connect the Ghidra MCP server (and agentic skills) to detected agy/claude clients
connect-ghidra workspace="..":
    python3 tools/ghidra/ghidra-mcp.py connect \
        --client auto \
        --port {{ghidra_port}} \
        --workspace {{workspace}} \
        --link-skills

# Rebuild a presentation engine Docker image (marp, typst, or all)
build-presentation-image engine="marp":
    python3 tools/presentation/presentation.py build-image --engine {{engine}}

# Build and publish a presentation engine Docker image to ghcr.io (marp or typst)
publish-presentation-image engine="marp":
    #!/usr/bin/env bash
    set -euo pipefail
    if [ "{{engine}}" = "marp" ]; then
        img="{{presentation_marp_image}}"
    else
        img="{{presentation_image_prefix}}-{{engine}}:latest"
    fi
    python3 tools/presentation/presentation.py build-image --engine "{{engine}}" --image "$img"
    {{docker_push}} "$img"

# Idempotently bootstrap a host repository (AGENTS.md symlink, skills, project/ check)
bootstrap workspace=".." client="auto" *args="":
    python3 scripts/bootstrap.py --workspace {{workspace}} --client {{client}} {{args}}

# Link all agentic skills into detected agy/claude clients (pass --prune to remove stale links)
link-skills workspace=".." client="auto" *args="":
    python3 scripts/link-skills.py --workspace {{workspace}} --client {{client}} {{args}}

# Check plans, proposals, sketches, and docs in a project (default: parent of agentic/)
lint-docs workspace=".." *args="":
    python3 scripts/agentic-lint.py check --root {{workspace}} {{args}}

# Self-check the agentic/ framework repository (links, fences, skills, review roles, templates)
lint-self *args="":
    python3 scripts/agentic-lint.py check --self --strict {{args}}

# Run every unit test suite (scripts, presentation, deepdive, ghidra, research); no Docker required
test: test-scripts test-presentation test-deepdive test-ghidra test-research

# Run Ghidra MCP tooling unit tests (docker and pyghidra are faked)
test-ghidra:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghidra/tests -v

# Run shared script unit tests
test-scripts:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts/tests -v

# Run presentation tooling unit tests
test-presentation:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/presentation/tests -v

# Rebuild a local Deep Dive TTS Docker image (kokoro, cosyvoice, or all)
build-deepdive-image engine="kokoro":
    python3 tools/deepdive/deepdive.py build-image --engine {{engine}}

# Build and publish a local Deep Dive TTS Docker image to ghcr.io
publish-deepdive-image engine="kokoro":
    python3 tools/deepdive/deepdive.py build-image --engine {{engine}} --image {{deepdive_image_prefix}}-{{engine}}:latest
    {{docker_push}} {{deepdive_image_prefix}}-{{engine}}:latest

# Run Deep Dive tooling unit tests
test-deepdive:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/deepdive/tests -v

# Run empirical research helper unit tests
test-research:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/research/tests -v
