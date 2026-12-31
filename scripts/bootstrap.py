#!/usr/bin/env python3
"""Idempotent project onboarding helper for repositories using agentic/."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
AGENTIC_ROOT = SCRIPT_DIR.parent

STARTER_NOTES = """# NOTES.md — Project Engineering Notes

This document records project-specific rules and overrides for agents.
Generic workflow rules live in `agentic/`. Rules in this file take precedence over generic defaults.

## Project Overrides

- **Verification commands:** Document Fast, Dependency, and Final gate commands here if they override `agentic/lang/<lang>/<LANG>_WORKFLOW.md`.
- **Proposal archive policy:** Git tracks `docs/proposals/done/` by default.

## Language Convention

- Write documentation, code comments, and CLI output in English unless requested otherwise.
"""


def link_agents_router(workspace: Path, agentic_root: Path) -> None:
    target = (agentic_root / "AGENTS.md").resolve()
    if not target.is_file():
        sys.exit(f"[error] AGENTS.md not found in {agentic_root}")
    link_path = workspace / "AGENTS.md"
    desired = (
        Path(os.path.relpath(target, workspace))
        if target.is_relative_to(workspace)
        else target
    )
    if link_path.is_symlink() or link_path.exists():
        if link_path.is_symlink() and link_path.resolve(strict=False) == target:
            if Path(os.readlink(link_path)) == desired:
                print(f"[info] AGENTS.md already linked: {link_path} -> {desired}")
                return
            link_path.unlink()
            link_path.symlink_to(desired)
            print(f"[ok] Updated AGENTS.md link: {link_path} -> {desired}")
            return
        print(f"[warn] Preserving existing non-matching AGENTS.md: {link_path}", file=sys.stderr)
        return
    link_path.symlink_to(desired)
    print(f"[ok] Linked AGENTS.md: {link_path} -> {desired}")


def ensure_project_dir_and_check_ignore(workspace: Path) -> None:
    project_dir = workspace / "project"
    project_dir.mkdir(parents=True, exist_ok=True)
    print(f"[ok] Ensured local workflow directory: {project_dir}")
    try:
        is_git = subprocess.run(
            ["git", "-C", str(workspace), "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
        ).returncode == 0
    except FileNotFoundError:
        return
    if not is_git:
        return
    ignored = subprocess.run(
        ["git", "-C", str(workspace), "check-ignore", "-q", "project/"],
        capture_output=True,
        text=True,
    ).returncode == 0
    if not ignored:
        print(
            "[warn] 'project/' is not ignored by Git; add 'project/' to ~/.config/git/ignore "
            "(or .git/info/exclude) so local plans and reviews stay untracked.",
            file=sys.stderr,
        )


def ensure_starter_notes(workspace: Path) -> None:
    notes_path = workspace / "docs" / "NOTES.md"
    if notes_path.exists():
        print(f"[info] Preserving existing notes: {notes_path}")
        return
    notes_path.parent.mkdir(parents=True, exist_ok=True)
    notes_path.write_text(STARTER_NOTES, encoding="utf-8")
    print(f"[ok] Created starter notes: {notes_path}")


def bootstrap(
    workspace: Path,
    client: str = "auto",
    *,
    init_notes: bool = False,
    prune: bool = True,
    agentic_root: Path | None = None,
) -> int:
    resolved_ws = workspace.resolve()
    if not resolved_ws.is_dir():
        sys.exit(f"[error] Workspace directory does not exist: {resolved_ws}")
    root = (agentic_root or AGENTIC_ROOT).resolve()

    link_agents_router(resolved_ws, root)

    link_script = root / "scripts" / "link-skills.py"
    if link_script.is_file():
        cmd = [sys.executable, str(link_script), "--workspace", str(resolved_ws), "--client", client]
        if prune:
            cmd.append("--prune")
        res = subprocess.run(cmd, check=False)
        if res.returncode != 0:
            return res.returncode

    ensure_project_dir_and_check_ignore(resolved_ws)
    if init_notes:
        ensure_starter_notes(resolved_ws)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Idempotently bootstrap a host repository to use agentic/."
    )
    parser.add_argument("--workspace", default=".", help="Target host project root (default: cwd)")
    parser.add_argument(
        "--client",
        default="auto",
        choices=["auto", "agy", "claude", "all"],
        help="Target agent client(s) for skill linking (default: auto)",
    )
    parser.add_argument("--init-notes", action="store_true", help="Create starter docs/NOTES.md if missing")
    parser.add_argument("--no-prune", action="store_true", help="Do not prune stale Claude skill symlinks")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return bootstrap(
        Path(args.workspace),
        args.client,
        init_notes=args.init_notes,
        prune=not args.no_prune,
    )


if __name__ == "__main__":
    raise SystemExit(main())
