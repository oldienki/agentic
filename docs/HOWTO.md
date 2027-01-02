# How to Use the Agentic Development Process

The `agentic/` framework turns ad-hoc AI coding sessions into a repeatable engineering workflow. Instead of handing an AI agent a vague prompt and hoping the resulting diff compiles, fits the architecture, and passes review, the framework splits work into clear stages—from rough exploration to validated specifications, incremental implementation, multi-pass code review, and living documentation.

This guide explains the problem the framework solves, how the process works in principle, how to set it up and use it day to day, and the trade-offs to keep in mind.

---

## Why a Structured Process Matters

AI coding agents are fast at generating code, yet unstructured sessions tend to fail in predictable ways:

- **Premature coding:** Agents jump straight into editing files before aligning on scope, constraints, or how the change interacts with existing modules.
- **The fresh-context problem:** Long tasks hit context limits or span multiple sessions. Without a durable record of decisions, completed steps, and baseline failures, a resumed session repeats work or contradicts earlier choices.
- **Infinite fix loops:** When a build or test fails, an agent left to itself will often thrash through speculative patches—or quietly weaken tests and suppress linter warnings—instead of stopping to ask for help.
- **Shallow self-review:** Asking an agent to "review its own diff" in one pass rarely catches subtle concurrency, security, or boundary defects, because the model carries confirmation bias from having just written the code.
- **Documentation drift:** Architecture diagrams, engineering rules, and design plans fall out of sync with the codebase unless updating them is built into the exit gate of the work.

The agentic process addresses these failure modes with three core ideas: **progressive commitment** (explore cheaply before locking down code), **externalized state** (write plans, specs, and review findings to disk so any session can pick them up), and **hard guardrails** (verification gates, circuit breakers, and automated document linting).

---

## How the Process Works in Principle

At the heart of the framework is a four-stage lifecycle, followed by a short documentation sync:

```mermaid
flowchart LR
    Idea["User Idea"] --> S1["1. Sketch<br/>(Vision & Roadmap)"]
    S1 --> S2["2. Proposal<br/>(Concrete Slice)"]
    S2 --> S3["3. Validation<br/>(Check vs. Code)"]
    S3 -->|Amendments| S2
    S3 -->|Clean| S4["4. Implementation<br/>(Plan, Build, Review)"]
    S4 --> Sync["Sync Docs<br/>(Architecture & Sketch)"]
```

Each stage produces a distinct artifact with one clear job:

1. **Design Sketch (`docs/SKETCH.md` or `docs/sketches/<name>.md`)** — *Where are we heading?*
   You and the agent discuss a broad vision, core principles, non-goals, and high-level trade-offs, then break the vision into an ordered roadmap of candidate slices. Sketches stay deliberately high-level and are never executed directly.
2. **Architecture Proposal (`docs/proposals/<name>.md`)** — *What exactly are we building next?*
   You pick one cohesive slice from the sketch (or start here directly for a standalone change). The agent inspects the codebase and language architecture guide, resolves blocking questions, and writes a self-contained specification: affected files, design decisions, trade-offs, guidance for a future implementer, and a testing strategy.
3. **Proposal Validation (`VALIDATE.md`)** — *Does this plan survive contact with the live codebase?*
   Before a single line of code is written, the agent audits the proposal against actual files, callers, other active proposals, and project rules. It flags factual discrepancies, internal contradictions, and high-risk pitfalls, amends the proposal with your approval, and stamps a **Validation Record** containing the Git commit hash and a SHA256 fingerprint of the proposal body.
4. **Implementation, Review & Finalization (`WORKFLOW.md`)** — *Build, verify, review, and clean up.*
   The agent creates a local, untracked execution plan in `project/PLAN_<name>.md`, executes tasks one by one with automated tests and atomic commits, runs a structured multi-pass code review across the entire plan diff, runs a full workspace Final gate, and archives both the plan (`project/DONE_<name>.md`) and the proposal (`docs/proposals/done/<yymmdd>_<name>.md`).
5. **Post-Implementation Sync** — *Keep ground truth accurate.*
   After archiving, the agent incrementally updates `docs/ARCHITECTURE.md` to reflect what changed and marks the completed slice in the sketch roadmap with its implementing commit hashes.

### Right-Sized Rigor: Entry Points and Change Tiers

You do not run all four stages for every small edit. The framework scales rigor to match the size and risk of the change:

| What you are doing | Where to start | What runs |
| :--- | :--- | :--- |
| New subsystem or multi-phase feature | Stage 1 (`sketch`) | Full `1 → 2 → 3 → 4` lifecycle |
| Next slice from an existing sketch, or small architectural change | Stage 2 (`proposal`) | `2 → 3 → 4` |
| Existing proposal before coding (or after newer commits landed) | Stage 3 (`validate`) | `3 → 4` |
| Small bug fix or local refactor (no architectural change) | Stage 4 (`implement`) | **Minor** (1 file, ≤50 lines, reduced plan) or **Standard** plan |
| Typo, comment/doc tweak, or ≤10-line fix in one source file | **Trivial Path** (`implement`) | Discuss & confirm → regression test (for code fixes) → Fast gate → single commit |
| Standalone PR or branch audit | Code review (`review`) | Three-stage role-based review only |

Size alone does not determine risk. A **Risk Override** automatically promotes any change touching security/auth, public APIs, database schemas or migrations, concurrency/shared state, or deployment infrastructure to a **Standard** plan with stricter verification, even if it is only a few lines in a single file.

### Separating Generic Rules from Project Rules

A deliberate design split keeps `agentic/` reusable across repositories:

- **`agentic/`** holds generic workflows, templates, language guides (Rust, F#, Python, Go, Bash/POSIX `sh`), skills, and tooling. You do not edit `agentic/` to encode project quirks.
- **`docs/NOTES.md`** lives in your host repository and overrides generic defaults—custom test or build commands, technology splits, archive policies, and durable engineering rules.
- **`docs/TESTING_NOTES.md`** documents your test tiers, runners, required environments, and timing expectations so agents run real suites instead of inventing ad-hoc harnesses.
- **`docs/ARCHITECTURE.md`** captures the verified current state of the codebase, kept fresh via `REARCHITECT.md`.

---

## Setting Up `agentic/` in a Repository

You can place `agentic/` at the root of any project as a nested Git clone, a Git submodule, or a copied directory. Host scripts require only `git`, `python3` (3.11+), and `just`; Docker is needed only if you use the optional presentation, Deep Dive, or Ghidra tools.

Bootstrap the repository in one idempotent command:

```bash
just -f agentic/Justfile bootstrap --init-notes
```

This single command wires up the whole integration:

1. Symlinks `AGENTS.md` in the repository root to `agentic/AGENTS.md` (the master router that agents read first).
2. Registers all thin skills from `agentic/skills/` into `.claude/skills/` and `.agents/skills.json`, pruning any stale links left over from upgrades.
3. Creates the local `project/` directory and warns you if Git does not ignore it (add `project/` to `~/.config/git/ignore` or `.git/info/exclude` so local plans and review logs never end up in commits).
4. Creates a starter `docs/NOTES.md` when `--init-notes` is passed and the file does not already exist.

> **Tip for existing repositories:** Before your first proposal or feature, run the `re-architect` workflow to generate `docs/ARCHITECTURE.md`, and fill in `docs/NOTES.md` and `docs/TESTING_NOTES.md`. Giving the agent accurate project context up front pays for itself on every subsequent task.

---

## Using the Process Day to Day

Once bootstrapped, you drive the process either by invoking a skill (for example `/sketch`, `/proposal`, `/validate`, `/implement`, `/review`, `/re-architect`, `/article`) or by describing your intent in plain language—`AGENTS.md` routes requests to the right workflow automatically.

### Walking Through a Typical Feature

**1. Shape the idea (`/sketch`)**
Describe the goal and constraints. The agent reads your existing `docs/ARCHITECTURE.md` and `docs/NOTES.md` before asking questions, discusses trade-offs and non-goals with you, and proposes a phased roadmap. Only after you agree on direction does it write and commit `docs/SKETCH.md` (or `docs/sketches/<name>.md`).

**2. Specify one slice (`/proposal`)**
Ask to turn a specific roadmap slice into a proposal. The agent checks the codebase and the matching language architecture guide (`lang/<lang>/<LANG>_ARCHITECT.md`) to answer discoverable questions on its own, asks you only the blocking questions, iterates on the terms until you approve, and commits `docs/proposals/<name>.md`.

**3. Validate before coding (`/validate`)**
Run validation on the proposal. The agent verifies every referenced path, symbol, caller, and invariant against live code, checks for collisions with other active proposals or in-flight plans, and hunts for hidden pitfalls (migration gaps, concurrency hazards, silent breakage). After resolving findings with you, it computes the proposal's body fingerprint and commits the `Validation Record`.

**4. Implement with guardrails (`/implement`)**
When you kick off implementation, expect a disciplined rhythm:

- **Preflight & Triage (Phases 0–1):** The agent verifies a clean understanding of your branch, base commit, pre-existing worktree changes, and baseline test status. If you already have an `active` plan on the current branch, it resumes from the last incomplete task instead of starting over. If the linked proposal's fingerprint or referenced files changed since validation, it warns you to re-validate first.
- **Single Local Plan (Phase 2):** The agent writes `project/PLAN_<name>.md` with fixed task specifications, acceptance criteria, and test plans. Only one plan may be `active` per branch at a time.
- **Task Loop (Phases 3–4):** For each task, the agent implements the change, writes tests covering the **Testing Triad** (Happy Path, Edge Cases, Negative Cases), updates the task's Execution Log inline, runs the appropriate **Verification Gate**, and makes a task-scoped atomic Git commit:
  - *Fast gate:* Formatter, tests, and linter for the affected package.
  - *Dependency gate:* Fast gate plus downstream/cross-package build and test checks (required whenever a task touches shared APIs, manifests, language boundaries, or a High-Risk Category).
  - *Final gate:* Full workspace checks plus explicit verification of every acceptance criterion.
- **Multi-Pass Change Review (Phase 5):** Once all tasks finish, the agent reviews the entire `<base_commit>..HEAD` diff. For supported languages (Rust, F#, Python, Go, Bash), it executes a three-stage role-based review (`REVIEW_PLAN.md` → `INTERMEDIATE_REVIEW.md` → `FINAL_REVIEW.md`), inspecting each code region through dedicated specialist roles—such as Concurrency, Unsafe Soundness, Process & Shell Safety, or Systems Architect. For large diffs, you can approve **parallel role agents** (`REVIEW_AGENTS.md`) so each role runs in a fresh, unbiased sub-agent context. Findings are resolved in a **Shortened Fix-Validation Cycle** that runs targeted checks and scoped re-review instead of starting over.
- **Final Gate & Archive (Phase 6):** After review reaches `APPROVE`, the agent runs the Final gate at `HEAD`, records completion evidence, moves the proposal to `docs/proposals/done/<yymmdd>_<name>.md`, updates the sketch roadmap, and renames `project/PLAN_<name>.md` to `project/DONE_<name>.md`.

### Handling Quick Fixes Without Ceremony

For a typo, a documentation tweak, or a localized bug fix of at most 10 lines in one source file (with no High-Risk Category), ask the agent to handle it as a **Trivial change**. It will skip `project/PLAN_*.md`, present the exact files, root cause, regression test, and commit message for your confirmation first, verify the Fast gate, and land a single clean commit. If the fix unexpectedly grows beyond 10 lines or touches a second source file, the agent stops and asks before escalating to a Minor or Standard plan.

### Checking Process Health

Run the built-in linter whenever you want to verify document hygiene or before planning a new slice:

```bash
# Check plans, proposals, sketches, validation freshness, and doc links in your project
just -f agentic/Justfile lint-docs

# Add --format json for CI or scripts, or --only validation,plans for a targeted check
python3 agentic/scripts/agentic-lint.py check --only validation,plans
```

If you modify `agentic/` itself, run `just -f agentic/Justfile test` and `just -f agentic/Justfile lint-self` from inside the `agentic/` directory.

### Supporting Workflows Beyond Coding

The same skill-and-workflow pattern covers adjacent engineering work:

- **Architecture & docs:** `/re-architect` (`docs/ARCHITECTURE.md`), `/article` (human-facing guides like this one), `/revision` (release/version history from Git commits or tags), and `/request` (minimal reproductions and upstream bug/feature reports).
- **Empirical research & spikes:** `/research` (`RESEARCH.md`) runs isolated framework/SDK probes (composing with `/ghidra`), OS/kernel checks in Docker/QEMU/KVM or external target benches, network and traffic simulations, and controlled benchmarks—standalone or before locking/validating a proposal.
- **Standalone reviews:** `/review` runs the three-stage role-based review on any branch, commit range, or diff outside of an active plan.
- **Containerized tools:** `/presentation` (Marp + Mermaid decks to PDF/HTML/PPTX), `/deepdive` (two-host technical audio and narrated slide videos using local ONNX TTS), and `/ghidra` (headless Ghidra MCP server for inspecting closed-source binaries or SDKs).

---

## Key Challenges and Trade-offs

Using a structured process involves real trade-offs. Understanding them makes it easier to know when to lean into the rules and when to pick a lighter entry point.

- **Up-front ceremony vs. rework cost:** Writing a sketch, a proposal, and a validation record takes longer before the first line of code appears. On trivial edits that cost is wasted—which is why the Trivial Path and Minor tier exist. On multi-module or high-risk changes, catching a broken assumption during Validation is far cheaper than untangling ten commits later.
- **Proposal staleness in concurrent work:** Because multiple sketches and active proposals can coexist in `docs/proposals/`, a validated proposal can quietly drift as other changes land on the branch. The framework mitigates this with body SHA256 fingerprints and Git history checks over referenced paths (`agentic-lint.py check --only validation`), trading occasional re-validation passes for protection against stale specs.
- **Untracked local plans vs. tracked documentation:** Keeping `project/` out of Git prevents noisy work-in-progress plan updates and intermediate review logs from polluting commit history, and lets separate Git worktrees run independent plans cleanly. The flip side is that `project/PLAN_*.md` is not shared across teammates—any durable architectural decision must graduate into `docs/ARCHITECTURE.md`, `docs/NOTES.md`, or commit messages.
- **No proposal links in permanent docs:** Proposals are temporary—archiving renames them into `docs/proposals/done/<yymmdd>_<name>.md`, and some projects exclude `done/` from Git altogether. Documents under `docs/` and `README.md` are therefore forbidden from linking to `docs/proposals/` (enforced by `agentic-lint.py`). Instead, permanent docs state facts directly and cite short implementing commit hashes, which takes slightly more care when writing docs but eliminates dead references permanently.
- **Review depth vs. token and latency cost:** Running multi-pass role reviews—and especially parallel role sub-agents (`REVIEW_AGENTS.md`)—reduces confirmation bias and catches cross-cutting issues that single-pass reviews miss, at the expense of higher token usage and longer review turns. To prevent sub-agent hallucinations from derailing implementation, the orchestrator must open the cited code and independently confirm every blocking finding before Phase 5.3 fixes begin.
- **Circuit breakers interrupt autonomy:** Stopping after **2 failed fix attempts** on a task (Phase 4.5) or **2 review-fix iterations** (Phase 5.3) intentionally pauses execution and marks the plan `blocked`. That prevents runaway token burn and test-weakening hacks, at the cost of requiring a human decision when an agent hits a genuine impasse. (Baseline, environment, dependency, and flaky-test failures are classified separately so they never consume implementation retry budget.)

---

## Further Reading & Implementation Details

- **Master router & non-negotiable rules:** [`AGENTS.md`](../AGENTS.md) — Intent routing table, document map, and universal agent rules.
- **End-to-end lifecycle & artifact map:** [`PROCESS.md`](../PROCESS.md) — Authoritative lifecycle stages, cardinality rules, and entry-point table.
- **Core stage workflows:** [`SKETCH.md`](../SKETCH.md), [`PROPOSAL.md`](../PROPOSAL.md), [`VALIDATE.md`](../VALIDATE.md), and [`WORKFLOW.md`](../WORKFLOW.md) — Exact phase procedures, change tiers, verification gates, circuit breakers, and archival rules.
- **Code review workflows:** [`REVIEW.md`](../REVIEW.md) and [`REVIEW_AGENTS.md`](../REVIEW_AGENTS.md) — Three-stage role-based review specification, escalation rules, and parallel sub-agent protocol.
- **Documentation & research workflows:** [`REARCHITECT.md`](../REARCHITECT.md), [`STYLE.md`](../STYLE.md), [`ARTICLE.md`](../ARTICLE.md), [`REVISION.md`](../REVISION.md), [`REQUEST.md`](../REQUEST.md), and [`RESEARCH.md`](../RESEARCH.md) — Rules for AI-facing specs, human articles, changelogs, upstream reports, and empirical investigations.
- **Framework architecture & setup reference:** [`README.md`](../README.md), [`ARCHITECTURE.md`](ARCHITECTURE.md), and [`Justfile`](../Justfile) — Supported languages, directory layout, tool commands, and architectural invariants.
- **Automation scripts:** [`scripts/bootstrap.py`](../scripts/bootstrap.py) and [`scripts/agentic-lint.py`](../scripts/agentic-lint.py) — Repository onboarding and automated validation/linting checks.
- **Recent framework milestones (in `agentic/` Git history):**
  - `955742e` / `d0b91b4` — Expanded host document checks, JSON output, and `--self` framework self-check mode in `agentic-lint.py`.
  - `69d3142` — Added idempotent `bootstrap.py` onboarding and `--prune` support in `link-skills.py`.
  - `5398780` / `dfe1515` — Completed full five-language parity across Rust, F#, Python, Go, and Bash/POSIX `sh`.
