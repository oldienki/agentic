# Architecture Proposal: Research Umbrella Workflow and Tooling
<!-- Link base: write standard relative Markdown links resolved from this file's directory (docs/proposals/done/). -->

> **Note:** This proposal follows the workflow defined in [PROPOSAL.md](../../../PROPOSAL.md).

- **Author:** Alexey Sudachan & Antigravity
- **Created:** 2027-01-02
- **Status:** implemented
- **Implemented:** 2027-01-02

## 1. Summary

Add a generic empirical research umbrella workflow (`RESEARCH.md`), thin skill (`skills/research/SKILL.md`), report template (`templates/research.md`), stdlib-only Python helper CLI (`tools/research/research.py`), and `agentic-lint.py` coverage.
This workflow supports standalone investigations and on-demand feasibility spikes triggered before creating or while validating architecture proposals, while delegating specialized environments and reverse engineering to built-in (`ghidra`, `request`) or user-provided skills.

## 2. Motivation

- The current `agentic/` lifecycle ([PROCESS.md](../../../PROCESS.md)) keeps Stages 1–3 (`SKETCH.md`, `PROPOSAL.md`, `VALIDATE.md`) strictly static. Agents cannot resolve empirical feasibility questions without ad-hoc scratch experiments that risk polluting the repository or skipping scientific controls.
- Systems and embedded engineering regularly requires empirical verification: probing framework or closed-source SDK behavior (optionally with [GHIDRA.md](../../../GHIDRA.md)), checking OS/kernel/kconfig capabilities in Docker or QEMU/KVM/`virtme-ng` environments (including external benches added as separate skills), simulating network topologies and impaired traffic, and running controlled algorithmic benchmarks.
- Without a canonical report schema (`docs/research/<slug>.md`), isolated scratch boundary (`project/research/<slug>/`), negative-control requirement, teardown checklist, and basic statistics helper, experiments drift into unverified anecdotes, leaked containers/VMs, or miscomputed benchmark percentiles.

## 3. Current Architecture

- Core workflows live in top-level Markdown files under `agentic/` and are routed from [AGENTS.md](../../../AGENTS.md) and linked from [PROCESS.md](../../../PROCESS.md), [README.md](../../../README.md), and [docs/HOWTO.md](../../HOWTO.md).
- Thirteen thin skill wrappers live under `skills/<name>/SKILL.md` and are registered via `scripts/link-skills.py` and checked against `AGENTS.md` by `SelfLinter.check_skills()` in [scripts/agentic-lint.py](../../../scripts/agentic-lint.py).
- Document templates live in `templates/` (`plan.md`, `proposal.md`, `sketch.md`) and are parity-checked against linter constants by `SelfLinter.check_templates()`.
- Host CLIs under `scripts/` and `tools/` use Python 3.11+ standard library only (per [docs/NOTES.md](../../NOTES.md)) and run their `unittest` suites via [Justfile](../../../Justfile) (`just -f Justfile test`) and [.github/workflows/ci.yml](../../../.github/workflows/ci.yml).
- `docs/HOWTO.md` currently states "twelve thin skills" (line 104), which predates `slidecast` and will also need updating when `research` is added.

```mermaid
flowchart TD
    Router[AGENTS.md] --> Process[PROCESS.md Static Stages 1-3]
    Router --> Skills[skills/*/SKILL.md]
    Skills --> Ghidra[GHIDRA.md]
    Skills --> Request[REQUEST.md]
    Lint[scripts/agentic-lint.py] --> Checks[doc-links, proposals, validation, plans, sketches, architecture, upstream]
    Lint --> Self[SelfLinter: fences, links, skills, reviews, templates]
```

## 4. Proposed Changes

### 4.1 Research Umbrella Workflow (`RESEARCH.md`), Template (`templates/research.md`), and Thin Skill (`skills/research/SKILL.md`)

