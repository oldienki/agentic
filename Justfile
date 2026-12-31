ghidra_image := env_var_or_default("GHIDRA_MCP_IMAGE", "ghcr.io/oldienki/ghidra-mcp:latest")
ghidra_port := env_var_or_default("GHIDRA_MCP_PORT", "8000")
presentation_marp_image := env_var_or_default("PRESENTATION_MARP_IMAGE", "ghcr.io/oldienki/presentation-marp:latest")

# List available targets
default:
    @just --list

# Rebuild the Ghidra MCP Docker image
build-ghidra-image:
    python3 tools/ghidra/ghidra-mcp.py build --image {{ghidra_image}}

# Build and publish the Ghidra MCP Docker image to ghcr.io
publish-ghidra-image: build-ghidra-image
    git-docker-publish {{ghidra_image}}

# Connect the Ghidra MCP server (and agentic skills) to detected agy/claude clients
connect-ghidra workspace="..":
    python3 tools/ghidra/ghidra-mcp.py connect \
        --client auto \
        --port {{ghidra_port}} \
        --workspace {{workspace}} \
        --link-skills

# Rebuild a presentation engine Docker image (default: marp)
build-presentation-image engine="marp":
    python3 tools/presentation/presentation.py build-image --engine {{engine}}

# Build and publish the Marp presentation Docker image to ghcr.io
publish-presentation-image:
    python3 tools/presentation/presentation.py build-image --engine marp --image {{presentation_marp_image}}
    git-docker-publish {{presentation_marp_image}}

# Link all agentic skills into detected agy/claude clients
link-skills workspace=".." client="auto":
    python3 scripts/link-skills.py --workspace {{workspace}} --client {{client}}

# Check plans, proposals, sketches, and docs in a project (default: parent of agentic/)
lint-docs workspace=".." *args="":
    python3 scripts/agentic-lint.py check --root {{workspace}} {{args}}

# Self-check the agentic/ framework repository (links, fences, skills, review roles, templates)
lint-self *args="":
    python3 scripts/agentic-lint.py check --self --strict {{args}}

# Run every unit test suite (scripts, presentation, deepdive, ghidra); no Docker required
test: test-scripts test-presentation test-deepdive test-ghidra

# Run Ghidra MCP tooling unit tests (docker and pyghidra are faked)
test-ghidra:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/ghidra/tests -v

# Run shared script unit tests
test-scripts:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s scripts/tests -v

# Run presentation tooling unit tests
test-presentation:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/presentation/tests -v

# Rebuild a local Deep Dive TTS Docker image (kokoro, piper, or all)
build-deepdive-image engine="kokoro":
    python3 tools/deepdive/deepdive.py build-image --engine {{engine}}

# Build and publish a local Deep Dive TTS Docker image to ghcr.io
publish-deepdive-image engine="kokoro":
    python3 tools/deepdive/deepdive.py build-image --engine {{engine}}
    git-docker-publish ghcr.io/oldienki/deepdive-{{engine}}:latest

# Run Deep Dive tooling unit tests
test-deepdive:
    PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/deepdive/tests -v
