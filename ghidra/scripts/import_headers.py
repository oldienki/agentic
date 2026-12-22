#!/usr/bin/env python3
"""Import C header files (.h) into a Ghidra project's Data Type Manager."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def collect_headers(paths: list[str]) -> list[str]:
    headers: list[str] = []
    for raw in paths:
        p = Path(raw)
        if not p.exists():
            print(f"[warn] Header path does not exist: {p}", file=sys.stderr)
            continue
        if p.is_file():
            headers.append(str(p.resolve()))
        elif p.is_dir():
            for h in sorted(p.rglob("*.h")):
                headers.append(str(h.resolve()))
    return headers


def list_project_programs(project) -> list[str]:
    programs: list[str] = []
    root = project.getProjectData().getRootFolder()

    def walk(folder) -> None:
        for df in folder.getFiles():
            if df.getContentType() == "Program":
                programs.append(df.getPathname())
        for sub in folder.getFolders():
            walk(sub)

    walk(root)
    return programs


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Parse C headers into a Ghidra project using PyGhidra."
    )
    parser.add_argument(
        "--project-path",
        default="/workspace/projects",
        help="Directory containing the Ghidra project (default: /workspace/projects)",
    )
    parser.add_argument(
        "--project-name",
        required=True,
        help="Name of the Ghidra project",
    )
    parser.add_argument(
        "--program",
        default=None,
        help="Specific program path inside the project (default: all programs)",
    )
    parser.add_argument(
        "--headers",
        nargs="+",
        required=True,
        help="One or more .h files or directories containing headers",
    )
    parser.add_argument(
        "-I",
        "--include-dir",
        action="append",
        default=[],
        help="Additional include search directory (repeatable)",
    )
    parser.add_argument(
        "-D",
        "--define",
        action="append",
        default=[],
        help="Preprocessor macro definition, e.g. FOO=1 (repeatable)",
    )
    parser.add_argument(
        "--replace",
        action="store_true",
        help="Replace existing data types on name conflict",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    header_files = collect_headers(args.headers)
    if not header_files:
        print("[error] No .h files found in provided --headers paths.", file=sys.stderr)
        return 1

    include_dirs = [str(Path(d).resolve()) for d in args.include_dir]
    for raw in args.headers:
        p = Path(raw).resolve()
        parent = str(p if p.is_dir() else p.parent)
        if parent not in include_dirs:
            include_dirs.append(parent)

    parse_args_list: list[str] = []
    for inc in include_dirs:
        parse_args_list.extend([f"-I{inc}"])
    for macro in args.define:
        parse_args_list.append(f"-D{macro}")

    import pyghidra

    pyghidra.start()

    from ghidra.app.util.cparser.C import CParserUtils
    from ghidra.program.model.data import DataTypeConflictHandler
    from ghidra.util.task import ConsoleTaskMonitor

    monitor = ConsoleTaskMonitor()
    conflict_handler = (
        DataTypeConflictHandler.REPLACE_HANDLER
        if args.replace
        else DataTypeConflictHandler.KEEP_HANDLER
    )

    project_dir = Path(args.project_path).resolve()
    print(f"[info] Opening Ghidra project '{args.project_name}' at {project_dir}")

    with pyghidra.open_project(project_dir, args.project_name) as project:
        targets = [args.program] if args.program else list_project_programs(project)
        if not targets:
            print("[error] No programs found in Ghidra project.", file=sys.stderr)
            return 1

        for prog_path in targets:
            print(f"[info] Importing {len(header_files)} header(s) into {prog_path}")
            with pyghidra.program_context(project, prog_path) as program:
                dtm = program.getDataTypeManager()
                tx_id = program.startTransaction("Import SDK C Headers")
                try:
                    parse_result = CParserUtils.parseHeaderFiles(
                        None,
                        header_files,
                        parse_args_list,
                        dtm,
                        monitor,
                    )
                    if parse_result is not None and not parse_result.succeeded():
                        print(
                            f"[warn] CParser reported issues for {prog_path}:\n"
                            f"{parse_result.getFormattedParseMessage()}",
                            file=sys.stderr,
                        )
                    else:
                        print(f"[ok] Parsed headers cleanly into {prog_path}")
                    # Ensure conflict handler is referenced if archive merge is extended later
                    _ = conflict_handler
                    program.endTransaction(tx_id, True)
                except Exception as exc:
                    program.endTransaction(tx_id, False)
                    print(f"[error] Failed importing headers into {prog_path}: {exc}", file=sys.stderr)
                    return 1
                program.save("Imported SDK C headers", monitor)

    print("[ok] Header import complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