- **Create `RESEARCH.md`:** Define a 6-phase empirical investigation workflow (Phases 0–5) following [STYLE.md](../../../STYLE.md):
  - **Artifact boundaries:** Local throwaway harnesses, scripts, captures, and raw data live under `project/research/<slug>/` (untracked); durable reports live under `docs/research/<slug>.md` (tracked, never linking to `docs/proposals/`). Research never mutates repository production source files.
  - **Five Research Classes:** `framework-probe`, `os-capability`, `network-sim`, `perf-bench`, `feasibility-spike`. Each class defines required validity checks (for example, version/SHA256 pinning, kconfig vs. seccomp separation, interface/qdisc counter checks, warmup + release builds + dispersion metrics).
  - **Isolation ladder:** Choose the lowest-friction faithful environment: host userspace → Linux `netns` / Docker → lightweight VM (`virtme-ng` / QEMU+KVM / external bench) → static RE (`ghidra`) plus dynamic harness.
  - **Umbrella skill discovery and companion-skill contract:** In Phase 1, inspect `docs/NOTES.md` (optional `## Research Backends` section) and available skills in the session. Delegate static closed-source analysis to `ghidra`, upstream defect/API filing to `request`, and domain environments to external skills without hardcoding any external tool inside `agentic/`. Document the 4-part companion-skill contract (readiness check, target execution, artifact retrieval, teardown).
  - **Phases 0–5:**
    - Phase 0: Intake, falsifiable hypothesis, research class, cache check (`docs/research/`, `docs/re-notes/`, `docs/NOTES.md`), and budget.
    - Phase 1: Capability probe (`research.py env`), isolation selection, and skill dispatch (confirm before privileged operations or heavy downloads/builds).
    - Phase 2: Experiment design, pinned variables, mandatory negative/sanity control, and reproducibility contract.
    - Phase 3: Isolated execution in `project/research/<slug>/`, raw artifact capture, class-specific validity checks, and 2-attempt circuit breaker (per environment failure or dead-end hypothesis).
    - Phase 4: Report synthesis into `docs/research/<slug>.md` with explicit verdict (`feasible` | `infeasible` | `conditional` | `inconclusive`), `research.py stats` for numeric series, and handoffs (`PROPOSAL.md`, `VALIDATE.md`, `REQUEST.md`, `docs/NOTES.md`).
    - Phase 5: Deterministic teardown (`research.py cleanup <slug>` + verification of zero leaked containers, VMs, namespaces, or background generators) and explicit user confirmation before committing or promoting scratch harnesses.
- **Create `templates/research.md`:** Define the canonical report skeleton with header fields (`Author`, `Date`, `Status`, `Class`, `Verdict`, `Environment`) and numbered sections (`Question and Hypothesis`, `Environment and Versions`, `Methodology and Controls`, `Evidence and Measurements`, `Verdict and Constraints`, `Reproduction`, `Next Steps and Handoffs`).
- **Create `skills/research/SKILL.md`:** Add a thin ~12–15 line skill wrapper matching `skills/ghidra/SKILL.md` and `skills/request/SKILL.md`.

### 4.2 Process and Documentation Integration

- **`AGENTS.md`:** Register `research` (`RESEARCH.md`, `agentic/skills/research/SKILL.md`) in the Routing & Skills table and add `docs/research/<slug>.md` to the Project Documents table.
- **`PROCESS.md`:** Document `/research` as an on-demand empirical branch callable standalone or from Stages 1–3 (`SKETCH.md`, `PROPOSAL.md`, `VALIDATE.md`) when static inspection cannot resolve technical feasibility. Add `docs/research/<slug>.md` and `project/research/<slug>/` to the Artifact Map and Entry Points table.
- **`PROPOSAL.md`:** Update Phase 1.3 to distinguish discoverable codebase facts, user-decision blocking questions, and empirical unknowns that should be resolved via `RESEARCH.md` before locking proposal terms.
- **`VALIDATE.md`:** Update Phase 2 (Feasibility of technical steps) so unverified runtime/OS/framework assumptions are recorded as empirical gaps (using existing `critical` or `warning` severity) with a recommendation to run `RESEARCH.md` rather than guessing.
- **`README.md` and `docs/HOWTO.md`:** Add `RESEARCH.md` to workflow tables, `tools/research/research.py` to tools tables, `/research` to supporting workflows, and replace hardcoded skill counts in `docs/HOWTO.md` with accurate wording.

### 4.3 Stdlib Research Helper CLI (`tools/research/research.py`)

Implement a zero-dependency Python 3.11+ CLI under `tools/research/research.py` (with unit tests in `tools/research/tests/test_research.py`) providing four subcommands:

