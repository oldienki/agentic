<!-- Generated: 2027-01-02 | Base commit: 1b33a49 -->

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
        +research.py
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

- **Core workflows (`*.md`):** Router (`AGENTS.md`), lifecycle specs (`PROCESS.md`, `SKETCH.md`, `PROPOSAL.md`, `VALIDATE.md`, `WORKFLOW.md`, `REVIEW.md`, `REVIEW_AGENTS.md`), documentation and research specs (`REARCHITECT.md`, `STYLE.md`, `ARTICLE.md`, `REVISION.md`, `REQUEST.md`, `RESEARCH.md`), and tool guides (`PRESENTATION.md`, `SLIDECAST.md`, `DEEPDIVE.md`, `GHIDRA.md`).
- **Document templates (`templates/`):** Skeletons for local plans (`plan.md`), proposals (`proposal.md`), design sketches (`sketch.md`), and empirical research reports (`research.md`).
- **Language guides (`lang/<lang>/`):** Full parity across all five languages (`rust`, `fs`, `python`, `bash`, `go`): Phase 4 `<LANG>_WORKFLOW.md`, `<LANG>_ARCHITECT.md`, slim `REVIEW.md` supplement referencing `REVIEW.md`, 21 schema-checked `review_roles/*.md` files, and durable `notes/`.
- **Client skills (`skills/<name>/SKILL.md`):** Fourteen thin skill descriptors for `agy` and Claude Code pointing to core workflows (`article`, `deepdive`, `ghidra`, `implement`, `presentation`, `proposal`, `re-architect`, `request`, `research`, `review`, `revision`, `sketch`, `slidecast`, `validate`).
- **Host scripts (`scripts/`):** `agentic-lint.py` validates host documents (including `docs/research/*.md`) and self-checks `agentic/` (`--self`, `--format json`); `link-skills.py` registers and prunes (`--prune`) skills into `.agents/skills.json` and `.claude/skills/`; `bootstrap.py` idempotently onboards host repositories.
- **Tools (`tools/`):** `presentation/` (Marp + Typst pure-vector SVG + Mermaid + Chromium + host-side `slidecast_pack.py` & standalone HTML previewer), `deepdive/` (Kokoro/CosyVoice3 ONNX/audio.cpp TTS + FFmpeg + `pack`), `ghidra/` (headless `pyghidra-mcp` Streamable HTTP backend + helper scripts), and `research/` (zero-dependency host CLI `research.py` for capability probing, scratch scaffolding, distribution statistics, and scoped container/PID/netns cleanup).
- **Task runner & CI (`Justfile`, `.github/workflows/`):** Local test and image recipes plus GitHub Actions workflows for unit tests + strict document linting (`ci.yml`) and path-scoped GHCR Docker image publishing (`deepdive-kokoro.yml`, `deepdive-cosyvoice.yml`, `ghidra-mcp.yml`, `presentation-marp.yml`, `presentation-typst.yml`).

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
    Tools[tools/ presentation, deepdive, ghidra, research] --> Docker[Docker Containers / Host Probes]
    Justfile --> Scripts
    Justfile --> Tools
```

## 3. External Integrations & Trust Boundaries

- **Host Git repository:** `agentic-lint.py` executes `git -C <root>` read-only commands (`rev-parse`, `log`, `status`, `show-ref`) to verify commits, branches, and referenced-file changes.
- **Agent client configs:** `link-skills.py` writes `.agents/skills.json` and `.claude/skills/*` symlinks inside the target workspace. `ghidra-mcp.py connect` writes `~/.gemini/config/mcp_config.json` (global) and `<workspace>/.mcp.json` or `~/.claude.json`.
- **Docker daemon & GHCR:** `presentation.py`, `deepdive.py`, and `ghidra-mcp.py` invoke `docker` to build, inspect, pull, and run containers.
  - `presentation.py` and `deepdive.py` bind-mount the host workspace read-write, pass `--user uid:gid` and `-e HOME=/tmp`, and enforce configurable subprocess timeouts (exit code `124` on expiry).
  - `ghidra-mcp.py` binds HTTP on `127.0.0.1:<port>`, mounts the host repository read-only (`/workspace/repo:ro`), mounts `.cache/ghidra` and `docs/re-exports` read-write, passes `--user uid:gid` and `-e HOME=/tmp`, and warns when overwriting a different URL in global MCP configs.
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
| Framework internal Markdown links, fences, and role schemas remain valid | Lint / CI | `agentic-lint.py --self` + `.github/workflows/ci.yml` | Enforced |

## 7. Architectural Debt & Bottlenecks

- **Additional agent clients in `link-skills.py`:** Currently automates `agy` and Claude Code; Windsurf, Cursor, and Codex CLI adapters remain manual or future work.
- **Additional programming languages:** C/C++ and TypeScript/JavaScript guides are not yet present and fall back to generic `WORKFLOW.md` / Baseline Change Review rules.
