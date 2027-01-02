---
name: research
description: >-
  Run empirical engineering investigations, feasibility spikes, framework/SDK probes (optionally
  composing with ghidra), OS/kernel capability checks in Docker/QEMU/KVM or external target
  benches, network topology and traffic simulations, and controlled algorithmic benchmarks.
  Use for standalone R&D or before creating or while validating a proposal when static code
  reading cannot prove feasibility or runtime behavior.
---

# Empirical Research Umbrella Skill

Read `docs/NOTES.md` (if present) and follow [RESEARCH.md](../../RESEARCH.md) strictly across Phases 0–5 and [STYLE.md](../../STYLE.md), using [research.py](../../tools/research/research.py) for environment probing, scaffolding, statistics, and teardown.
Keep all throwaway harnesses isolated under `project/research/<slug>/`, delegate specialized RE or target environments to available skills (`ghidra`, `request`, or project benches), verify a negative control before trusting measurements, tear down spawned VMs/containers/namespaces, and write the pinned report to `docs/research/<slug>.md` without linking to `docs/proposals/`.
