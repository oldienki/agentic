---
name: ghidra
description: >-
  Investigate closed-source binaries and SDK libraries using the headless Ghidra MCP server.
  Use when the user asks how a closed-source library works internally, why a library rejects or
  misclassifies input, which initialization parameters or struct fields control a behavior, or
  when the user asks to annotate functions/structs in Ghidra and export readable C/header views.
---

# Ghidra Binary Investigation Skill

Read `docs/NOTES.md` (if present) and follow [GHIDRA.md](../../GHIDRA.md) strictly across Phases 0–5 using [ghidra-mcp.py](../../tools/ghidra/ghidra-mcp.py).
Check existing `docs/re-notes/` and `docs/re-exports/INDEX.md` before querying Ghidra, persist verified annotations back into Ghidra, and bind findings to exact binary SHA256 digests.
