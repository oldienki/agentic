<!-- _class: compact -->
<span class="badge">Execution & Review • 1 / 2</span>

# Stage 4: Autonomous Workflow & Guardrails

<div class="two-cols">
<div>

### Disk-Backed Task Loop (`WORKFLOW.md`)
- **External memory:** one `active` local `project/PLAN_*.md` per branch survives context resets
- **Testing Triad:** every code task covers **Happy Path**, **Edge Cases**, and **Negative Cases**
- **Project gates (`TESTING_NOTES.md`):** *Fast* (package) → *Dependency* (cross-module) → *Final* (workspace)
- **Atomic commits:** task-scoped staging only, checked for stray edits and secrets

</div>
<div>

### Built-In Safety Brakes

<div class="callout warn">
<strong>Circuit Breaker:</strong> After <strong>2 failed implementation fix attempts</strong>, stop, mark the plan <code>blocked</code>, log evidence, and ask the user.
</div>

- Baseline, environment, dependency, and flaky-test failures are classified separately and never waste retry budget
- Hardware or privileged test tiers always ask confirmation

</div>
</div>

<!--
Because plans live on disk in untracked project/, any fresh session resumes from the last incomplete task. Gates run the repository's real test tooling from docs/TESTING_NOTES.md, and the 2-attempt circuit breaker stops runaway fix loops cleanly.
-->

---

<!-- _class: compact -->
<span class="badge">Execution & Review • 2 / 2</span>

# Multi-Pass Role Review & Closing the Loop

```mermaid
flowchart LR
    Diff["Plan Diff<br/>base..HEAD"] --> RP["1. REVIEW_PLAN<br/>Route by Role"]
    RP --> IR["2. INTERMEDIATE<br/>JIT Role Checklists"]
    IR --> FR["3. FINAL_REVIEW<br/>Dedup & Escalate"]
    FR -->|"Critical / Warn"| Fix["Short Fix Loop<br/>Max 2 Iterations"]
    Fix --> FR
    FR -->|"APPROVE"| Arch["Final Gate<br/>Archive & Sync"]
```

- **Specialist roles per language** (Rust, Go, Python, F#, Bash): e.g. Concurrency, Unsafe, Process Safety, Architect
- **Severity escalation:** two roles flagging `WARNING` on the same region auto-escalate to `CRITICAL`
- **Parallel role agents (`REVIEW_AGENTS.md`):** optional clean-context sub-agents eliminate author bias
- **Clean closure:** Final gate on `HEAD`, archive `DONE_*.md` & `proposals/done/`, sync `ARCHITECTURE.md` & `Sketch`

<!--
Single-pass self-review misses subtle bugs. Phase 5 runs a three-stage role-based review over the full branch diff, uses a shortened targeted fix-validation cycle for findings, and finishes by updating live architecture and sketch roadmaps.
-->
