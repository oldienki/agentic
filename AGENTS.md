# AGENTS.md — Master AI Router & Operating Guidelines

Symlink (`ln -s agentic/AGENTS.md AGENTS.md`) or copy this file into the project root. Store project-specific engineering rules and overrides in `docs/NOTES.md`.

## Operating Principle & Context Recovery

- Identify the user's intent, read `docs/NOTES.md` (if present), then read and follow the assigned workflow in `agentic/`. Do not act haphazardly or skip phases.
- Before starting implementation, check `project/PLAN_*.md`: resume an `active` plan on the current branch rather than starting over. Only one `active` plan may exist per branch (`DONE_*.md` = archived).

## Development Process (`agentic/PROCESS.md`)

Default lifecycle: **Sketch** (`SKETCH.md`) → **Proposal** (`PROPOSAL.md`) → **Validation** (`VALIDATE.md`) → **Implementation, Review & Finalization** (`WORKFLOW.md`, Phases 0–6, including Phase 5 Change Review and shortened fix-validation cycle) → sync `docs/ARCHITECTURE.md` and sketch roadmap.

- A sketch is optional for small changes or when the user explicitly starts at `PROPOSAL.md`.
- A Trivial change (`WORKFLOW.md` Change Tiers: non-executable edit, or a fix of at most 10 lines in one source file plus its test) needs no proposal and no plan. Discuss it and get explicit user confirmation before the first edit, then follow the `WORKFLOW.md` Trivial Path.
- Multiple active sketches and proposals may coexist; only one `active` plan may exist per branch.
- Before generating `project/PLAN_<name>.md` from a proposal, check whether commits changed the proposal or affected files since its recorded validation commit; re-validate via `VALIDATE.md` if stale. `python3 agentic/scripts/agentic-lint.py check` reports stale validations, malformed plans and proposals, and documentation links to proposals.

## Routing & Skills

| User Intent | Workflow / Guide | Skill (`agentic/skills/`) |
| :--- | :--- | :--- |
| End-to-End Development Process | `agentic/PROCESS.md` | — |
| Idea / Broad Vision / Design Sketch | `agentic/SKETCH.md` | `agentic/skills/sketch/SKILL.md` (`sketch`) |
| Architecture Change Proposal | `agentic/PROPOSAL.md` | `agentic/skills/proposal/SKILL.md` (`proposal`) |
| Proposal Validation / Pre-Plan Check | `agentic/VALIDATE.md` | `agentic/skills/validate/SKILL.md` (`validate`) |
| Feature Implementation / Bug Fix / Refactoring | `agentic/WORKFLOW.md` | `agentic/skills/implement/SKILL.md` (`implement`) |
| Code Review / PR Audit / Diff Inspection | `agentic/REVIEW.md` + `agentic/lang/<lang>/REVIEW.md` (`rust`, `fs`, `python`, `bash`, `go`; optional parallel role agents: `agentic/REVIEW_AGENTS.md`) or `WORKFLOW.md` Phase 5.2 | `agentic/skills/review/SKILL.md` (`review`) |
| Architecture Extraction / System Map | `agentic/REARCHITECT.md` | `agentic/skills/re-architect/SKILL.md` (`re-architect`; optional `ghidra`) |
| Human-Facing Documentation / Technical Article | `agentic/ARTICLE.md` | `agentic/skills/article/SKILL.md` (`article`) |
| Version / Revision History | `agentic/REVISION.md` | `agentic/skills/revision/SKILL.md` (`revision`) |
| Upstream Dependency Feature Request / Bug Report | `agentic/REQUEST.md` | `agentic/skills/request/SKILL.md` (`request`) |
| Technical Presentations (Markdown + Mermaid → PDF/HTML/PPTX) | `agentic/PRESENTATION.md` | `agentic/skills/presentation/SKILL.md` (`presentation`) |
| Multilingual Dual-Theme Blog Slidecasts (3 langs × light/dark, HTML + inline SVG) | `agentic/SLIDECAST.md` | `agentic/skills/slidecast/SKILL.md` (`slidecast`) |
| Technical Audio & Slide-Video Deep Dives (Local ONNX TTS) | `agentic/DEEPDIVE.md` | `agentic/skills/deepdive/SKILL.md` (`deepdive`) |
| Empirical Research / Feasibility Spike / Benchmarks / OS & Network Sim | `agentic/RESEARCH.md` | `agentic/skills/research/SKILL.md` (`research`; composes `ghidra`, `request`, external benches) |
| Closed-Source Binary / SDK Reverse Engineering (Ghidra MCP) | `agentic/GHIDRA.md` | `agentic/skills/ghidra/SKILL.md` (`ghidra`) |
| Direct Q&A / Explanation of Existing Code | Answer directly via codebase exploration. Do not invoke a workflow. | — |

