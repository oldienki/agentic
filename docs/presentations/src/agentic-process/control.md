<!-- _class: compact -->
<span class="badge">Control Points • 1 / 2</span>

# Human Control Points: Sketch & Proposal

<div class="two-cols">
<div>

### Stage 1: `Sketch` (Direction)
- Vision, principles, non-goals, rough topology
- Ordered **Phased Roadmap** of slices
- **Never executed directly** — cheap to revise

</div>
<div>

### Stage 2: `Proposal` (Contract)
- Formalizes **one slice** (`docs/proposals/<name>.md`)
- Reads live code first; asks only **blocking** items
- Locks scope, files, trade-offs, invariants, tests

</div>
</div>

<div class="callout ok">
<strong>Handoff boundary:</strong> Approving the <code>Proposal</code> is the critical human checkpoint — downstream execution runs autonomously.
</div>

<!--
Human effort has the highest leverage in Sketch and Proposal. Sketches keep big ideas flexible and sliceable, while Proposals lock down a self-contained contract so even a fresh agent session can implement the slice accurately.
-->

---

<!-- _class: compact -->
<span class="badge">Control Points • 2 / 2</span>

# Syncing with Reality: On-Demand Research

<div class="two-cols">
<div>

### Isolation Ladder (`RESEARCH.md`)
1. **Host userspace** — API probes & release-mode perf benchmarks
2. **Linux namespaces / Docker** — `veth`, `tc netem`, `nftables`, libc checks
3. **Lightweight VM / Bench** — `virtme-ng`, QEMU/KVM, kernel `kconfig`, hardware targets

</div>
<div>

### Empirical Discipline
- Throwaway harnesses stay isolated in untracked `project/research/<slug>/`
- **Negative / sanity control** runs before trusting any measurement
- Verified metrics via `research.py stats` (median, p95/p99, CV%)
- Pinned report in `docs/research/<slug>.md` with terminal verdict (`feasible`, `conditional`, `infeasible`) + clean teardown

</div>
</div>

<!--
When static code reading cannot prove OS behavior, hardware feasibility, framework edge cases, or real throughput, on-demand Research runs an isolated empirical spike so the Proposal rests on measured facts rather than model memory.
-->
