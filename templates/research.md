# Research Report: <Human-Readable Title>
<!-- Link base: write standard relative Markdown links resolved from this file's directory (docs/research/). -->

> **Note:** This research report follows [RESEARCH.md](../../agentic/RESEARCH.md) and [STYLE.md](../../agentic/STYLE.md).

- **Author:** <name or agent session>
- **Date:** <YYYY-MM-DD>
- **Status:** active
- **Class:** <framework-probe | os-capability | network-sim | perf-bench | feasibility-spike>
- **Verdict:** pending
- **Environment:** <OS/kernel, arch, target or dependency version summary>

## 1. Question and Hypothesis

State the exact empirical question, the falsifiable hypothesis, and the criteria for `feasible`, `infeasible`, or `conditional`.

## 2. Environment and Versions

Record exact pinned versions: host/guest OS and `uname -a`, architecture, relevant kernel config or sysctls, compiler/runtime versions, dependency versions or binary SHA256 digests, and any companion skills or benches used.

## 3. Methodology and Controls

Describe the isolation tier, experiment topology or harness layout under `project/research/<slug>/`, independent variables, measured metrics, pinned controls, and the negative/sanity control result that validated the harness.

## 4. Evidence and Measurements

Present exact observed outputs, counters, logs, tables, or `research.py stats` summaries (n, min, median, p95, p99, stdev, CV%, baseline comparison). Cite file paths, symbols, or packet/kernel evidence directly.

## 5. Verdict and Constraints

State the verdict (`feasible`, `infeasible`, `conditional`, or `inconclusive`), explain the root mechanism, and list every required constraint, workaround, or non-goal discovered.

## 6. Reproduction

Provide the exact commands to re-run the experiment from `project/research/<slug>/repro.sh` (plus any companion-skill prerequisites) and the teardown command (`research.py cleanup <slug>`).

## 7. Next Steps and Handoffs

Record concrete follow-ups without linking to `docs/proposals/`: constraints to carry into future design work, durable quirks to add to `docs/NOTES.md`, upstream reports for `REQUEST.md`, or whether the scratch harness should be promoted to permanent tests or benchmarks.
