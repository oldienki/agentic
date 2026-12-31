---
name: revision
description: >-
  Write or update a Version History / Revision History section in README.md or CHANGELOG.md from
  real Git commits or release tags. Use when preparing release notes, updating changelog entries,
  or summarizing changes between version bumps or tags.
---

# Revision History Skill

Read `docs/NOTES.md` (if present) and follow [REVISION.md](../../REVISION.md) and [STYLE.md](../../STYLE.md).
Derive entries from verified manifest version bumps (Rust, Python, F#) or Git tags (Go, Bash), and confirm every cited commit hash or tag resolves with `git cat-file -t`.
