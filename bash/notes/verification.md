# Verification Commands for Bash Projects

This project has no dedicated bash workflow file. Use the following commands for
Phase 4 verification gates.

## Install (Ubuntu)

```bash
sudo apt update && sudo apt install shellcheck bats shfmt
```

- `shellcheck` — static linter (universe repo).
- `bats` — Bash Automated Testing System (Ubuntu 22.04+; fallback:
  `npm i -g bats` or PPA `ppa:duggan/bats`).
- `shfmt` — formatter (Ubuntu 23.04+; fallback: `snap install shfmt` or
  `go install mvdan.cc/sh/v3/cmd/shfmt@latest`).

## Gate Commands

- **Format:** `shfmt -w <files>` (optional; repo has no enforced formatter).
- **Lint:** `shellcheck <files>`; minimum fallback `bash -n <file>`.
- **Test:** `bats tests/` once a test suite exists; stub `secret-tool`, `docker`,
  etc. by shadowing PATH with fixture scripts.
- **Dependency check (Dependency/Final gate):** run every tool's `--help` plus a
  smoke test in a temp git repo to confirm the shared `my-git-core.inc.sh` is
  sourced correctly.
