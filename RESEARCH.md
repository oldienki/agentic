# RESEARCH.md — Empirical Research & Feasibility Umbrella Workflow

This document defines the 6-phase workflow for standalone technical investigations and on-demand empirical feasibility spikes.
Use this workflow when static codebase reading cannot prove how a framework, closed-source SDK, operating system feature, simulated network topology, or algorithm behaves in practice.

> **Note:** Research reports follow [STYLE.md](STYLE.md). Never link to `docs/proposals/` or `docs/proposals/done/` from `docs/research/`.

---

## Role in the Development Process

This workflow operates in two modes within [PROCESS.md](PROCESS.md):

- **Standalone R&D:** Evaluate a framework, probe kernel/OS behavior, simulate traffic and network layouts, or benchmark algorithms outside any active proposal.
- **On-demand empirical spike:** Resolve a technical feasibility or performance unknown before writing a proposal ([PROPOSAL.md](PROPOSAL.md), Phase 1.3), during proposal validation ([VALIDATE.md](VALIDATE.md), Phase 2), or while shaping a design sketch ([SKETCH.md](SKETCH.md)).

### Artifact Boundaries

Keep throwaway experiment code strictly separated from version-controlled knowledge:

| Artifact | Location | Git-Tracked | Rule |
| :--- | :--- | :--- | :--- |
| Experiment harness, scripts, raw outputs, `.pcap`, `.csv`, VM logs | `project/research/<slug>/` | No (local scratch) | Isolated from production source; never modify repository source files during research. |
| Research report | `docs/research/<slug>.md` | Yes | Durable, pinned to exact environment versions; proposals may cite it, never vice versa. |

If an experiment must exercise current repository code, depend on it read-only from `project/research/<slug>/` or copy the minimal slice into the scratch directory. Use a separate temporary Git worktree only with explicit user confirmation.

---

## Research Classes

Classify every investigation in Phase 0. The class determines mandatory validity controls and required evidence.

| Class | Code | Typical Questions | Mandatory Validity Checks |
| :--- | :--- | :--- | :--- |
| **Framework / SDK Probe** | `framework-probe` | API edge cases, FFI/ABI layout, lifecycle limits, closed-source SDK internals | Pin exact package version or binary SHA256; separate documented behavior from observed behavior; cross-check static RE (`/ghidra`) with a minimal dynamic check. |
| **OS / Kernel Capability** | `os-capability` | Syscalls, `netfilter`/`nftables`, eBPF, `io_uring`, `kconfig`, `musl` vs. `glibc`, arch quirks | Record `uname -a`, libc, and relevant `kconfig`/sysctl flags; distinguish "missing in kernel version", "disabled in kconfig", and "blocked by container seccomp/capabilities". |
| **Network & Traffic Sim** | `network-sim` | Multi-node routing, NAT, failover, `tc netem` loss/jitter/reorder, synthetic or replayed traffic | Verify path traversal with interface and qdisc counters (`ip -s link`, `tc -s qdisc`); confirm negative control drops/delays packets before testing recovery; capture `.pcap` or counters when needed. |
| **Algorithmic / Perf Bench** | `perf-bench` | Algorithm comparison, memory layout, serialization, concurrency throughput and tail latency | Build in release mode (`--release`/`-O2`); prevent dead-code elimination (`black_box`/consume result); run warmup plus repeated samples (`n >= 5`); compute median, p95/p99, and CV% via `research.py stats`. |
| **Feasibility Spike** | `feasibility-spike` | Time-boxed Go / No-Go / Conditional check for a sketch or proposal unknown | State the exact blocking question and pass/fail criteria up front; deliver an actionable verdict with concrete constraints. |

---

## Isolation Ladder

Select the lowest-friction environment that faithfully reproduces the target mechanism:

1. **Host userspace:** Pure algorithmic benchmarks, host library probes, and single-process API checks.
2. **Linux namespaces (`unshare -Urn`) or Docker:** Isolated userspace, alternate distros/libc (`musl` vs. `glibc`), and multi-node virtual networks (`veth`, bridges, `tc netem`, `nftables`, `iperf3`, `tcpdump`).
3. **Lightweight VM (`virtme-ng`, QEMU/KVM, or external target bench):** Required whenever kernel version, `kconfig`, kernel modules, sysctls, real netfilter/eBPF hooks, or cross-architecture execution (`aarch64`, MIPS, OpenWrt rootfs) affects the answer.
4. **Static reverse engineering (`ghidra`) plus dynamic harness:** Required when investigating closed-source libraries or SDK binaries without source code.

---

## Umbrella Skill Discovery & Companion-Skill Contract

`RESEARCH.md` owns scientific rigor, controls, evidence, and teardown. It delegates specialized environments and reverse engineering to focused skills instead of duplicating them:

