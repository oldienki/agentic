---
name: ghidra
description: >-
  Investigate closed-source binaries and SDK libraries using the headless Ghidra MCP server.
  Use when the user asks how a closed-source library works internally, why a library rejects or
  misclassifies input, which initialization parameters or struct fields control a behavior, or
  when the user asks to annotate functions/structs in Ghidra and export readable C/header views.
---

# Ghidra Binary Investigation Skill

Follow the complete workflow in [GHIDRA.md](../../GHIDRA.md).

## Quick Execution Checklist

1. Read [GHIDRA.md](../../GHIDRA.md) before starting any binary investigation.
2. Follow Phases 0–5 strictly:
   - **Phase 0:** Ensure `.ghidra.json` exists (`init` if missing) and the backend is running (`status` -> `up` if stopped) via [ghidra-mcp.py](../../tools/ghidra/ghidra-mcp.py).
   - **Phase 1:** Check existing `docs/re-notes/` and `docs/re-exports/INDEX.md`; import only the needed binary/headers incrementally if not yet loaded.
   - **Phase 2–3:** Start from a concrete symbol, string, or header type anchor and traverse only the relevant call/data path via Ghidra MCP tools.
   - **Phase 4:** Persist verified renames, types, and comments back into Ghidra and export readable `.c` / `types.h` files.
   - **Phase 5:** Deliver a Markdown report with exact addresses, struct offsets, and a dynamic verification step.