- **`env [--format md|json] [--root DIR]`:** Probes host OS, kernel release (`uname`), CPU count, `/dev/kvm` access, `docker`/`podman`, `unshare`, `qemu-system-*`, `vng`, network/bench utilities (`ip`, `tc`, `nft`, `iperf3`, `tcpdump`, `tshark`, `hyperfine`, `perf`), compilers (`rustc`, `cargo`, `gcc`, `clang`, `go`, `python3`), and discovered skill directories (`.agents/skills.json`, `.claude/skills/`, `agentic/skills/`, `skills/`). Uses bounded subprocess timeouts (`<= 5s`) and never executes `shell=True`.
- **`init <slug> --class <class> [--root DIR] [--author NAME] [--env SUMMARY] [--force]`:** Validates `<slug>` (`^[a-z0-9][a-z0-9_-]{0,47}$`), enforces path containment inside `<root>`, creates `project/research/<slug>/` (`repro.sh`, `artifacts/`, `manifest.json`), and writes a draft `docs/research/<slug>.md` rendered from `templates/research.md` with today's ISO date, selected class, `Status: active`, `Verdict: pending`, `Author` (from `--author`, else `git config user.name`, else `agent`), and `Environment` (from `--env`, else host `<sysname> <release> (<machine>)`). Refuses to overwrite existing files unless `--force` is set.
- **`stats <path> [--column NAME] [--compare BASELINE] [--format md|json]`:** Reads numeric samples from CSV (header column or single column) or JSON (array of numbers or array of objects with `--column`), rejects empty or non-finite values (`NaN`/`inf`), and computes `n`, `min`, `median`, `mean`, `p95`, `p99`, `max`, `stdev`, `mad`, and `cv_pct` (warning when `cv_pct > 10%` or `n < 5`). When `--compare` is given, computes baseline-vs-candidate speedup ratio and median delta percentage.
- **`cleanup <slug> [--root DIR] [--dry-run]`:** Safely removes only resources explicitly bound to `<slug>`:
  1. Docker containers matching `--filter label=agentic.research=<slug>` (only if `docker` is present).
  2. Processes listed in `project/research/<slug>/.pids` (validates integer PIDs, sends `SIGTERM` with short wait, never touches PID `<= 1`).
  3. Linux network namespaces prefixed `res_<slug>_` (only if `ip` is present and matching namespaces exist).
  Prints planned actions under `--dry-run` without side effects.

### 4.4 Linter, Task Runner, and CI Integration

- **`scripts/agentic-lint.py`:**
  - Add `"research"` to `CHECKS`.
  - Add constants `RESEARCH_SECTIONS`, `RESEARCH_STATES` (`active`, `concluded`, `superseded`), `RESEARCH_CLASSES` (`framework-probe`, `os-capability`, `network-sim`, `perf-bench`, `feasibility-spike`), and `RESEARCH_VERDICTS` (`feasible`, `infeasible`, `conditional`, `inconclusive`).
  - Add `Linter.check_research()` checking every `docs/research/*.md` for required header fields (`Author`, `Date`, `Status`, `Class`, `Verdict`, `Environment`), ISO `Date`, valid enum values (allowing `Verdict: pending` only while `Status: active`), lowercase slug filenames (`^[a-z0-9][a-z0-9_-]+\.md$`), unresolved `<...>` placeholders, and missing sections.
  - Add `"research.md"` to `SelfLinter.check_templates()` (checking both `RESEARCH_SECTIONS` and `RESEARCH_FIELDS`) so `templates/research.md` stays locked to the linter constants.
- **`Justfile` and `.github/workflows/ci.yml`:** Add `test-research` recipe (`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/research/tests -v`), include it in `test`, and add the matching step to CI.

```mermaid
flowchart LR
    Skill[skills/research/SKILL.md] --> Guide[RESEARCH.md Phases 0-5]
    Guide --> CLI[tools/research/research.py]
    Guide --> Builtin[ghidra / request skills]
    Guide --> Ext[External Bench Skills via NOTES.md]
    CLI --> Scratch[project/research/slug/]
    CLI --> Report[docs/research/slug.md]
    Lint[agentic-lint.py] --> Report
    Lint --> Tpl[templates/research.md]
```

## 5. Trade-offs

### Benefits
- Closes the empirical gap in Stages 1–3 without allowing unreviewed edits to production code during exploratory spikes.
- Keeps `agentic/` generic: domain benches (such as OpenWrt cross-compile and `virtme-ng` setups) plug in as independent skills rather than bloating `agentic/`.
- Eliminates agent arithmetic errors on benchmark distributions via deterministic stdlib `stats` calculations.
- Reduces host pollution via explicit scratch isolation (`project/research/<slug>/`) and labeled resource teardown (`cleanup`).

