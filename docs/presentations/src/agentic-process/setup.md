<!-- _class: compact -->
<span class="badge">Setup & Separation</span>

# Generic Rules vs Project Rules

<div class="two-cols">
<div>

### One-Command Bootstrap

```bash
$ just -f agentic/Justfile bootstrap --init-notes
[ok] Linked AGENTS.md -> agentic/AGENTS.md
[ok] Registered skills in .agents/skills.json
[ok] Linked 12 skills into .claude/skills/
[ok] Created starter docs/NOTES.md
```

- Requires only `git`, `python3` (3.11+), and `just`
- Docker needed only for optional media/Ghidra tools

</div>
<div>

### Clean Repo Boundary
- **`agentic/`** — reusable workflows, templates, 5 language guides, skills
- **`docs/NOTES.md`** — host overrides, custom build/test rules
- **`docs/TESTING_NOTES.md`** — test tiers, harnesses, timing
- **`docs/ARCHITECTURE.md`** — verified live system map (`REARCHITECT.md`)

</div>
</div>

<!--
Never fork generic workflows inside agentic/ to encode project quirks. Bootstrap symlinks AGENTS.md, registers all 12 skills, creates untracked project/, and lets docs/NOTES.md override verification commands and project conventions cleanly.
-->
