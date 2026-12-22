ghidra_image := env_var_or_default("GHIDRA_MCP_IMAGE", "ghcr.io/oldienki/ghidra-mcp:latest")
ghidra_port := env_var_or_default("GHIDRA_MCP_PORT", "8000")

# List available targets
default:
    @just --list

# Rebuild the Ghidra MCP Docker image
build-ghidra-image:
    python3 ghidra/ghidra-mcp.py build --image {{ghidra_image}}

# Build and publish the Ghidra MCP Docker image to ghcr.io
publish-ghidra-image: build-ghidra-image
    git-docker-publish {{ghidra_image}}

# Connect the Ghidra MCP server (and agentic skills) to detected agy/claude clients
connect-ghidra workspace="..":
    python3 ghidra/ghidra-mcp.py connect \
        --client auto \
        --port {{ghidra_port}} \
        --workspace {{workspace}} \
        --link-skills
