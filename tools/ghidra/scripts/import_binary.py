#!/usr/bin/env python3
"""Incrementally import and analyze a binary inside a Ghidra project."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(manifest_path: Path) -> dict:
    if not manifest_path.exists():
        return {}
    text = manifest_path.read_text(encoding="utf-8").strip()
    return json.loads(text) if text else {}


def save_manifest(manifest_path: Path, data: dict) -> None:
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Incrementally import and analyze a binary into a Ghidra project."
    )
    parser.add_argument(
        "--project-path",
        default="/workspace/projects",
        help="Directory containing the Ghidra project",
    )
    parser.add_argument("--project-name", required=True, help="Ghidra project name")
    parser.add_argument("--binary", required=True, help="Path to binary inside container")
    parser.add_argument(
        "--program-name",
        default=None,
        help="Target program name in the Ghidra project (default: binary filename)",
    )
    parser.add_argument(
        "--source-label",
        default=None,
        help="Optional host-side relative path recorded in the manifest",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-import even if the same SHA256 is already recorded",
    )
    parser.add_argument(
        "--no-analyze",
        action="store_true",
        help="Import binary without running Ghidra auto-analysis",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    bin_path = Path(args.binary).resolve()
    if not bin_path.is_file():
        print(f"[error] Binary file does not exist: {bin_path}", file=sys.stderr)
        return 1

    project_dir = Path(args.project_path).resolve()
    project_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = project_dir / ".agentic-manifest.json"
    manifest = load_manifest(manifest_path)
    proj_entries = manifest.setdefault(args.project_name, {})

    digest = sha256_file(bin_path)
    prog_name = args.program_name or bin_path.name

    existing = proj_entries.get(prog_name)
    if existing and existing.get("sha256") == digest and not args.force:
        print(f"[info] '{prog_name}' (sha256:{digest[:12]}) is already imported; skipping.")
        return 0

    if existing and existing.get("sha256") != digest and not args.force:
        # Preserve previous version by suffixing with short SHA256
        stem = Path(prog_name).stem
        suffix = Path(prog_name).suffix
        prog_name = f"{stem}_{digest[:8]}{suffix}"
        print(
            f"[info] Existing program has a different SHA256; "
            f"importing new version as '{prog_name}' (pass --force to overwrite)."
        )

    import pyghidra

    pyghidra.start()

    print(
        f"[info] Importing '{bin_path.name}' as '{prog_name}' into project "
        f"'{args.project_name}' (analyze={not args.no_analyze}) ..."
    )
    with pyghidra.open_program(
        bin_path,
        project_location=project_dir,
        project_name=args.project_name,
        program_name=prog_name,
        analyze=not args.no_analyze,
    ) as flat_api:
        program = flat_api.getCurrentProgram()
        print(
            f"[ok] Imported '{program.getName()}' "
            f"({program.getLanguageID()}, {program.getFunctionManager().getFunctionCount()} functions)"
        )

    proj_entries[prog_name] = {
        "source": args.source_label or str(bin_path),
        "sha256": digest,
        "imported_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    save_manifest(manifest_path, manifest)
    print(f"[ok] Recorded '{prog_name}' in {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
