#!/usr/bin/env python3
"""Host CLI for building, checking, and previewing Markdown presentations via Dockerized engines."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
import deck_structure  # pylint: disable=wrong-import-position
import slidecast_pack  # pylint: disable=wrong-import-position

AGENTIC_ROOT = SCRIPT_DIR.parent.parent
ENGINES_DIR = SCRIPT_DIR / "engines"
DEFAULT_PRESENTATIONS_REL = Path("docs/presentations")
DEFAULT_SLIDECAST_REL = Path("output/slidecasts")
DEFAULT_CACHE_REL = Path(".cache/presentation")
SUPPORTED_FORMATS = {"pdf", "html", "pptx", "slidecast"}
ENGINE_ALLOWED_FORMATS: dict[str, set[str]] = {
    "marp": {"pdf", "html", "pptx", "slidecast"},
    "typst": {"slidecast"},
}
ENGINE_DEFAULT_FORMATS: dict[str, str] = {
    "marp": "pdf,html",
    "typst": "slidecast",
}
DEFAULT_DOCKER_TIMEOUT = 600
TIMEOUT_ENV_VAR = "PRESENTATION_DOCKER_TIMEOUT"

DOC_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")


def cli_invocation(project_root: Path) -> str:
    script = Path(__file__).resolve()
    try:
        return f"python3 {script.relative_to(project_root.resolve()).as_posix()}"
    except ValueError:
        return f"python3 {script.as_posix()}"


@dataclass(frozen=True)
class EngineSpec:
    name: str
    dockerfile_dir: Path
    default_image: str


def discover_engines() -> dict[str, EngineSpec]:
    engines: dict[str, EngineSpec] = {}
    if not ENGINES_DIR.is_dir():
        return engines
    for entry in sorted(ENGINES_DIR.iterdir()):
        if not entry.is_dir() or not (entry / "Dockerfile").is_file():
            continue
        name = entry.name.lower()
        env_key = f"PRESENTATION_{name.upper()}_IMAGE"
        default_img = os.environ.get(env_key, f"ghcr.io/oldienki/presentation-{name}:latest")
        engines[name] = EngineSpec(
            name=name,
            dockerfile_dir=entry,
            default_image=default_img,
        )
    return engines


def ensure_docker() -> None:
    if shutil.which("docker") is None:
        sys.exit("[error] 'docker' binary not found in PATH.")


def image_exists(image: str) -> bool:
    res = subprocess.run(
        ["docker", "image", "inspect", image],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return res.returncode == 0


def resolve_project_root(arg: str | None) -> Path:
    return Path(arg or ".").expanduser().resolve()


def resolve_manifest(project_root: Path, doc_ref: str) -> Path:
    """Resolve a doc name or path to its Presentation.toml."""
    direct = Path(doc_ref).expanduser()
    if direct.is_file() and direct.name == "Presentation.toml":
        return direct.resolve()
    if direct.is_dir() and (direct / "Presentation.toml").is_file():
        return (direct / "Presentation.toml").resolve()

    by_rel = project_root / doc_ref
    if by_rel.is_file() and by_rel.name == "Presentation.toml":
        return by_rel.resolve()
    if by_rel.is_dir() and (by_rel / "Presentation.toml").is_file():
        return (by_rel / "Presentation.toml").resolve()

    canonical = project_root / DEFAULT_PRESENTATIONS_REL / "src" / doc_ref / "Presentation.toml"
    if canonical.is_file():
        return canonical.resolve()

    sys.exit(
        f"[error] Presentation manifest not found for '{doc_ref}'. "
        f"Expected: {canonical}"
    )


def read_manifest_raw(manifest_path: Path) -> dict[str, Any]:
    try:
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        sys.exit(f"[error] Failed to parse {manifest_path}: {exc}")
    if not isinstance(data.get("presentation"), dict):
        sys.exit(f"[error] Missing [presentation] table in {manifest_path}")
    return data


def read_manifest_engine(manifest_path: Path) -> str:
    data = read_manifest_raw(manifest_path)
    return str(data["presentation"].get("engine") or "marp").lower()


def require_engine(engine_name: str, engines: dict[str, EngineSpec]) -> EngineSpec:
    if engine_name not in engines:
        avail = ", ".join(sorted(engines)) or "(none)"
        sys.exit(f"[error] Unknown presentation engine '{engine_name}'. Available: {avail}")
    return engines[engine_name]


def container_rel_path(path: Path, project_root: Path) -> str:
    try:
        rel = path.resolve().relative_to(project_root.resolve())
    except ValueError:
        sys.exit(
            f"[error] Path {path} is outside project root {project_root}; "
            "pass --project-root pointing to an ancestor directory."
        )
    return f"/workspace/repo/{rel.as_posix()}"


def resolve_docker_timeout(cli_timeout: int | None) -> int | None:
    raw = cli_timeout
    if raw is None:
        env_val = os.environ.get(TIMEOUT_ENV_VAR)
        if env_val is not None and env_val.strip():
            try:
                raw = int(env_val.strip())
            except ValueError:
                sys.exit(f"[error] Invalid {TIMEOUT_ENV_VAR}='{env_val}'; expected non-negative integer seconds.")
        else:
            raw = DEFAULT_DOCKER_TIMEOUT
    if raw < 0:
        sys.exit(f"[error] Invalid --timeout {raw}; expected non-negative integer seconds (0 disables).")
    return None if raw == 0 else raw


def run_engine_container(
    engine: EngineSpec,
    project_root: Path,
    manifest_path: Path,
    runner_args: list[str],
    *,
    image_override: str | None = None,
    port_publish: int | None = None,
    interactive: bool = False,
    timeout: int | None = DEFAULT_DOCKER_TIMEOUT,
) -> int:
    ensure_docker()
    image = image_override or engine.default_image
    if not image_exists(image):
        sys.exit(
            f"[error] Docker image '{image}' is not available locally.\n"
            f"Build it first with:\n"
            f"  {cli_invocation(project_root)} build-image --engine {engine.name}\n"
            f"or pull it with:\n"
            f"  docker pull {image}"
        )

    cache_dir = project_root / DEFAULT_CACHE_REL
    output_dir = project_root / DEFAULT_PRESENTATIONS_REL
    slidecast_dir = project_root / DEFAULT_SLIDECAST_REL
    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    slidecast_dir.mkdir(parents=True, exist_ok=True)

    cmd = ["docker", "run", "--rm", "--init"]
    if interactive:
        cmd.append("-it")
    if hasattr(os, "getuid") and hasattr(os, "getgid"):
        cmd.extend(["--user", f"{os.getuid()}:{os.getgid()}"])
    if port_publish is not None:
        cmd.extend(["-p", f"127.0.0.1:{port_publish}:{port_publish}"])

    cmd.extend(
        [
            "-v",
            f"{project_root}:/workspace/repo",
            "-e",
            "HOME=/tmp",
            image,
            "--manifest",
            container_rel_path(manifest_path, project_root),
            "--repo-root",
            "/workspace/repo",
            "--cache-dir",
            container_rel_path(cache_dir, project_root),
            "--output-dir",
            container_rel_path(output_dir, project_root),
            "--slidecast-dir",
            container_rel_path(slidecast_dir, project_root),
        ]
    )
    cmd.extend(runner_args)

    try:
        res = subprocess.run(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(
            f"[error] Presentation engine '{engine.name}' timed out after {timeout}s. "
            "Pass --timeout <seconds> (or 0 to disable).",
            file=sys.stderr,
        )
        return 124
    return res.returncode


def cmd_init(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    doc_name = args.doc_name.strip()
    if not DOC_NAME_RE.match(doc_name):
        sys.exit(
            f"[error] Invalid doc name '{doc_name}'. "
            "Use letters, digits, '.', '_' or '-' starting with an alphanumeric character."
        )

    engines = discover_engines()
    engine_name = args.engine.lower()
    require_engine(engine_name, engines)

    src_dir = project_root / DEFAULT_PRESENTATIONS_REL / "src" / doc_name
    if src_dir.exists() and not args.force:
        sys.exit(f"[error] Presentation directory already exists: {src_dir} (use --force to overwrite)")

    formats_raw = args.formats if args.formats is not None else ENGINE_DEFAULT_FORMATS.get(engine_name, "pdf,html")
    formats = [f.strip().lower() for f in formats_raw.split(",") if f.strip()]
    if not formats:
        sys.exit("[error] --formats must specify at least one format (e.g. pdf,html or slidecast)")
    invalid_fmts = [f for f in formats if f not in SUPPORTED_FORMATS]
    if invalid_fmts:
        sys.exit(
            f"[error] Unsupported format(s): {', '.join(invalid_fmts)} "
            f"(supported: {', '.join(sorted(SUPPORTED_FORMATS))})"
        )
    allowed_for_engine = ENGINE_ALLOWED_FORMATS.get(engine_name, SUPPORTED_FORMATS)
    disallowed = [f for f in formats if f not in allowed_for_engine]
    if disallowed:
        hint = " Use --engine marp for pdf/html/pptx." if engine_name == "typst" else ""
        sys.exit(
            f"[error] Engine '{engine_name}' does not support format(s): {', '.join(disallowed)} "
            f"(allowed: {', '.join(sorted(allowed_for_engine))}).{hint}"
        )

    title = args.title or doc_name.replace("-", " ").replace("_", " ").title()
    subtitle = args.subtitle or ""
    author = args.author or ""
    lang = args.lang

    (src_dir / "assets").mkdir(parents=True, exist_ok=True)
    (src_dir / "assets" / ".gitkeep").write_text("", encoding="utf-8")

    themes_section = (
        '\n[themes]\nlight = "clean-light"\ndark = "technical-dark"\n'
        if "slidecast" in formats
        else ""
    )
    if engine_name == "marp":
        engine_section = "\n[engine.marp]\nhtml = true\n"
    elif engine_name == "typst":
        engine_section = "\n[engine.typst]\n"
    else:
        engine_section = ""
    formats_toml = ", ".join(json.dumps(f) for f in formats)
    manifest_text = (
        "[presentation]\n"
        f"title = {json.dumps(title, ensure_ascii=False)}\n"
        f"subtitle = {json.dumps(subtitle, ensure_ascii=False)}\n"
        f"author = {json.dumps(author, ensure_ascii=False)}\n"
        f"lang = {json.dumps(lang)}\n"
        f"engine = {json.dumps(engine_name)}\n"
        f"theme = {json.dumps(args.theme)}\n"
        'aspect_ratio = "16:9"\n'
        f"formats = [{formats_toml}]\n"
        "paginate = true\n"
        f"footer = {json.dumps(title, ensure_ascii=False)}\n"
        "title_slide = true\n"
        "section_slides = false\n"
        f"{themes_section}"
        "\n"
        "[mermaid]\n"
        'theme = "auto"\n'
        f"{engine_section}"
        "\n"
        "[[segments]]\n"
        'file = "intro.md"\n'
        'title = "Overview"\n'
        "\n"
        "[[segments]]\n"
        'file = "scenario.md"\n'
        'title = "Walkthrough"\n'
    )
    (src_dir / "Presentation.toml").write_text(manifest_text, encoding="utf-8")

    intro_md = (
        "# Problem & Goal\n\n"
        "- State the core engineering problem in one concise bullet.\n"
        "- Highlight the key constraint that shapes the architecture.\n"
        "- Show what the audience will take away from this deck.\n\n"
        '<div class="callout">\n'
        "<strong>Key takeaway:</strong> Keep each slide focused on one clear idea; put narration in speaker notes.\n"
        "</div>\n\n"
        "<!-- Speaker notes: expand on context, motivation, and metrics here. -->\n"
    )
    (src_dir / "intro.md").write_text(intro_md, encoding="utf-8")

    scenario_md = (
        '<span class="badge">Scenario • Step 1 / 2</span>\n\n'
        "# Architecture Flow\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        "    A[Input] --> B[Processor]\n"
        "    B --> C[Output]\n"
        "    classDef active fill:#1d5fd6,color:#ffffff,stroke:#0f2752,stroke-width:2px;\n"
        "    class A active;\n"
        "```\n\n"
        "<!-- Speaker notes: walk through Step 1 before advancing to Step 2. -->\n\n"
        "---\n\n"
        '<span class="badge">Scenario • Step 2 / 2</span>\n\n'
        "# Architecture Flow — Processing\n\n"
        "```mermaid\n"
        "flowchart LR\n"
        "    A[Input] --> B[Processor]\n"
        "    B --> C[Output]\n"
        "    classDef active fill:#1d5fd6,color:#ffffff,stroke:#0f2752,stroke-width:2px;\n"
        "    class B active;\n"
        "```\n\n"
        "<!-- Speaker notes: highlight what changed from Step 1 to Step 2. -->\n"
    )
    (src_dir / "scenario.md").write_text(scenario_md, encoding="utf-8")

    rel_src = src_dir.relative_to(project_root)
    print(f"[ok] Initialized presentation: {rel_src}")
    print(f"  Manifest: {rel_src / 'Presentation.toml'}")
    print(f"  Next:     {cli_invocation(project_root)} check {doc_name}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    src_root = project_root / DEFAULT_PRESENTATIONS_REL / "src"
    out_root = project_root / DEFAULT_PRESENTATIONS_REL

    if not src_root.is_dir():
        print(f"[info] No presentations directory found at {src_root}")
        return 0

    manifests = sorted(src_root.glob("*/Presentation.toml"))
    if not manifests:
        print(f"[info] No presentations found in {src_root}")
        return 0

    for mf in manifests:
        doc_name = mf.parent.name
        data = read_manifest_raw(mf)
        pres = data["presentation"]
        engine = str(pres.get("engine") or "marp")
        fmts = pres.get("formats") or [pres.get("format", "pdf")]
        segs = data.get("segments") or []
        enabled_segs = sum(
            1 for s in segs if (isinstance(s, str) or bool(s.get("enabled", True)))
        )
        slidecast_root = project_root / DEFAULT_SLIDECAST_REL
        built = [
            f
            for f in fmts
            if (
                (slidecast_root / doc_name / "slidecast.json").is_file()
                if f == "slidecast"
                else (out_root / f"{doc_name}.{f}").is_file()
            )
        ]
        built_str = ", ".join(built) if built else "not built"
        print(
            f"- {doc_name}: engine={engine}, formats={','.join(fmts)}, "
            f"segments={enabled_segs}/{len(segs)}, built=[{built_str}]"
        )
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    manifest_path = resolve_manifest(project_root, args.doc_name)
    engines = discover_engines()
    engine = require_engine(read_manifest_engine(manifest_path), engines)

    runner_py = engine.dockerfile_dir / "runner.py"
    if args.static_only and runner_py.is_file():
        # Run static checks directly on host with zero Docker overhead
        cmd = [
            sys.executable,
            str(runner_py),
            "--manifest",
            str(manifest_path),
            "--repo-root",
            str(project_root),
            "--cache-dir",
            str(project_root / DEFAULT_CACHE_REL),
            "--output-dir",
            str(project_root / DEFAULT_PRESENTATIONS_REL),
            "--slidecast-dir",
            str(project_root / DEFAULT_SLIDECAST_REL),
            "--action",
            "check",
            "--static-only",
        ]
        if args.variant:
            cmd.extend(["--variant", args.variant])
        if args.segment:
            cmd.extend(["--segment", args.segment])
        if args.theme and args.theme != "default":
            cmd.extend(["--theme", args.theme])
        if args.strict:
            cmd.append("--strict")
        return subprocess.run(cmd).returncode

    runner_args = ["--action", "check"]
    if args.variant:
        runner_args.extend(["--variant", args.variant])
    if args.segment:
        runner_args.extend(["--segment", args.segment])
    if args.theme and args.theme != "default":
        runner_args.extend(["--theme", args.theme])
    if args.static_only:
        runner_args.append("--static-only")
    if args.strict:
        runner_args.append("--strict")
    return run_engine_container(
        engine,
        project_root,
        manifest_path,
        runner_args,
        image_override=args.image,
        timeout=resolve_docker_timeout(args.timeout),
    )


def cmd_preview(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    manifest_path = resolve_manifest(project_root, args.doc_name)
    engines = discover_engines()
    engine = require_engine(read_manifest_engine(manifest_path), engines)

    runner_args = ["--action", "preview"]
    if args.variant:
        runner_args.extend(["--variant", args.variant])
    if args.segment:
        runner_args.extend(["--segment", args.segment])
    if args.theme and args.theme != "default":
        runner_args.extend(["--theme", args.theme])

    return run_engine_container(
        engine,
        project_root,
        manifest_path,
        runner_args,
        image_override=args.image,
        timeout=resolve_docker_timeout(args.timeout),
    )


def cmd_check_parity(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    master_manifest = resolve_manifest(project_root, args.master)
    localized_manifests = [resolve_manifest(project_root, loc) for loc in args.localized]

    try:
        errors, warnings = deck_structure.check_deck_parity(
            master_manifest,
            localized_manifests,
            variant=args.variant,
        )
    except (OSError, ValueError, tomllib.TOMLDecodeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    print(
        f"[check-parity] master={master_manifest.parent.name}, "
        f"localized={len(localized_manifests)}, "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
    )
    for w in warnings:
        print(f"  [warn] {w}")
    for e in errors:
        print(f"  [error] {e}")

    if errors or (args.strict and warnings):
        return 1
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    engines = discover_engines()

    if args.all:
        src_root = project_root / DEFAULT_PRESENTATIONS_REL / "src"
        manifests = sorted(src_root.glob("*/Presentation.toml")) if src_root.is_dir() else []
        if not manifests:
            print(f"[info] No presentations found in {src_root}")
            return 0
    else:
        if not args.doc_name:
            sys.exit("[error] Provide <doc_name> or pass --all")
        manifests = [resolve_manifest(project_root, args.doc_name)]

    rc = 0
    for mf in manifests:
        engine = require_engine(read_manifest_engine(mf), engines)
        runner_args = ["--action", "build"]
        if args.variant:
            runner_args.extend(["--variant", args.variant])
        if args.formats:
            runner_args.extend(["--formats", args.formats])
        if args.slidecast_format:
            runner_args.extend(["--slidecast-format", args.slidecast_format])
        if args.force:
            runner_args.append("--force")
        res = run_engine_container(
            engine,
            project_root,
            mf,
            runner_args,
            image_override=args.image,
            timeout=resolve_docker_timeout(args.timeout),
        )
        if res != 0:
            rc = res
    return rc


def cmd_pack(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    try:
        bundle_dirs = [
            slidecast_pack.resolve_bundle_dir(t, project_root=project_root, kind="presentation")
            for t in args.targets
        ]
        pack_id = slidecast_pack.resolve_pack_id(bundle_dirs, pack_id=args.name)
        if args.out:
            raw_out = Path(args.out)
            out_path = raw_out if raw_out.is_absolute() else (project_root / raw_out)
        else:
            out_path = project_root / DEFAULT_SLIDECAST_REL / f"{pack_id}.slidecast.json"

        result = slidecast_pack.pack_slidecast(
            bundle_dirs,
            out_path=out_path,
            pack_id=pack_id,
            default_lang=args.default_lang,
            write_viewer=not args.no_viewer,
            embed_audio=bool(args.embed_audio),
        )
    except (OSError, ValueError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1

    for warn in result.warnings:
        print(f"  [warn] {warn}")
    print(
        f"[ok] Packed SLIDECAST ({result.slide_format}, {result.slide_count} slide(s), "
        f"langs={','.join(result.langs)}, default={result.default_lang}): {result.pack_path}"
    )
    if result.viewer_path:
        print(f"  Viewer: {result.viewer_path}")
    if result.copied_assets:
        print(f"  Assets: {len(result.copied_assets)} file(s) copied beside pack")
    return 0


def cmd_watch(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    manifest_path = resolve_manifest(project_root, args.doc_name)
    engines = discover_engines()
    engine = require_engine(read_manifest_engine(manifest_path), engines)
    if engine.name == "typst":
        sys.exit(
            "[error] 'watch' is not supported by the 'typst' engine "
            "(use 'preview' or 'build', or switch to engine = 'marp' for live watch)."
        )

    runner_args = ["--action", "watch", "--port", str(args.port)]
    if args.variant:
        runner_args.extend(["--variant", args.variant])

    return run_engine_container(
        engine,
        project_root,
        manifest_path,
        runner_args,
        image_override=args.image,
        port_publish=args.port,
        interactive=sys.stdin.isatty(),
        timeout=None,
    )


def cmd_build_image(args: argparse.Namespace) -> int:
    ensure_docker()
    engines = discover_engines()
    if args.engine == "all":
        if args.image:
            sys.exit("[error] --image cannot be combined with --engine all")
        targets = list(engines.values())
    else:
        targets = [require_engine(args.engine.lower(), engines)]

    for eng in targets:
        image = args.image or eng.default_image
        # Build context is tools/presentation/ so Dockerfiles can COPY shared deck_structure.py
        cmd = [
            "docker",
            "build",
            "-t",
            image,
            "-f",
            str(eng.dockerfile_dir / "Dockerfile"),
            str(SCRIPT_DIR),
        ]
        if args.no_cache:
            cmd.insert(2, "--no-cache")
        print(f"[build-image] Building '{eng.name}' -> {image}")
        res = subprocess.run(cmd)
        if res.returncode != 0:
            return res.returncode
        print(f"[ok] Built Docker image: {image}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Build, check, and preview Markdown presentations via Dockerized engines."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Scaffold a new presentation under docs/presentations/src/<doc-name>/")
    p_init.add_argument("doc_name", help="Presentation folder / output stem (e.g. system-architecture)")
    p_init.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_init.add_argument("--title", default=None, help="Presentation title")
    p_init.add_argument("--subtitle", default="", help="Presentation subtitle")
    p_init.add_argument("--author", default="", help="Author name")
    p_init.add_argument("--lang", default="en", help="Document language code (default: en)")
    p_init.add_argument("--engine", default="marp", help="Rendering engine (default: marp)")
    p_init.add_argument("--theme", default="clean-light", help="Theme name (clean-light, technical-dark, or .css)")
    p_init.add_argument("--formats", default=None, help="Comma-separated output formats (default: pdf,html for marp; slidecast for typst)")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing directory")
    p_init.set_defaults(func=cmd_init)

    p_list = sub.add_parser("list", help="List presentations in docs/presentations/src/")
    p_list.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_list.set_defaults(func=cmd_list)

    p_check = sub.add_parser("check", help="Validate manifest, assets, slide density, and headless overflow")
    p_check.add_argument("doc_name", help="Presentation name or path")
    p_check.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_check.add_argument("--variant", default=None, help="Optional variant defined in Presentation.toml")
    p_check.add_argument("--segment", default=None, help="Check only a single segment file")
    p_check.add_argument("--theme", default="default", choices=["default", "light", "dark", "all"], help="Theme selection (default: single theme, or all when slidecast is enabled)")
    p_check.add_argument("--static-only", action="store_true", help="Run host-only static lint without Docker")
    p_check.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    p_check.add_argument("--image", default=None, help="Override engine Docker image")
    p_check.add_argument("--timeout", type=int, default=None, help="Docker timeout in seconds (0 disables)")
    p_check.set_defaults(func=cmd_check)

    p_parity = sub.add_parser("check-parity", help="Verify 1:1 structural parity across localized decks (host-only, no Docker)")
    p_parity.add_argument("master", help="Master presentation name or path")
    p_parity.add_argument("localized", nargs="+", help="One or more localized presentation names or paths")
    p_parity.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_parity.add_argument("--variant", default=None, help="Optional variant defined in Presentation.toml")
    p_parity.add_argument("--strict", action="store_true", help="Treat missing master metadata or matching lang as errors")
    p_parity.set_defaults(func=cmd_check_parity)

    p_prev = sub.add_parser("preview", help="Render slides to PNG images in .cache/presentation/ for visual review")
    p_prev.add_argument("doc_name", help="Presentation name or path")
    p_prev.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_prev.add_argument("--variant", default=None, help="Optional variant defined in Presentation.toml")
    p_prev.add_argument("--segment", default=None, help="Render only a single segment file (fast iteration)")
    p_prev.add_argument("--theme", default="default", choices=["default", "light", "dark", "all"], help="Theme selection (default: single theme, or all when slidecast is enabled)")
    p_prev.add_argument("--image", default=None, help="Override engine Docker image")
    p_prev.add_argument("--timeout", type=int, default=None, help="Docker timeout in seconds (0 disables)")
    p_prev.set_defaults(func=cmd_preview)

    p_build = sub.add_parser("build", help="Build final read-only outputs into docs/presentations/<doc-name>.<ext>")
    p_build.add_argument("doc_name", nargs="?", default=None, help="Presentation name or path")
    p_build.add_argument("--all", action="store_true", help="Build all presentations under docs/presentations/src/")
    p_build.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_build.add_argument("--variant", default=None, help="Optional variant defined in Presentation.toml")
    p_build.add_argument("--formats", default=None, help="Override comma-separated formats (pdf,html,pptx,slidecast)")
    p_build.add_argument(
        "--slidecast-format",
        default=None,
        choices=["auto", "html", "svg"],
        help="Override slidecast slide format for Typst engine (default: html for Markdown decks, svg for native .typ)",
    )
    p_build.add_argument("--force", action="store_true", help="Rebuild even if input hash is unchanged")
    p_build.add_argument("--image", default=None, help="Override engine Docker image")
    p_build.add_argument("--timeout", type=int, default=None, help="Docker timeout in seconds (0 disables)")
    p_build.set_defaults(func=cmd_build)

    p_pack = sub.add_parser(
        "pack",
        help="Pack 1-N localized slidecast bundles into one portable .slidecast.json + HTML viewer (no Docker)",
    )
    p_pack.add_argument("targets", nargs="+", help="One or more slidecast slugs or bundle directory paths")
    p_pack.add_argument("--name", default=None, help="Output pack identifier (default: derived from first bundle)")
    p_pack.add_argument("--default-lang", default=None, help="Default language code (default: first bundle lang)")
    p_pack.add_argument("--out", default=None, help="Output .slidecast.json path (default: output/slidecasts/<name>.slidecast.json)")
    p_pack.add_argument("--no-viewer", action="store_true", help="Skip generating sibling <name>.preview.html viewer")
    p_pack.add_argument(
        "--embed-audio",
        action="store_true",
        help="Inline base64 audio data URIs into <name>.preview.html for single-file sharing",
    )
    p_pack.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_pack.set_defaults(func=cmd_pack)

    p_watch = sub.add_parser("watch", help="Run live preview server on localhost")
    p_watch.add_argument("doc_name", help="Presentation name or path")
    p_watch.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_watch.add_argument("--variant", default=None, help="Optional variant defined in Presentation.toml")
    p_watch.add_argument("--port", type=int, default=8080, help="Localhost port (default: 8080)")
    p_watch.add_argument("--image", default=None, help="Override engine Docker image")
    p_watch.set_defaults(func=cmd_watch)

    p_img = sub.add_parser("build-image", help="Build the Docker image for a presentation engine")
    p_img.add_argument("--engine", default="marp", help="Engine name or 'all' (default: marp)")
    p_img.add_argument("--image", default=None, help="Custom image tag")
    p_img.add_argument("--no-cache", action="store_true", help="Pass --no-cache to docker build")
    p_img.set_defaults(func=cmd_build_image)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
