#!/usr/bin/env python3
"""Export readable decompiled C functions and struct/enum layouts from a Ghidra project."""

from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


def sanitize_filename(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("_") or "unnamed"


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


def format_structure(struct_dt) -> str:
    lines = [
        f"/* Path: {struct_dt.getPathName()} | Size: {struct_dt.getLength()} (0x{struct_dt.getLength():x}) bytes */",
        f"struct {struct_dt.getName()} {{",
    ]
    for comp in struct_dt.getComponents():
        offset = comp.getOffset()
        length = comp.getLength()
        dtype = comp.getDataType().getDisplayName()
        fname = comp.getFieldName() or f"field_0x{offset:x}"
        comment = comp.getComment()
        suffix = f" // {comment}" if comment else ""
        lines.append(
            f"    /* +0x{offset:04x} ({length:3d}B) */ {dtype} {fname};{suffix}"
        )
    lines.append("};")
    return "\n".join(lines)


def format_enum(enum_dt) -> str:
    lines = [
        f"/* Path: {enum_dt.getPathName()} | Size: {enum_dt.getLength()} bytes */",
        f"enum {enum_dt.getName()} {{",
    ]
    for name in enum_dt.getNames():
        val = enum_dt.getValue(name)
        lines.append(f"    {name} = {val} /* 0x{val:x} */,")
    lines.append("};")
    return "\n".join(lines)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export readable C functions and struct layouts from a Ghidra project."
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
        help="Specific program path inside the project (default: first program)",
    )
    parser.add_argument(
        "--output-dir",
        default="/workspace/exports",
        help="Directory where readable .c/.h and INDEX.md files are written",
    )
    parser.add_argument(
        "--functions",
        nargs="*",
        default=[],
        help="Exact function names or hex addresses (e.g. 0x00104200) to export",
    )
    parser.add_argument(
        "--function-pattern",
        default=None,
        help="Regex matching function names to export",
    )
    parser.add_argument(
        "--annotated-only",
        action="store_true",
        help="Export all functions with plate comments or non-default names",
    )
    parser.add_argument(
        "--types",
        nargs="*",
        default=[],
        help="Exact struct/enum names to export into types.h",
    )
    parser.add_argument(
        "--type-pattern",
        default=None,
        help="Regex matching struct/enum names to export into types.h",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Per-function decompilation timeout in seconds (default: 30)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    out_dir = Path(args.output_dir).resolve()
    func_dir = out_dir / "functions"
    out_dir.mkdir(parents=True, exist_ok=True)
    func_dir.mkdir(parents=True, exist_ok=True)

    fn_regex = re.compile(args.function_pattern) if args.function_pattern else None
    type_regex = re.compile(args.type_pattern) if args.type_pattern else None
    wanted_fns = set(args.functions)
    wanted_types = set(args.types)

    import pyghidra

    pyghidra.start()

    from ghidra.app.decompiler import DecompInterface
    from ghidra.program.model.data import Enum as GhidraEnum
    from ghidra.program.model.data import Structure as GhidraStructure
    from ghidra.program.model.listing import CodeUnit
    from ghidra.program.model.symbol import SourceType
    from ghidra.util.task import ConsoleTaskMonitor

    monitor = ConsoleTaskMonitor()
    project_dir = Path(args.project_path).resolve()

    exported_functions: list[tuple[str, str, str]] = []
    exported_types: list[str] = []

    with pyghidra.open_project(project_dir, args.project_name) as project:
        programs = list_project_programs(project)
        if not programs:
            print("[error] No programs found in project.", file=sys.stderr)
            return 1
        prog_path = args.program or programs[0]
        print(f"[info] Exporting from {prog_path}")

        with pyghidra.program_context(project, prog_path) as program:
            decomp = DecompInterface()
            decomp.openProgram(program)

            listing = program.getListing()
            fm = program.getFunctionManager()

            for fn in fm.getFunctions(True):
                name = fn.getName()
                addr_str = f"0x{fn.getEntryPoint().getOffset():x}"
                plate = listing.getComment(CodeUnit.PLATE_COMMENT, fn.getEntryPoint())
                is_user_named = fn.getSymbol().getSource() == SourceType.USER_DEFINED

                match = False
                if name in wanted_fns or addr_str in wanted_fns:
                    match = True
                elif fn_regex and fn_regex.search(name):
                    match = True
                elif args.annotated_only and (plate or is_user_named):
                    match = True

                if not match:
                    continue

                res = decomp.decompileFunction(fn, args.timeout, monitor)
                if not res or not res.decompileCompleted():
                    print(f"[warn] Decompilation failed for {name} ({addr_str})", file=sys.stderr)
                    continue

                c_code = res.getDecompiledFunction().getC()
                header_lines = [
                    f"/* Program: {prog_path} */",
                    f"/* Function: {name} @ {addr_str} */",
                    f"/* Signature: {fn.getPrototypeString(True, False)} */",
                ]
                if plate:
                    header_lines.append("/* Notes:")
                    for line in str(plate).splitlines():
                        header_lines.append(f" * {line}")
                    header_lines.append(" */")

                file_name = f"{sanitize_filename(name)}_{addr_str}.c"
                (func_dir / file_name).write_text(
                    "\n".join(header_lines) + "\n\n" + c_code,
                    encoding="utf-8",
                )
                exported_functions.append((name, addr_str, f"functions/{file_name}"))

            decomp.dispose()

            # Export matching structs & enums
            if wanted_types or type_regex:
                dtm = program.getDataTypeManager()
                type_blocks: list[str] = [
                    f"/* Exported types from {prog_path} */",
                    "#pragma once",
                    "",
                ]
                for dt in dtm.getAllDataTypes():
                    dt_name = dt.getName()
                    if dt_name not in wanted_types and not (type_regex and type_regex.search(dt_name)):
                        continue
                    if isinstance(dt, GhidraStructure):
                        type_blocks.append(format_structure(dt))
                        type_blocks.append("")
                        exported_types.append(f"struct {dt_name}")
                    elif isinstance(dt, GhidraEnum):
                        type_blocks.append(format_enum(dt))
                        type_blocks.append("")
                        exported_types.append(f"enum {dt_name}")

                if exported_types:
                    (out_dir / "types.h").write_text("\n".join(type_blocks), encoding="utf-8")

    # Write INDEX.md
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    index_lines = [
        f"# Ghidra Export Index (`{args.project_name}`)",
        "",
        f"Generated: {now}",
        "",
        f"## Exported Functions ({len(exported_functions)})",
        "",
        "| Function | Address | File |",
        "| :--- | :--- | :--- |",
    ]
    for name, addr_str, rel_path in sorted(exported_functions):
        index_lines.append(f"| `{name}` | `{addr_str}` | [{rel_path}](./{rel_path}) |")

    if exported_types:
        index_lines.extend(
            [
                "",
                f"## Exported Types ({len(exported_types)})",
                "",
                "See [types.h](./types.h).",
                "",
            ]
        )
        for t in sorted(exported_types):
            index_lines.append(f"- `{t}`")

    (out_dir / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    print(
        f"[ok] Exported {len(exported_functions)} function(s) and "
        f"{len(exported_types)} type(s) to {out_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
