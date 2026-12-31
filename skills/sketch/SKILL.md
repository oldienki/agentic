---
name: sketch
description: >-
  Create a new design sketch or evolve an existing sketch in docs/SKETCH.md or docs/sketches/
  through structured discussion with the user, and slice roadmap items into architecture change
  proposals. Use when shaping a broad vision, exploring multi-phase design trade-offs, continuing
  work on an existing sketch, or selecting the next slice to turn into a proposal.
---

# Design Sketch Skill

Follow the complete workflow in [SKETCH.md](../../SKETCH.md) (and [PROCESS.md](../../PROCESS.md) for how sketches connect to proposals).

## Quick Execution Checklist

1. Read [SKETCH.md](../../SKETCH.md) before creating or editing any sketch.
2. Follow Phases 1–4 strictly:
   - **Phase 1:** Summarize the vision and inspect `docs/ARCHITECTURE.md`, `docs/NOTES.md`, `docs/TESTING_NOTES.md`, and any existing sketches in `docs/SKETCH.md` or `docs/sketches/`.
   - **Phase 2:** Discuss boundaries, non-goals, key architectural choices, trade-offs, and candidate roadmap slices with the user until they agree on the direction.
   - **Phase 3:** Write or update `docs/SKETCH.md` (or `docs/sketches/<short_readable_name>.md` when multiple sketches coexist) from [templates/sketch.md](../../templates/sketch.md) per [STYLE.md](../../STYLE.md), with zero links to `docs/proposals/`.
   - **Phase 4:** Hand off selected roadmap slices to [PROPOSAL.md](../../PROPOSAL.md), and keep shipped slices marked `implemented` with short commit hashes.
