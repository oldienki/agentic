# Agentic Workflow

A structured operating framework for AI coding agents (Claude Code, Cascade, Devin, Cursor, and others) on multi-language systems and embedded software.
It turns ad-hoc code generation into a predictable engineering process: discussed designs, validated proposals, planned tasks with tests, per-task verification gates, role-based review, and circuit breakers against infinite fix loops.

This README is an overview. Each workflow file is the single source of its own rules.

## Workflows

| Workflow | File | Purpose |
| :--- | :--- | :--- |
| End-to-end process | [PROCESS.md](PROCESS.md) | Sketch → Proposal → Validation → Implementation, entry points, artifact map. |
| Design sketch | [SKETCH.md](SKETCH.md) | Shape a broad vision and a phased roadmap with the user. |
| Architecture proposal | [PROPOSAL.md](PROPOSAL.md) | Turn one roadmap slice into a concrete, self-contained change specification. |
| Proposal validation | [VALIDATE.md](VALIDATE.md) | Check a proposal against the live codebase before planning. |
| Implementation | [WORKFLOW.md](WORKFLOW.md) | Change tiers (Trivial, Minor, Standard), plans, Triad tests, gates, atomic commits, change review, archival. |
| Code review | [REVIEW.md](REVIEW.md), `lang/<lang>/REVIEW.md`, [REVIEW_AGENTS.md](REVIEW_AGENTS.md) | Multi-pass, role-based review of a diff; optional parallel mode with one sub-agent per role. |
| Architecture extraction | [REARCHITECT.md](REARCHITECT.md) | Build and update `docs/ARCHITECTURE.md` from the code. |
| Writing style | [STYLE.md](STYLE.md) | ASD-STE100-inspired rules for AI-facing documents; reference rules for proposals. |
| Human articles | [ARTICLE.md](ARTICLE.md) | Readable topic articles grounded in code. |
| Version history | [REVISION.md](REVISION.md) | Revision history from commits or tags. |
| Upstream requests | [REQUEST.md](REQUEST.md) | Feature requests and bug reports for dependencies. |
| Presentations | [PRESENTATION.md](PRESENTATION.md) | Markdown + Mermaid decks built to PDF/HTML/PPTX in Docker. |
| Slidecasts | [SLIDECAST.md](SLIDECAST.md) | 3-language (`en`/`ru`/`es`), dual-theme (`light`/`dark`) blog HTML + inline SVG slidecasts. |
| Deep Dives | [DEEPDIVE.md](DEEPDIVE.md) | Two-host audio and slide videos with local ONNX TTS. |
| Empirical research | [RESEARCH.md](RESEARCH.md) | Standalone R&D, pre-proposal feasibility spikes, OS/network simulations, and benchmarks composing other skills. |
| Binary investigation | [GHIDRA.md](GHIDRA.md) | Closed-source binaries and SDKs through a headless Ghidra MCP server. |

Document templates live in [templates/](templates/): [plan.md](templates/plan.md), [proposal.md](templates/proposal.md), [sketch.md](templates/sketch.md), and [research.md](templates/research.md).

## Language Support

| Language | Phase 4 commands | Architecture guide | Review roles |
| :--- | :--- | :--- | :--- |
| Rust | [RUST_WORKFLOW.md](lang/rust/RUST_WORKFLOW.md) | [RUST_ARCHITECT.md](lang/rust/RUST_ARCHITECT.md) | [REVIEW.md](lang/rust/REVIEW.md): Unsafe Soundness, Concurrency, Systems Architect, Embedded Baremetal, Cross-Cutting |
| F# | [FS_WORKFLOW.md](lang/fs/FS_WORKFLOW.md) | [FS_ARCHITECT.md](lang/fs/FS_ARCHITECT.md) | [REVIEW.md](lang/fs/REVIEW.md): Type-Driven Architect, Concurrency, Cross-Cutting, Interop & Unsafe, Performance |
| Python | [PYTHON_WORKFLOW.md](lang/python/PYTHON_WORKFLOW.md) | [PYTHON_ARCHITECT.md](lang/python/PYTHON_ARCHITECT.md) | [REVIEW.md](lang/python/REVIEW.md): Process & Shell Safety, Resource Lifecycle, Reliability & External I/O, Python Architect |
| Bash / POSIX `sh` | [BASH_WORKFLOW.md](lang/bash/BASH_WORKFLOW.md) | [BASH_ARCHITECT.md](lang/bash/BASH_ARCHITECT.md) | [REVIEW.md](lang/bash/REVIEW.md): Quoting & Injection, POSIX Portability, Process & Cleanup |
| Go | [GO_WORKFLOW.md](lang/go/GO_WORKFLOW.md) | [GO_ARCHITECT.md](lang/go/GO_ARCHITECT.md) | [REVIEW.md](lang/go/REVIEW.md): Concurrency & Context, Error & Resource Reliability, Performance & Allocation, Go Architect |

