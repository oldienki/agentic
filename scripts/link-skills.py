#!/usr/bin/env python3
"""Register all skills from agentic/skills/ into agy (.agents/skills.json) and Claude Code (.claude/skills/)."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
AGENTIC_ROOT = SCRIPT_DIR.parent


def load_json_file(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        return {}
    data = json.loads(text)
    if not isinstance(data, dict):
        sys.exit(f"[error] Expected JSON object in {path}")
    return data


def save_json_file(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def detect_clients() -> list[str]:
    targets: list[str] = []
    if shutil.which("agy") is not None or (Path.home() / ".gemini").exists():
        targets.append("agy")
    if shutil.which("claude") is not None or (Path.home() / ".claude").exists():
        targets.append("claude")
    return targets or ["agy", "claude"]


def resolve_targets(client: str) -> list[str]:
    if client == "auto":
        return detect_clients()
    if client == "all":
        return ["agy", "claude"]
    return [client]


def link_skills(
    workspace: Path,
    client: str = "auto",
    *,
    skills_src: Path | None = None,
    prune: bool = False,
) -> int:
    resolved_workspace = workspace.resolve()
    src = (skills_src or (AGENTIC_ROOT / "skills")).resolve()
    if not src.is_dir():
        sys.exit(f"[error] Skills directory not found: {src}")

    try:
        rel_skills = src.relative_to(resolved_workspace).as_posix()
    except ValueError:
        rel_skills = src.as_posix()

    targets = resolve_targets(client)

    if "agy" in targets:
        skills_json = resolved_workspace / ".agents" / "skills.json"
        cfg = load_json_file(skills_json)
        entries = cfg.setdefault("entries", [])
        if not isinstance(entries, list):
            sys.exit(f"[error] 'entries' in {skills_json} is not a JSON array.")
        existing = {e.get("path") for e in entries if isinstance(e, dict)}
        if rel_skills not in existing:
            entries.append({"path": rel_skills})
            save_json_file(skills_json, cfg)
            print(f"[ok] Registered skills in {skills_json}: {rel_skills}")
        else:
            print(f"[info] Skills already registered in {skills_json}: {rel_skills}")

    if "claude" in targets:
        claude_skills_dir = resolved_workspace / ".claude" / "skills"
        claude_skills_dir.mkdir(parents=True, exist_ok=True)
        resolved_claude_dir = claude_skills_dir.resolve()
        valid_names: set[str] = set()
        for skill_dir in sorted(src.iterdir()):
            if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").is_file():
                continue
            valid_names.add(skill_dir.name)
            resolved_skill = skill_dir.resolve()
            if resolved_skill.is_relative_to(resolved_workspace):
                link_target = Path(os.path.relpath(resolved_skill, resolved_claude_dir))
            else:
                link_target = resolved_skill
            link_path = claude_skills_dir / skill_dir.name
            if link_path.is_symlink() or link_path.exists():
                if link_path.is_symlink() and link_path.resolve() == resolved_skill:
                    if Path(os.readlink(link_path)) == link_target:
                        print(f"[info] Claude skill already linked: {link_path} -> {link_target}")
                        continue
                    link_path.unlink()
                    link_path.symlink_to(link_target)
                    print(f"[ok] Updated Claude skill link: {link_path} -> {link_target}")
                    continue
                print(f"[warn] Skipping existing non-matching path: {link_path}", file=sys.stderr)
                continue
            link_path.symlink_to(link_target)
            print(f"[ok] Linked Claude skill: {link_path} -> {link_target}")

        if prune:
            for entry in sorted(claude_skills_dir.iterdir()):
                if not entry.is_symlink() or entry.name in valid_names:
                    continue
                raw = Path(os.readlink(entry))
                resolved = (
                    (resolved_claude_dir / raw).resolve(strict=False)
                    if not raw.is_absolute()
                    else raw.resolve(strict=False)
                )
                if resolved.is_relative_to(src):
                    entry.unlink()
                    print(f"[ok] Pruned stale Claude skill link: {entry}")

    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Register all skills from agentic/skills/ in agy and Claude Code configs."
    )
    parser.add_argument(
        "--workspace",
        default=".",
        help="Target project workspace root (default: current directory)",
    )
    parser.add_argument(
        "--client",
        default="auto",
        choices=["auto", "agy", "claude", "all"],
        help="Target agent client(s) to configure (default: auto)",
    )
    parser.add_argument(
        "--prune",
        action="store_true",
        help="Remove stale or broken Claude skill symlinks pointing into agentic/skills/",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return link_skills(Path(args.workspace), args.client, prune=args.prune)


if __name__ == "__main__":
    raise SystemExit(main())