### Costs and Risks
- **Stdlib-only statistics limit:** Without `scipy`/`numpy`, `stats` reports descriptive quantiles, dispersion (stdev, MAD, CV%), and speedup ratios rather than Mann-Whitney U p-values. Mitigation: emit explicit low-sample (`n < 5`) and high-noise (`cv_pct > 10%`) warnings so agents flag noisy runs instead of over-claiming.
- **Unsafe cleanup risk:** Automated process or container termination could harm unrelated host workloads if matching were broad. Mitigation: restrict cleanup strictly to exact `agentic.research=<slug>` Docker labels, `res_<slug>_` netns prefixes, and PIDs recorded inside `project/research/<slug>/.pids`, with `--dry-run` support.
- **Skill name overlap:** Some agent clients expose a built-in read-only subagent named `research`. Mitigation: slash-command skills live in the skill namespace (`skills/research/SKILL.md`), and the skill description explicitly targets empirical investigations and spikes.

### Alternatives Considered
- **Bundle a Dockerized `netlab` image in this proposal:** Rejected for v1 to keep scope cohesive and avoid adding another GHCR image pipeline before real usage validates the exact package set; can be added as a follow-up proposal.
- **Add a new `needs-research` severity in `VALIDATE.md`:** Rejected to preserve the existing three-tier severity model (`critical`, `warning`, `note`) and avoid breaking `Validation Record` conventions.
- **Skip `tools/research/research.py` and keep prose only:** Rejected because host probing, report scaffolding, percentile calculation, and labeled teardown are error-prone when hand-written on every investigation.

## 6. Implementation Plan

Execute this plan under [WORKFLOW.md](../../../WORKFLOW.md) using the Standard change plan tier (local file `project/PLAN_research_umbrella_workflow.md`).

### Phase 1 — Workflow Guide, Template, and Thin Skill
- **Goal:** Create the canonical research workflow, report template, and thin skill adapter.
- **Files to touch:**
  - `RESEARCH.md` (create)
  - `templates/research.md` (create)
  - `skills/research/SKILL.md` (create)
- **Approach:**
  - Author `RESEARCH.md` following `STYLE.md` (active voice, clear phases, Mermaid `flowchart` only, zero `C4*`, file-relative links). Cover the 5 classes, isolation ladder, skill discovery and companion-skill contract, Phases 0–5, circuit breaker, and completion criteria.
  - Author `templates/research.md` with exact header keys and section names matching the planned linter constants (`Author`, `Date`, `Status`, `Class`, `Verdict`, `Environment`; 7 numbered sections).
  - Author `skills/research/SKILL.md` with YAML frontmatter (`name: research`, folded `description: >-`) and a concise 2-sentence body linking `../../RESEARCH.md`, `../../STYLE.md`, and `../../tools/research/research.py`.
- **Tips and hints:** Keep relative links inside `templates/research.md` resolved from `docs/research/` (for example, `../../agentic/RESEARCH.md`, matching `templates/proposal.md`). Keep fenced code blocks balanced.
- **References:** `GHIDRA.md`, `REQUEST.md`, `templates/proposal.md`, `skills/ghidra/SKILL.md`, `skills/request/SKILL.md`.

### Phase 2 — Process and Documentation Integration
- **Goal:** Wire `/research` into the router, lifecycle process, proposal/validation workflows, and user-facing overview docs.
- **Files to touch:**
  - `AGENTS.md` (modify)
  - `PROCESS.md` (modify)
  - `PROPOSAL.md` (modify)
  - `VALIDATE.md` (modify)
  - `README.md` (modify)
  - `docs/HOWTO.md` (modify)
- **Approach:**
  - Add `/research` rows to `AGENTS.md` (Routing & Skills and Project Documents) and `README.md` (Workflows and Tools).
  - Add the on-demand empirical research branch, Entry Points row, and Artifact Map rows to `PROCESS.md`.
  - Add empirical-unknown guidance to `PROPOSAL.md` Phase 1.3 and `VALIDATE.md` Phase 2 without altering `VALIDATE.md` severity levels.
  - Update `docs/HOWTO.md` (replace stale "twelve thin skills" wording and add `/research` under Supporting Workflows and Further Reading).
