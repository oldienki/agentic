# NOTES.md — Agentic Framework Engineering Notes

This document records project-specific rules and overrides for developing the `agentic/` repository itself.
Rules in this file take precedence over generic defaults in `lang/<lang>/<LANG>_WORKFLOW.md`.

## Project Overrides

- **Python environment:** All scripts under `scripts/` and `tools/` use Python 3.11+ standard library only. The repository has no `pyproject.toml`, `setup.cfg`, or `setup.py`. Skip `venv`, `pip install -e`, `python -m build`, and `pip check`.
- **Verification commands:** Replace generic Python workflow commands with:
  - Fast gate (scripts or single tool): `just -f Justfile test-scripts`, `test-presentation`, `test-deepdive`, or `test-ghidra`.
  - Dependency gate and Final gate: `just -f Justfile test` (runs all four `unittest` suites with `PYTHONDONTWRITEBYTECODE=1`, no Docker required), `just -f Justfile lint-self`, and `python3 scripts/agentic-lint.py check --root . --strict`.
- **Default branch:** `master` is the default branch. GitHub Actions workflows must include `master` in branch triggers.
- **Proposal archive policy:** Git tracks `docs/proposals/done/`. Keep implemented proposals under `docs/proposals/done/` to preserve framework history.

## Language Convention

- Write all workflows, templates, documentation, comments, and CLI output in English.

## Design Principles

- **Zero third-party host dependencies:** Host CLIs must work immediately with system `python3` (3.11+) and `git`, with Docker required only when invoking containerized engines.
- **Self-hosting discipline:** Framework changes follow the same Sketch → Proposal → Validation → Implementation lifecycle defined for consumer repositories.