Without a review file, Phase 5 uses the Baseline Change Review Checklist in `WORKFLOW.md`.
Without a workflow file, the agent asks the user for the format, test, lint, and dependency-check commands.
`lang/<lang>/notes/` stores durable language learnings.

To add a review role, follow the heading schema in [REVIEW.md](REVIEW.md) (`## Role Guideline: <Name>` with five `###` subsections), then add a row to that language's `REVIEW.md` Stage 1 table and Step 2.1 map.

## Setup

1. Place `agentic/` in the repository root (a clone, a Git submodule, or a copy).
2. Bootstrap the repository in one idempotent command: `just -f agentic/Justfile bootstrap` (pass `--init-notes` to create a starter `docs/NOTES.md`). This links `AGENTS.md`, registers and prunes skills for Claude Code and agy, creates `project/`, and checks whether `project/` is ignored by Git.
   - Windsurf reads the same `AGENTS.md` file as `.windsurfrules`. Optional slash commands go to `.windsurf/workflows/<name>.md` with one line such as "Read and execute `agentic/WORKFLOW.md`."
3. Add project documents under `docs/` as needed:

| Document | Purpose |
| :--- | :--- |
| `docs/NOTES.md` | Project rules and overrides of framework defaults (gate commands, test tiers, archive policy, technology split). |
| `docs/TESTING_NOTES.md` | Test tiers, runners, environments, timing. |
| `docs/ARCHITECTURE.md` | Current architecture, maintained via `REARCHITECT.md`. |
| `docs/SKETCH.md`, `docs/sketches/` | Design sketches and roadmaps. |
| `docs/proposals/`, `docs/proposals/done/` | Active and implemented proposals. |

Keep `AGENTS.md` generic. Put every project-specific rule in `docs/NOTES.md`.

## Tools

| Tool | Command | Purpose |
| :--- | :--- | :--- |
| Document lint | `just -f agentic/Justfile lint-docs` | Checks plans, proposals, sketches, architecture freshness, upstream requests, validation freshness, and doc links (`--format json` supported). |
| Framework self-lint | `just -f agentic/Justfile lint-self` | Verifies internal links, code fences, skill frontmatter and registration, review role schemas, and template parity in `agentic/`. |
| Project bootstrap | `just -f agentic/Justfile bootstrap` | Idempotently links `AGENTS.md`, registers/prunes skills, creates `project/`, and checks Git ignore (`--init-notes` optional). |
| Skill linking | `just -f agentic/Justfile link-skills` | Links `skills/*` into `.claude/skills/` and `.agents/skills.json` (pass `--prune` to remove stale links). |
| Presentations | `tools/presentation/presentation.py` | `check`, `preview`, `build` for decks under `docs/presentations/`. |
| Deep Dives | `tools/deepdive/deepdive.py` | `check`, `preview`, `build` for episodes under `docs/deepdives/`. |
| Ghidra MCP | `tools/ghidra/ghidra-mcp.py` | Runs and connects the headless Ghidra MCP server. |
| Research helper | `tools/research/research.py` | Host capability probe (`env`), experiment scaffolding (`init`), benchmark stats (`stats`), and scoped `cleanup`. |

Run `just -f agentic/Justfile test` for every unit test suite (no Docker required), and `just -f agentic/Justfile --list` for every recipe.

## Directory Structure

```text
agentic/
├── AGENTS.md            ← router; symlink into the project root
├── *.md                 ← workflows (see the Workflows table)
├── templates/           ← plan, proposal, and sketch templates
├── lang/<lang>/         ← <LANG>_WORKFLOW.md, <LANG>_ARCHITECT.md, REVIEW.md, review_roles/, notes/
├── skills/<name>/       ← thin skills that point at the workflows
├── scripts/             ← agentic-lint.py, link-skills.py, tests/
├── tools/               ← presentation, deepdive, ghidra, and research tooling with Dockerfiles and tests
└── Justfile
```

`agentic/` usually is a separate nested Git repository that the project does not track. Run Git commands inside `agentic/` when you change workflow files.

## Requirements

- `git`, `python3` (3.11+ for the scripts), and `just` for recipes.
- The language toolchain named in the matching `lang/<lang>/<LANG>_WORKFLOW.md`.
- Docker for presentations, Deep Dives, and Ghidra.

## Metadata

- **Author:** Alexey Sudachan
- **License:** MIT
- **Original GitHub Repo:** https://github.com/oldienki/agentic