- **Tips and hints:** Run `python3 scripts/agentic-lint.py check --self --strict` right after Phase 2 to verify skill registration in `AGENTS.md` and every internal relative link.
- **References:** `AGENTS.md`, `PROCESS.md`, `PROPOSAL.md`, `VALIDATE.md`, `README.md`, `docs/HOWTO.md`.

### Phase 3 — Stdlib CLI (`tools/research/research.py`) and Unit Tests
- **Goal:** Implement the zero-dependency host CLI and full unit test suite.
- **Files to touch:**
  - `tools/research/research.py` (create)
  - `tools/research/tests/test_research.py` (create)
- **Approach:**
  - Structure `research.py` cleanly per `lang/python/PYTHON_ARCHITECT.md`: `from __future__ import annotations`, frozen dataclasses for probe/stats/cleanup results, domain exceptions separated from CLI-edge `main()` exit codes (`0`, `1`, `2`), injectable subprocess/probe runner for deterministic testing, no import-time side effects.
  - Implement `env`, `init`, `stats`, and `cleanup` subcommands with strict slug validation, path containment (`Path.resolve().relative_to(root)`), `shell=False` subprocess calls with bounded timeouts, and JSON/Markdown formatters.
  - Write unit tests in `tools/research/tests/test_research.py` covering the Testing Triad (happy path, edge cases, negative cases) with temporary directories and faked probes/subprocesses (no live Docker or `ip netns` required).
- **Tips and hints:** Ensure `init` locates `templates/research.md` relative to `Path(__file__).resolve().parents[2] / "templates" / "research.md"` so it works regardless of current working directory. Ensure `stats` handles linear interpolation for p95/p99 consistently and handles single-sample edge cases (`n == 1`, `stdev == 0.0`) without `StatisticsError`.
- **References:** `docs/NOTES.md`, `lang/python/PYTHON_ARCHITECT.md`, `scripts/agentic-lint.py`, `tools/ghidra/tests/test_ghidra_mcp.py`.

### Phase 4 — Linter Expansion, Justfile, and CI
- **Goal:** Enforce `docs/research/*.md` and `templates/research.md` schemas in `agentic-lint.py` and run `test-research` in `Justfile` and CI.
- **Files to touch:**
  - `scripts/agentic-lint.py` (modify)
  - `scripts/tests/test_agentic_lint.py` (modify)
  - `Justfile` (modify)
  - `.github/workflows/ci.yml` (modify)
- **Approach:**
  - Extend `CHECKS`, add `RESEARCH_SECTIONS`, `RESEARCH_STATES`, `RESEARCH_CLASSES`, `RESEARCH_VERDICTS`, implement `Linter.check_research()`, and register `research.md` in `SelfLinter.check_templates()`.
  - Allow `Verdict: pending` when `Status: active`, and require a terminal verdict (`feasible`, `infeasible`, `conditional`, `inconclusive`) when `Status` is `concluded` or `superseded`.
  - Add Triad unit tests in `scripts/tests/test_agentic_lint.py` covering valid research reports, active/pending reports, invalid enum values, missing fields/sections, placeholders, and template parity.
  - Add `test-research` to `Justfile` (and include in `test`) and add the unit test step to `.github/workflows/ci.yml`.
- **Tips and hints:** Verify `docs/research/*.md` is already scanned by `Linter.check_doc_links()` (it scans all `docs/**/*.md` outside `docs/proposals/`), and add a test confirming a proposal link inside `docs/research/demo.md` fails `doc-links`.
- **References:** `scripts/agentic-lint.py` (`check_upstream`, `check_templates`), `scripts/tests/test_agentic_lint.py`, `Justfile`, `.github/workflows/ci.yml`.

## 7. Implementation Guidance

- **Approach rationale:** `RESEARCH.md` separates universal empirical rigor from tool-specific execution so any domain skill (like an OpenWrt `virtme-ng` bench or Ghidra MCP) plugs in cleanly without duplicating workflow boilerplate. Putting lightweight host-probing, scaffolding, statistics, and scoped cleanup into a stdlib CLI eliminates the most error-prone repetitive tasks while keeping zero host dependency overhead.
- **Prerequisites:**
  - Read `docs/NOTES.md` for `agentic/` self-hosting verification commands (`just -f Justfile test`, `just -f Justfile lint-self`, `python3 scripts/agentic-lint.py check --root . --strict`) and stdlib-only rules.
  - Read `lang/python/PYTHON_ARCHITECT.md` for Python CLI layering, subprocess safety, path containment, and typing rules.
  - Read `STYLE.md` for Hard Rules and prose style.
