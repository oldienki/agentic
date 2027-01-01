<!-- _class: compact -->
<span class="badge">Execution • Step 1 / 2</span>

# Inside `/implement`: Gates & Guardrails

<div class="two-cols">
<div>

### Disciplined Task Loop
1. **Preflight (Phases 0–1):** check branch, baseline tests, validation freshness
2. **Local Plan (Phase 2):** one `active` `project/PLAN_*.md` per branch
3. **Execute (Phases 3–4):** code + **Testing Triad** (Happy, Edge, Negative) + atomic commit
4. **Gates:** *Fast* (package) → *Dependency* (cross-module) → *Final* (full workspace)

</div>
<div>

### Hard Guardrails
<div class="callout warn">
<strong>Circuit Breaker:</strong> Stop, mark <code>blocked</code>, and ask the user after <strong>2 failed fix attempts</strong> on a task or <strong>2 review-fix iterations</strong>.
</div>

<div class="callout ok">
<strong>Fresh-Context Recovery:</strong> Resumed sessions pick up directly from the last incomplete task in <code>project/PLAN_*.md</code>.
</div>

</div>
</div>

<!--
Local plans live in gitignored project/ so work-in-progress logs never pollute commit history while still surviving context resets. Baseline and environment failures are classified separately so they never consume the 2-retry implementation budget.
-->

---

<!-- _class: compact -->
<span class="badge">Execution • Step 2 / 2</span>

# Role-Based Review & Live Workflow

<div class="two-cols">
<div>

### Real Session Dialogue
```text
User:  /validate slidecast_pack_and_viewer
Agent: Audited live code: 3 warnings fixed,
       stamped sha256:25a8a49389c6.
User:  /implement
Agent: 4 atomic commits + Triad tests pass.
       Phase 5 role review found unsafe lang
       path & SVG handler gap -> fixed + tested.
       Archived to docs/proposals/done/.
```

</div>
<div>

### Automated Hygiene Check
```bash
$ just -f agentic/Justfile lint-docs
0 error(s), 0 warning(s)
```

- **3-stage review:** `REVIEW_PLAN` → `INTERMEDIATE` → `FINAL_REVIEW`
- **Specialist roles:** Security, Concurrency, Process Safety, Systems Architect
- Optional parallel sub-agents (`REVIEW_AGENTS.md`) remove confirmation bias

</div>
</div>

<!--
Asking one agent pass to review its own diff misses subtle boundary bugs. Multi-pass specialist roles inspect security, concurrency, and architecture separately, and agentic-lint.py enforces validation freshness and zero dead proposal links across docs.
-->