- **Built-in `agentic/` skills:**
  - Use [GHIDRA.md](GHIDRA.md) (`/ghidra`) for closed-source binary and SDK inspection before or alongside dynamic probes.
  - Hand off to [REQUEST.md](REQUEST.md) (`/request`) when research proves an upstream library defect or missing public API.
- **External and project-specific backend skills:**
  - Check `docs/NOTES.md` for an optional `## Research Backends` section listing preferred local benches, target definitions, or environment rules.
  - Inspect skills available in the active session (user-installed or project-local skills, such as cross-compile/VM workbenches, QEMU labs, or eBPF probes) and delegate environment execution to the matching skill.

### Companion-Skill Contract

Any external skill plugged under `/research` should define four clear operations so the umbrella can orchestrate it cleanly:

1. **Readiness check:** Command to verify host prerequisites and provisioned targets before running experiments.
2. **Target execution:** How to build for and execute a command or binary inside the managed environment.
3. **Artifact retrieval:** How stdout, logs, counters, `.csv`, or `.pcap` files are copied back into `project/research/<slug>/artifacts/`.
4. **Teardown:** How to stop VMs, containers, or helper daemons cleanly with zero leaked processes.

---

## Helper CLI (`tools/research/research.py`)

Use the stdlib-only host CLI [research.py](tools/research/research.py) for repeatable mechanics:

```bash
# 1. Probe host capabilities and discovered skills (Markdown or JSON)
python3 agentic/tools/research/research.py env --format md

# 2. Scaffold project/research/<slug>/ and draft docs/research/<slug>.md
python3 agentic/tools/research/research.py init <slug> --class <class>

# 3. Compute verified statistics and optional baseline comparison
python3 agentic/tools/research/research.py stats project/research/<slug>/artifacts/run.csv \
    --column latency_ms --compare project/research/<slug>/artifacts/baseline.csv

# 4. Preview and clean up tracked experiment resources
python3 agentic/tools/research/research.py cleanup <slug> --dry-run
python3 agentic/tools/research/research.py cleanup <slug>
```

---

## Investigation Protocol

```mermaid
flowchart TD
    P0[Phase 0: Intake, Hypothesis, Cache Check] --> P1[Phase 1: Env Probe and Skill Dispatch]
    P1 --> P2[Phase 2: Experiment Design and Negative Control]
    P2 --> P3[Phase 3: Isolated Execution in project/research/slug]
    P3 -->|2 setup failures or 2 dead ends| CB[Circuit Breaker: Stop and Ask User]
    P3 -->|Evidence captured| P4[Phase 4: Synthesize docs/research/slug.md]
    P4 --> P5[Phase 5: Deterministic Teardown and Handoff]
```

### Phase 0 — Intake, Classification, and Cache Check

1. Formulate the exact **Research Question** and a **falsifiable hypothesis**: state what observed outcome proves `feasible`, `infeasible`, or `conditional`.
2. Assign one Research Class (`framework-probe`, `os-capability`, `network-sim`, `perf-bench`, or `feasibility-spike`).
3. Check existing project knowledge before building anything:
   - Read `docs/NOTES.md`, `docs/ARCHITECTURE.md`, `docs/research/`, and `docs/re-notes/`.
   - If an existing report already answers the question for the same pinned versions and environment, answer directly from it instead of re-running.
4. Set a bounded scope (target versions, parameter matrix, and time/resource budget).

### Phase 1 — Environment Probe and Skill Dispatch

1. Run `python3 agentic/tools/research/research.py env --format md` to inventory host kernel, CPU, `/dev/kvm`, Docker/Podman, `unshare`, QEMU/`vng`, networking/benchmark binaries, compilers, and registered skills.
2. Check `docs/NOTES.md` (`## Research Backends`) and active session skills to select any specialized backend (`ghidra`, external VM/cross-compile bench, or network lab).
3. Choose the lowest-friction faithful tier on the Isolation Ladder.
4. **Privilege and cost gate:** Ask the user for confirmation before running `sudo`, installing host packages, downloading large VM images/kernels, or building heavy toolchains.

### Phase 2 — Experiment Design and Controls

1. Scaffold the workspace with `python3 agentic/tools/research/research.py init <slug> --class <class>`.
2. Define before executing:
   - **Independent variables:** Parameters you vary across runs.
   - **Dependent metrics:** Exact outputs you measure and their units.
   - **Pinned controls:** Dependency versions, kernel/kconfig, arch, CPU pinning/governor, random seed, MTU, buffer sizes.
   - **Negative / sanity control:** A quick check proving the harness can detect the expected failure or difference (for example, confirming `tc netem` drops packets, verifying the compiler did not optimize away a benchmark loop, or checking `uname -r` inside the VM).