Language workflows for `WORKFLOW.md` Phase 4: `rust`, `go`, `python`, `fs`, `bash` (`agentic/lang/<lang>/<LANG>_WORKFLOW.md`). Link skills into local clients with `just -f agentic/Justfile link-skills`.

## Project Documents

| Document / Area | Audience & Style | Purpose & Owning Guide |
| :--- | :--- | :--- |
| `docs/ARCHITECTURE.md` | AI (`agentic/STYLE.md`) | Overall current system architecture, flows, invariants, debt (`agentic/REARCHITECT.md`). |
| `docs/TESTING_NOTES.md` | AI (`agentic/STYLE.md`) | Full project testing guide for agents (tiers, runners, commands, timing) + links to additional testing docs. |
| `docs/NOTES.md` | AI (`agentic/STYLE.md`) | Project-specific engineering notes, domain quirks, toolchain constraints, and rules to honor during design and coding. |
| `docs/articles/<slug>.md` or `docs/<slug>.md` | Humans (`agentic/ARTICLE.md`) | Readable topic explanations grounded in code; exempt from `STYLE.md` sentence limits. |
| `docs/SKETCH.md` or `docs/sketches/<name>.md` | AI + User (`agentic/STYLE.md`) | Living high-level visions and phased roadmaps (`agentic/SKETCH.md`); sliced into proposals, never executed directly. |
| `docs/proposals/<name>.md` | AI + User (`agentic/STYLE.md`) | Concrete architecture change proposals (`agentic/PROPOSAL.md`, `agentic/VALIDATE.md`); archived to `docs/proposals/done/<yymmdd>_<name>.md`. |
| `docs/presentations/` & `docs/deepdives/` | Mixed | Modular slide decks (`agentic/PRESENTATION.md`), multilingual dual-theme blog slidecasts (`agentic/SLIDECAST.md`), and local TTS audio/video Deep Dives (`agentic/DEEPDIVE.md`). |
| `docs/research/<slug>.md` | AI + User (`agentic/STYLE.md`) | Pinned empirical research reports, feasibility spikes, OS/network simulations, and benchmarks (`agentic/RESEARCH.md`). |
| `docs/re-notes/` & `docs/re-exports/` | AI (`agentic/STYLE.md`) | Ghidra reverse-engineering reports, persistent annotations, and exported `.c`/`.h` views (`agentic/GHIDRA.md`, `.ghidra.json`). |

## Non-Negotiable Rules

- **Read before acting:** Never write code, review code, or create files before reading `docs/NOTES.md` (if present) and the assigned workflow.
- **Documentation boundaries:** Follow `agentic/STYLE.md` for AI/engineering docs and `agentic/ARTICLE.md` for human articles. Never link to `docs/proposals/` or `docs/proposals/done/` from `docs/` documents, sketches, articles, presentations, or `README.md`; state facts directly and cite short commit hashes.
- **Code quality & architecture:** Run format, test, lint, and full build checks per `agentic/lang/<lang>/<LANG>_WORKFLOW.md` and `docs/NOTES.md`. Prefer compile-time invariants and explicit module boundaries. Never suppress warnings without documented justification in the plan.
- **Testing:** Cover the Testing Triad (Happy Path, Edge Cases, Negative Cases) for every executable change above the Trivial tier; a Trivial fix still needs a regression test. Prefer existing harnesses in `docs/TESTING_NOTES.md`. Never delete or weaken existing tests without explicit user direction.
- **Scope & safety:** Do not create files, comments, or documentation outside task scope. Never run destructive commands (`rm -rf`, `git push --force`, `git reset --hard`) without explicit user approval.
- **Commit discipline:** Create atomic task-scoped commits per `WORKFLOW.md` Phase 4.6 (no `git commit -am`). Do not push, amend, or rebase unless explicitly asked.
- **Circuit breaker:** Stop, mark `blocked`, and ask the user after 2 failed task fix attempts or 2 Phase 5 review-fix iterations.
