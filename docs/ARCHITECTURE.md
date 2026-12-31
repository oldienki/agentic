<!-- Generated: 2026-12-31 | Base commit: 38d2548 -->

# Project Architecture: Agentic Workflow Framework

## 1. Overview & Domain Model

`agentic/` provides a repository-embeddable operating framework for AI coding agents across multi-language projects.
It pairs Markdown workflow specifications, document templates, language specializations, client skills, Python 3.11+ stdlib CLI scripts, and Dockerized media/reverse-engineering tools.

```mermaid
classDiagram
    class Router {
        +AGENTS.md
        +route_by_intent()
    }
    class LifecycleWorkflow {
        +PROCESS.md
        +SKETCH.md
        +PROPOSAL.md
        +VALIDATE.md
        +WORKFLOW.md
    }
    class LanguageModule {
        +WORKFLOW.md
        +ARCHITECT.md
        +REVIEW.md
        +review_roles/
        +notes/
    }
    class SkillAdapter {
        +SKILL.md
    }
    class HostScript {
        +agentic-lint.py
        +link-skills.py
    }
    class DockerTool {
        +presentation.py
        +deepdive.py
        +ghidra-mcp.py
    }

    Router --> LifecycleWorkflow
    Router --> SkillAdapter
    SkillAdapter --> LifecycleWorkflow
    LifecycleWorkflow --> LanguageModule
    HostScript --> LifecycleWorkflow
    HostScript --> SkillAdapter
    SkillAdapter --> DockerTool
```

## 2. Component Architecture

The repository splits into six functional areas under `agentic/`:

- **Core workflows (`*.md`):** Router (`AGENTS.md`), lifecycle specs (`PROCESS.md`, `SKETCH.md`, `PROPOSAL.md`, `VALIDATE.md`, `WORKFLOW.md`, `REVIEW_AGENTS.md`), documentation specs (`REARCHITECT.md`, `STYLE.md`, `ARTICLE.md`, `REVISION.md`, `REQUEST.md`), and tool guides (`PRESENTATION.md`, `DEEPDIVE.md`, `GHIDRA.md`).
- **Document templates (`templates/`):** Skeletons for local plans (`plan.md`), proposals (`proposal.md`), and design sketches (`sketch.md`).
- **Language guides (`lang/<lang>/`):** Phase 4 commands, architecture guides, role-based review workflows, role checklists, and durable notes for `rust`, `fs`, `python`, `bash`, and `go`.
- **Client skills (`skills/<name>/SKILL.md`):** Discoverable skill descriptors for `agy` and Claude Code pointing to core workflows.
- **Host scripts (`scripts/`):** `agentic-lint.py` validates workflow documents and proposal validation freshness; `link-skills.py` registers skills into `.agents/skills.json` and `.claude/skills/`.
- **Dockerized tools (`tools/`):** `presentation/` (Marp + Mermaid + Chromium), `deepdive/` (Kokoro/Piper ONNX TTS + FFmpeg), and `ghidra/` (headless `pyghidra-mcp` Streamable HTTP backend + helper scripts).
- **Task runner & CI (`Justfile`, `.github/workflows/`):** Local test and image recipes plus GitHub Actions workflows that build and publish Docker images to GHCR.

```mermaid
flowchart TD
    HostRepo[Host Repository] --> AgentsLink[AGENTS.md symlink]
    AgentsLink --> Workflows[Core Workflows *.md]
    HostRepo --> SkillLinks[.agents & .claude links]
    SkillLinks --> Skills[skills/*/SKILL.md]
    Skills --> Workflows
    Workflows --> Templates[templates/*.md]
    Workflows --> Langs[lang/ rust, fs, python, bash, go]
    Scripts[scripts/agentic-lint.py & link-skills.py] --> HostRepo
    Tools[tools/ presentation, deepdive, ghidra] --> Docker[Docker Containers]
    Justfile --> Scripts
    Justfile --> Tools
```

## 3. External Integrations & Trust Boundaries

- **Host Git repository:** `agentic-lint.py` executes `git -C <root>` read-only commands (`rev-parse`, `log`, `status`, `show-ref`) to verify commits, branches, and referenced-file changes.
- **Agent client configs:** `link-skills.py` writes `.agents/skills.json` and `.claude/skills/*` symlinks inside the target workspace. `ghidra-mcp.py connect` writes `~/.gemini/config/mcp_config.json` (global) and `<workspace>/.mcp.json` or `~/.claude.json`.
- **Docker daemon & GHCR:** `presentation.py`, `deepdive.py`, and `ghidra-mcp.py` invoke `docker` to build, inspect, pull, and run containers.
  - `presentation.py` and `deepdive.py` bind-mount the host workspace read-write and pass `--user uid:gid`.
  - `ghidra-mcp.py` binds HTTP on `127.0.0.1:<port>`, mounts the host repository read-only (`/workspace/repo:ro`), mounts `.cache/ghidra` and exports read-write, and runs the container without `--user`.
- **GitHub Actions (`.github/workflows/`):** Builds and pushes Docker images to `ghcr.io` on path-filtered pushes and `workflow_dispatch`.

```mermaid
flowchart LR
    User[Developer / Agent] --> Scripts[Python Stdlib CLIs]
    Scripts -->|git subprocess| GitRepo[Host Git Repo]
    Scripts -->|JSON / symlinks| ClientCfg[agy / Claude Configs]
    Scripts -->|docker CLI| Daemon[Docker Daemon]
    Daemon -->|127.0.0.1:8000 HTTP| GhidraMCP[pyghidra-mcp Container]
    Daemon -->|bind mount rw| MediaEngines[Marp / Kokoro / Piper Containers]
```