3. For expensive setups (multi-VM topologies, long benchmark matrices, or kernel rebuilds), briefly align on the experiment matrix with the user before execution.

### Phase 3 — Isolated Execution and Observation

1. Keep every script, test binary, Dockerfile, and raw output inside `project/research/<slug>/`. Provide a single reproducible entry point (`project/research/<slug>/repro.sh`).
2. Tag any spawned Docker containers with `--label agentic.research=<slug>`, write background daemon PIDs to `project/research/<slug>/.pids`, and prefix temporary Linux network namespaces with `res_<slug>_` so Phase 5 cleanup is deterministic.
3. Run the **negative / sanity control** first. Do not collect main measurements until the control behaves as expected.
4. Execute the experiment and save raw artifacts under `project/research/<slug>/artifacts/`.
5. Apply the mandatory validity checks for the chosen Research Class.
6. **Circuit Breaker:** Stop and report findings to the user after **2 failed attempts to repair the experiment environment** or **2 dead-end hypotheses** on the same question. Do not thrash through speculative infrastructure hacks.

### Phase 4 — Report Synthesis and Verdict

1. Compute summary metrics from saved raw files with `python3 agentic/tools/research/research.py stats` instead of eyeballing percentiles or speedups.
2. Complete `docs/research/<slug>.md` using [templates/research.md](templates/research.md) and [STYLE.md](STYLE.md).
3. Set `Status: concluded` and assign one terminal **Verdict**:
   - `feasible`: The capability, framework behavior, or performance target meets the hypothesis without blocking caveats.
   - `infeasible`: Evidence disproves the hypothesis or demonstrates a hard platform/framework blocker.
   - `conditional`: Viable only under explicit, documented constraints (minimum kernel version, kconfig option, memory cap, workaround).
   - `inconclusive`: Blocked by missing hardware, privileges, or unresolved anomaly; state exact next step required to resolve.
4. Bind every conclusion to pinned versions, exact commands, and recorded measurements.
5. Identify concrete handoffs:
   - Incorporate constraints into a sketch or proposal (`SKETCH.md` / `PROPOSAL.md` / `VALIDATE.md`) — remember `docs/research/` never links to `docs/proposals/`.
   - File an upstream report via [REQUEST.md](REQUEST.md) (`/request`) when an upstream defect or API gap is confirmed.
   - Record durable toolchain or platform quirks in `docs/NOTES.md`.

### Phase 5 — Teardown and Hygiene

1. Run `python3 agentic/tools/research/research.py cleanup <slug> --dry-run`, inspect planned actions, then run `cleanup <slug>` (plus any companion-skill teardown procedure).
2. Verify zero leaked containers, QEMU/`vng` processes, temporary namespaces, or background traffic generators remain running.
3. Keep `project/research/<slug>/repro.sh` and compact summary data for local re-runs; remove oversized raw artifacts (multi-GB `.pcap` or VM disk images) when no longer needed.
4. Validate the report with `python3 agentic/scripts/agentic-lint.py check --only research,doc-links --strict`.
5. Ask the user whether to commit `docs/research/<slug>.md` and whether any reusable harness should be promoted out of `project/research/<slug>/` into tracked benchmarks or tests.

---

## Report Lifecycle

Each report in `docs/research/<slug>.md` holds one of three statuses:

- **`active`:** Investigation in progress; `Verdict` may be `pending`.
- **`concluded`:** Investigation finished; `Verdict` must be one of `feasible`, `infeasible`, `conditional`, or `inconclusive`.
- **`superseded`:** Replaced by a newer report targeting a newer environment or revised question; `Verdict` keeps its terminal value and `Next Steps and Handoffs` points to the superseding report.

---

## Completion Criteria

An investigation is complete when all items are checked:

- [ ] Research question, falsifiable hypothesis, and research class are recorded.
- [ ] Existing `docs/research/`, `docs/re-notes/`, and `docs/NOTES.md` were checked before running new experiments.
- [ ] Exact environment metadata (OS/kernel, versions, arch, binary SHA256 or kconfig where applicable) is pinned in the report.
- [ ] Negative/sanity control passed before trusting experiment measurements.
- [ ] All scratch code stayed isolated under `project/research/<slug>/` with zero unintended edits to repository source files.
- [ ] Numeric measurements were summarized deterministically (via `research.py stats` when applicable).
- [ ] `docs/research/<slug>.md` has a terminal `Status` (`concluded`) and `Verdict`, passes `agentic-lint.py check --only research,doc-links --strict`, and contains no links to `docs/proposals/`.
- [ ] All spawned containers, VMs, background processes, and temporary network namespaces are torn down and verified clean.