- **Tips and hints:**
  - Never commit unrelated local changes present in the `agentic/` worktree (stage only task files with explicit `git add <file>`).
  - Run `agentic/` git commands with `-C agentic` (or inside `agentic/`) because `agentic/` is a nested Git repository.
  - When `init` generates a draft `docs/research/<slug>.md`, set `Status: active` and `Verdict: pending` and avoid leaving `<...>` placeholders in header fields that `init` fills so the draft starts cleanly or clearly flags remaining unfilled fields.
- **Reference material:**
  - [docs/NOTES.md](../../NOTES.md) — Python stdlib rule, English convention, verification gates.
  - [lang/python/PYTHON_ARCHITECT.md](../../../lang/python/PYTHON_ARCHITECT.md) — CLI design, subprocess and path-safety invariants.
  - [GHIDRA.md](../../../GHIDRA.md) and [REQUEST.md](../../../REQUEST.md) — Reference structure for specialized workflows and report templates.
  - [scripts/agentic-lint.py](../../../scripts/agentic-lint.py) — Existing `check_upstream()` and `SelfLinter` patterns to mirror.

## 8. Testing Strategy

- **Unit tests (`tools/research/tests/test_research.py`):**
  - `env`: faked host binaries/probes (`kvm` present vs missing, `docker` present vs missing, skill discovery across `.agents/skills.json` and `.claude/skills/`), JSON and Markdown output formatting, subprocess timeout handling.
  - `init`: valid slug scaffolding (`project/research/<slug>/` + `docs/research/<slug>.md`), overwrite refusal without `--force`, overwrite with `--force`, invalid slug / path-traversal rejection (`../escape`, empty, uppercase), invalid class rejection.
  - `stats`: CSV and JSON input parsing, explicit `--column`, single-sample edge case (`n == 1`), low-sample and high-CV warnings, `--compare` baseline speedup calculation, negative cases (empty file, missing column, `NaN`/`inf`, malformed JSON/CSV).
  - `cleanup`: `--dry-run` reports planned Docker/PID/netns actions without executing, actual cleanup sends `SIGTERM` only to valid PIDs in `.pids` (rejecting `<= 1` or non-numeric lines), removes only `agentic.research=<slug>` containers and `res_<slug>_` netns, gracefully skips missing `docker`/`ip` binaries.
- **Unit tests (`scripts/tests/test_agentic_lint.py`):**
  - Valid `concluded` research report passes cleanly; `active` report with `Verdict: pending` passes; `concluded` report with `Verdict: pending` fails; invalid `Status`, `Class`, `Verdict`, bad `Date`, missing fields/sections, and `<placeholder>` values fail; `doc-links` rejects a proposal link inside `docs/research/<slug>.md`.
  - `TestTemplatesMatchLinter` includes `test_research_template` verifying `RESEARCH_SECTIONS` and `RESEARCH_FIELDS`, and passes with `templates/research.md` registered in `SelfLinter.check_templates()`.
- **Invariant checks:**
  - `just -f Justfile test` runs all five unit test suites (`scripts`, `presentation`, `deepdive`, `ghidra`, `research`) with Python 3.11+ stdlib only and zero Docker requirement.
  - `just -f Justfile lint-self` exits `0` with zero errors and zero warnings.
  - `python3 scripts/agentic-lint.py check --root . --strict` exits `0` with zero errors and zero warnings.

## 9. Open Questions

None.

## Validation Record

- **Validated:** 2027-01-02 @ `7dfa7cb` (body `sha256:21248158abd1`)
- **Findings:** 0 critical, 1 warning, 1 note — all resolved
  - `warning` (#1): `init` draft reports could trigger `agentic-lint.py` placeholder warnings if `Author` and `Environment` defaults were unspecified; amended Section 4.3 to define deterministic defaults (`--author`/`git config user.name`/`agent` and `--env`/host `uname`) so fresh drafts pass `--strict`.
  - `note` (#2): Specified `RESEARCH_FIELDS` template-parity check in `SelfLinter.check_templates()`, lowercase slug filename check in `check_research()`, and explicit `test_research_template` in `TestTemplatesMatchLinter`.