## 4. Data Flow, Concurrency & State Management

All host CLIs are short-lived, single-process commands except `ghidra-mcp.py up`, which starts a persistent container.
Ghidra project files (`.gpr`/`.rep`) do not support concurrent writers; `ghidra-mcp.py` uses `run_helper_with_lock_guard()` to stop the running MCP server container before running headless import/export helper containers and restart it in a `finally` block.
`presentation/` and `deepdive/` use content-addressed SHA256 caches (`.cache/presentation/mermaid/`, `.cache/deepdive/tts/`) to skip unchanged renders.

```mermaid
stateDiagram-v2
    [*] --> DraftSketch: SKETCH.md
    DraftSketch --> ActiveSketch: user approves
    ActiveSketch --> CreatedProposal: PROPOSAL.md
    CreatedProposal --> ValidatedProposal: VALIDATE.md
    ValidatedProposal --> ActivePlan: WORKFLOW.md Phase 2
    ActivePlan --> BlockedPlan: circuit breaker
    BlockedPlan --> ActivePlan: user guidance
    ActivePlan --> ReviewedPlan: Phase 5 APPROVE
    ReviewedPlan --> Archived: Phase 6 DONE + proposals/done
    Archived --> ActiveSketch: sync roadmap
    ActiveSketch --> RealizedSketch: all slices shipped
```

## 5. Key Sequence Diagrams

### Proposal Validation Freshness & Implementation Flow

```mermaid
sequenceDiagram
    participant Agent
    participant Lint as agentic-lint.py
    participant Git as Host Git
    participant Plan as project/PLAN_*.md

    Agent->>Lint: fingerprint docs/proposals/x.md
    Lint-->>Agent: sha256:<12-hex>
    Agent->>Git: rev-parse --short HEAD
    Git-->>Agent: <short_hash>
    Note over Agent: Records Validation Record in proposal
    Agent->>Lint: check --only validation
    Lint->>Git: log <short_hash>..HEAD -- <referenced_paths>
    Git-->>Lint: changed commits (if any)
    Lint-->>Agent: 0 errors, 0 warnings
    Agent->>Plan: Create PLAN_<name>.md and execute Phases 3-6
```

## 6. Architectural Invariants

| Invariant | Level | Verification Mechanism | Status |
| :--- | :--- | :--- | :--- |
| Scripts and host CLIs use Python 3.11+ stdlib only | Test / Review | `just -f Justfile test` in clean stdlib environment | Enforced |
| Templates match `agentic-lint.py` schema rules | Unit Test | `scripts/tests/test_agentic_lint.py` (`TestTemplatesMatchLinter`) | Enforced |
| Documentation in `docs/` and `README.md` never links to `docs/proposals/` | Lint / Test | `python3 scripts/agentic-lint.py check --only doc-links` | Enforced |
| At most one `active` plan exists per branch | Lint / Test | `python3 scripts/agentic-lint.py check --only plans` | Enforced |
| Ghidra headless helpers never run concurrently with active MCP container | Unit Test | `tools/ghidra/tests/test_ghidra_mcp.py` (`lock_guard` tests) | Enforced |
| Ghidra MCP HTTP server binds localhost (`127.0.0.1`) only | Unit Test | `tools/ghidra/tests/test_ghidra_mcp.py` | Enforced |
| Framework internal Markdown links, fences, and role schemas remain valid | Lint / CI | `agentic-lint.py --self` + `.github/workflows/ci.yml` | Proposed |

## 7. Architectural Debt & Bottlenecks

- **Validation path extraction misses `file:line` citations:** `scripts/agentic-lint.py:309` splits on `#` and `::` but not `:`, silently dropping `path/to/file.py:42` references during staleness checks.
- **Minor vs. Standard plan detection heuristic:** `scripts/agentic-lint.py:402` infers Standard tier from `high` risk or presence of `## Scope`, silently treating a Standard plan missing `Scope` as Minor.
- **Ghidra export path and MCP tool name drift:** `tools/ghidra/ghidra-mcp.py:114` and `:593` default to `docs/re-exports`, while `AGENTS.md:51`, `REARCHITECT.md:21`, `GHIDRA.md:133`, and `skills/ghidra/SKILL.md:19` cite `re-exports/`. `GHIDRA.md:66` names `list_binaries` instead of `list_project_binaries`.
- **Duplicated review workflows and drift:** `lang/rust/REVIEW.md` and `lang/fs/REVIEW.md` lack `Range`, `docs/NOTES.md`, multi-language routing, and Phase 5 copy instructions present in `lang/python/REVIEW.md` and `lang/bash/REVIEW.md`, and both end with unclosed code fences (`:170`).
- **Contradictory relative link base:** `templates/*.md`, `WORKFLOW.md:178`, `PROPOSAL.md:18`, and `SKETCH.md:28` use repo-root-relative links (broken in Markdown viewers), whereas `ARTICLE.md:33` and `GHIDRA.md:133` use file-relative links.
- **Missing CI test workflow and `ghidra-mcp.yml` branch mismatch:** `.github/workflows/ghidra-mcp.yml:5` triggers only on `main` while the default branch is `master`; no workflow runs `just test`.
- **Tooling hardening gaps:** `ghidra-mcp.py` runs containers as root (no `--user`), `presentation.py` and `deepdive.py` omit subprocess timeouts, `Justfile` depends on undocumented `git-docker-publish`, and `agentic/` lacks `.gitignore`.
- **Language and skill gaps:** `lang/python/` lacks `PYTHON_ARCHITECT.md`; `lang/go/` lacks `GO_ARCHITECT.md` and `REVIEW.md`; `REVISION.md` and `REQUEST.md` lack skills.
