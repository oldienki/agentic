#!/usr/bin/env python3
"""Host CLI for authoring, checking, previewing, and building local TTS Deep Dive episodes."""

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
AGENTIC_ROOT = SCRIPT_DIR.parent.parent
ENGINES_DIR = SCRIPT_DIR / "engines"
DEFAULT_SRC_REL = Path("docs/deepdives/src")
DEFAULT_OUTPUT_REL = Path("output/deepdives")
DEFAULT_SLIDECAST_SRC_REL = Path("output/slidecasts")
DEFAULT_CACHE_REL = Path(".cache/deepdive")
SUPPORTED_FORMATS = {"mp3", "opus", "wav", "mp4", "slidecast"}
DEFAULT_DOCKER_TIMEOUT = 1800
TIMEOUT_ENV_VAR = "DEEPDIVE_DOCKER_TIMEOUT"
MODELS_DIR_ENV_VAR = "DEEPDIVE_MODELS_DIR"
CONTAINER_MODELS_DIR = "/opt/deepdive/models-cache"

SLUG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]*$")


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
        env_key = f"DEEPDIVE_{name.upper()}_IMAGE"
        default_img = os.environ.get(env_key, f"ghcr.io/oldienki/deepdive-{name}:latest")
        engines[name] = EngineSpec(
            name=name,
            dockerfile_dir=entry,
            default_image=default_img,
        )
    return engines


def cli_invocation(project_root: Path) -> str:
    script = Path(__file__).resolve()
    try:
        return f"python3 {script.relative_to(project_root.resolve()).as_posix()}"
    except ValueError:
        return f"python3 {script.as_posix()}"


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


def resolve_manifest(project_root: Path, slug_ref: str) -> Path:
    direct = Path(slug_ref).expanduser()
    if direct.is_file() and direct.name == "DeepDive.toml":
        return direct.resolve()
    if direct.is_dir() and (direct / "DeepDive.toml").is_file():
        return (direct / "DeepDive.toml").resolve()

    by_rel = project_root / slug_ref
    if by_rel.is_file() and by_rel.name == "DeepDive.toml":
        return by_rel.resolve()
    if by_rel.is_dir() and (by_rel / "DeepDive.toml").is_file():
        return (by_rel / "DeepDive.toml").resolve()

    canonical = project_root / DEFAULT_SRC_REL / slug_ref / "DeepDive.toml"
    if canonical.is_file():
        return canonical.resolve()

    sys.exit(f"[error] DeepDive manifest not found for '{slug_ref}'. Expected: {canonical}")


def read_manifest_raw(manifest_path: Path) -> dict[str, Any]:
    try:
        data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as exc:
        sys.exit(f"[error] Failed to parse {manifest_path}: {exc}")
    if not isinstance(data.get("deepdive"), dict):
        sys.exit(f"[error] Missing [deepdive] table in {manifest_path}")
    return data


def read_manifest_engine(manifest_path: Path) -> str:
    data = read_manifest_raw(manifest_path)
    return str(data["deepdive"].get("engine") or "kokoro").lower()


def read_manifest_output_dir(project_root: Path, manifest_path: Path) -> Path:
    data = read_manifest_raw(manifest_path)
    rel = str(data["deepdive"].get("output_dir") or DEFAULT_OUTPUT_REL.as_posix())
    out = (project_root / rel).resolve()
    try:
        out.relative_to(project_root.resolve())
    except ValueError:
        sys.exit(f"[error] output_dir '{rel}' escapes project root {project_root}")
    return out


def read_manifest_presentation(manifest_path: Path) -> str:
    data = read_manifest_raw(manifest_path)
    return str(data["deepdive"].get("presentation") or "").strip()


def read_manifest_formats(manifest_path: Path) -> list[str]:
    data = read_manifest_raw(manifest_path)
    dd = data["deepdive"]
    raw_formats = dd.get("formats")
    if isinstance(raw_formats, list) and raw_formats:
        return [str(f).lower() for f in raw_formats]
    return [str(dd.get("format", "mp3")).lower()]


def _validate_presentation_name(presentation_name: str) -> None:
    if not SLUG_RE.match(presentation_name):
        sys.exit(
            f"[error] Invalid presentation name '{presentation_name}' in DeepDive.toml. "
            "Use letters, digits, '.', '_' or '-' starting with an alphanumeric character."
        )


def ensure_presentation_slides(project_root: Path, presentation_name: str) -> None:
    """Ensure slide PNGs + manifest.json are rendered and fresh for a linked presentation."""
    _validate_presentation_name(presentation_name)
    pres_src = project_root / "docs" / "presentations" / "src" / presentation_name
    if not (pres_src / "Presentation.toml").is_file():
        sys.exit(
            f"[error] Linked presentation '{presentation_name}' not found at {pres_src}"
        )

    manifest_json = (
        project_root / ".cache" / "presentation" / presentation_name / "slides" / "manifest.json"
    )
    needs_render = not manifest_json.is_file()
    if not needs_render:
        manifest_mtime = manifest_json.stat().st_mtime
        for p in pres_src.rglob("*"):
            if p.is_file() and p.stat().st_mtime > manifest_mtime:
                needs_render = True
                break

    if not needs_render:
        return

    pres_cli = AGENTIC_ROOT / "tools" / "presentation" / "presentation.py"
    if not pres_cli.is_file():
        sys.exit(f"[error] Presentation CLI not found: {pres_cli}")
    print(f"[slides] Rendering slide previews for presentation '{presentation_name}'...")
    res = subprocess.run(
        [
            sys.executable,
            str(pres_cli),
            "preview",
            presentation_name,
            "--project-root",
            str(project_root),
        ]
    )
    if res.returncode != 0:
        sys.exit(f"[error] Failed to render presentation slides for '{presentation_name}'")


def ensure_presentation_slidecast(project_root: Path, presentation_name: str) -> None:
    """Ensure a dual-theme slidecast bundle is built and fresh for a linked presentation."""
    _validate_presentation_name(presentation_name)
    pres_src = project_root / "docs" / "presentations" / "src" / presentation_name
    if not (pres_src / "Presentation.toml").is_file():
        sys.exit(
            f"[error] Linked presentation '{presentation_name}' not found at {pres_src}"
        )

    slidecast_json = project_root / DEFAULT_SLIDECAST_SRC_REL / presentation_name / "slidecast.json"
    needs_build = not slidecast_json.is_file()
    if not needs_build:
        bundle_mtime = slidecast_json.stat().st_mtime
        for p in pres_src.rglob("*"):
            if p.is_file() and p.stat().st_mtime > bundle_mtime:
                needs_build = True
                break

    if not needs_build:
        return

    pres_cli = AGENTIC_ROOT / "tools" / "presentation" / "presentation.py"
    if not pres_cli.is_file():
        sys.exit(f"[error] Presentation CLI not found: {pres_cli}")
    print(f"[slides] Building slidecast bundle for presentation '{presentation_name}'...")
    res = subprocess.run(
        [
            sys.executable,
            str(pres_cli),
            "build",
            presentation_name,
            "--formats",
            "slidecast",
            "--project-root",
            str(project_root),
        ]
    )
    if res.returncode != 0:
        sys.exit(f"[error] Failed to build presentation slidecast for '{presentation_name}'")


def require_engine(engine_name: str, engines: dict[str, EngineSpec]) -> EngineSpec:
    if engine_name not in engines:
        avail = ", ".join(sorted(engines)) or "(none)"
        sys.exit(f"[error] Unknown deepdive engine '{engine_name}'. Available: {avail}")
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


def resolve_models_cache_dir() -> Path:
    """Resolve persistent host directory for external TTS model weights (~/.cache/deepdive/models)."""
    override = os.environ.get(MODELS_DIR_ENV_VAR, "").strip()
    if override:
        return Path(override).expanduser().resolve()
    xdg = os.environ.get("XDG_CACHE_HOME", "").strip()
    base = Path(xdg).expanduser() if xdg else (Path.home() / ".cache")
    return (base / "deepdive" / "models").resolve()


def run_engine_container(
    engine: EngineSpec,
    project_root: Path,
    manifest_path: Path,
    runner_args: list[str],
    *,
    image_override: str | None = None,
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
    output_dir = read_manifest_output_dir(project_root, manifest_path)
    models_dir = resolve_models_cache_dir()
    cache_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    models_dir.mkdir(parents=True, exist_ok=True)

    cmd = ["docker", "run", "--rm", "--init"]
    if hasattr(os, "getuid") and hasattr(os, "getgid"):
        cmd.extend(["--user", f"{os.getuid()}:{os.getgid()}"])

    cmd.extend(
        [
            "-v",
            f"{project_root}:/workspace/repo",
            "-v",
            f"{models_dir}:{CONTAINER_MODELS_DIR}",
            "-e",
            "HOME=/tmp",
            "-e",
            f"DEEPDIVE_MODELS_DIR={CONTAINER_MODELS_DIR}",
        ]
    )
    for passthrough_env in ("COSYVOICE_WORKERS", "COSYVOICE_THREADS"):
        val = os.environ.get(passthrough_env, "").strip()
        if val:
            cmd.extend(["-e", f"{passthrough_env}={val}"])

    cmd.extend(
        [
            image,
            "--manifest",
            container_rel_path(manifest_path, project_root),
            "--repo-root",
            "/workspace/repo",
            "--cache-dir",
            container_rel_path(cache_dir, project_root),
            "--output-dir",
            container_rel_path(output_dir, project_root),
        ]
    )
    cmd.extend(runner_args)

    try:
        res = subprocess.run(cmd, timeout=timeout)
    except subprocess.TimeoutExpired:
        print(
            f"[error] DeepDive engine '{engine.name}' timed out after {timeout}s. "
            "Pass --timeout <seconds> (or 0 to disable).",
            file=sys.stderr,
        )
        return 124
    return res.returncode


def default_voices_toml(engine_name: str, lang: str, speakers: int = 2) -> str:
    if speakers not in (2, 3):
        raise ValueError(f"Unsupported speaker count '{speakers}' (expected 2 or 3)")
    if engine_name == "cosyvoice":
        lines = [
            '"Оксана" = { voice = "ru_sofia", speed = 1.0, role = "Ведущая" }',
            '"Евгений" = { voice = "ru_filip", speed = 1.0, role = "Эксперт" }',
        ]
        if speakers == 3:
            lines.append('"Виктор" = { voice = "ru_ludvig", speed = 1.0, role = "Скептик" }')
        return "\n".join(lines) + "\n"
    if engine_name == "silero":
        lines = [
            '"Оксана" = { voice = "xenia", speed = 1.0, role = "Ведущая" }',
            '"Евгений" = { voice = "eugene", speed = 1.0, role = "Эксперт" }',
        ]
        if speakers == 3:
            lines.append('"Айдар" = { voice = "aidar", speed = 1.0, role = "Скептик" }')
        return "\n".join(lines) + "\n"
    if engine_name == "piper":
        if lang == "ru":
            lines = [
                '"Оксана" = { voice = "ru_RU-irina-medium", speed = 1.0, role = "Ведущая" }',
                '"Евгений" = { voice = "ru_RU-dmitri-medium", speed = 1.0, role = "Эксперт" }',
            ]
            if speakers == 3:
                lines.append('"Денис" = { voice = "ru_RU-denis-medium", speed = 1.0, role = "Скептик" }')
            return "\n".join(lines) + "\n"
        lines = [
            'Hannah = { voice = "en_US-lessac-medium", speed = 1.0, role = "Host" }',
            'Michael = { voice = "en_US-ryan-medium", speed = 1.0, role = "Expert" }',
        ]
        if speakers == 3:
            lines.append('Sam = { voice = "en_US-amy-medium", speed = 1.0, role = "Skeptic" }')
        return "\n".join(lines) + "\n"
    if lang == "es":
        lines = [
            'Blanca = { voice = "ef_dora:0.65+af_bella:0.35", speed = 1.06, role = "Anfitriona" }',
            'Alejandro = { voice = "em_alex", speed = 1.08, role = "Experto" }',
        ]
        if speakers == 3:
            lines.append('Mateo = { voice = "em_santa", speed = 1.06, role = "Escéptico" }')
        return "\n".join(lines) + "\n"
    # Default: kokoro (natural English multi-speaker)
    lines = [
        'Hannah = { voice = "af_heart", speed = 1.12, role = "Host" }',
        'Michael = { voice = "am_michael", speed = 1.18, role = "Expert" }',
    ]
    if speakers == 3:
        lines.append('Sam = { voice = "am_adam", speed = 1.14, role = "Skeptic" }')
    return "\n".join(lines) + "\n"


def _starter_intro_md(engine_name: str, lang: str, speakers: int) -> str:
    if lang == "ru":
        if engine_name == "piper":
            third = "Денис"
        elif engine_name == "silero":
            third = "Айдар"
        else:
            third = "Виктор"
        body = (
            "# Вступление\n\n"
            "**Оксана:** Привет, я Оксана! Сегодня разберём основную идею этого материала и посмотрим, как всё устроено на практике.\n\n"
            "**Евгений:** Привет, Оксана! А я дополню картину деталями из документации и исходного кода проекта.\n"
        )
        if speakers == 3:
            body += f"\n**{third}:** А я проверю слабые места и пограничные сценарии, где решение может дать сбой.\n"
        return body
    if lang == "es":
        body = (
            "# Introducción\n\n"
            "**Blanca:** ¡Hola, soy Blanca! Hoy recorremos la idea principal de este tema y por qué importa en la práctica.\n\n"
            "**Alejandro:** Hola, Blanca. Yo aportaré los detalles técnicos directamente desde la documentación y el código fuente.\n"
        )
        if speakers == 3:
            body += "\n**Mateo:** Y yo pondré a prueba los compromisos y casos límite cuando el sistema escala.\n"
        return body
    body = (
        "# Opening\n\n"
        "**Hannah:** Hi, I'm Hannah! Today we are walking through the core idea behind this topic and why it matters in practice.\n\n"
        "**Michael:** Hey Hannah! I will fill in the concrete mechanics and trade-offs straight from the project docs and source code.\n"
    )
    if speakers == 3:
        body += "\n**Sam:** And I will push back on every assumption and ask what breaks when the workload scales.\n"
    return body


def cmd_init(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    slug = args.slug.strip()
    if not SLUG_RE.match(slug):
        sys.exit(
            f"[error] Invalid slug '{slug}'. "
            "Use letters, digits, '.', '_' or '-' starting with an alphanumeric character."
        )

    engines = discover_engines()
    lang = args.lang.lower()
    engine_name = (args.engine or ("cosyvoice" if lang == "ru" else "kokoro")).lower()
    require_engine(engine_name, engines)

    formats = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
    if not formats:
        sys.exit("[error] --formats must specify at least one format (e.g. mp3)")
    invalid_fmts = [f for f in formats if f not in SUPPORTED_FORMATS]
    if invalid_fmts:
        sys.exit(
            f"[error] Unsupported format(s): {', '.join(invalid_fmts)} "
            f"(supported: {', '.join(sorted(SUPPORTED_FORMATS))})"
        )

    src_dir = project_root / DEFAULT_SRC_REL / slug
    if src_dir.exists() and not args.force:
        sys.exit(f"[error] DeepDive directory already exists: {src_dir} (use --force to overwrite)")
    src_dir.mkdir(parents=True, exist_ok=True)

    title = args.title or slug.replace("-", " ").replace("_", " ").title()
    subtitle = args.subtitle or ""
    author = args.author or ""
    speakers = int(getattr(args, "speakers", 2))
    if speakers not in (2, 3):
        sys.exit(f"[error] --speakers must be 2 or 3 (got {speakers})")
    formats_toml = ", ".join(json.dumps(f) for f in formats)
    voices_block = default_voices_toml(engine_name, lang, speakers=speakers)
    pres_slug = (getattr(args, "presentation", "") or "").strip()
    pres_line = f"presentation = {json.dumps(pres_slug)}\n" if pres_slug else ""

    manifest_text = (
        "[deepdive]\n"
        f"title = {json.dumps(title, ensure_ascii=False)}\n"
        f"subtitle = {json.dumps(subtitle, ensure_ascii=False)}\n"
        f"author = {json.dumps(author, ensure_ascii=False)}\n"
        f"lang = {json.dumps(lang)}\n"
        f"engine = {json.dumps(engine_name)}\n"
        f"formats = [{formats_toml}]\n"
        f"{pres_line}"
        f'output_dir = "{DEFAULT_OUTPUT_REL.as_posix()}"\n'
        "turn_pause_ms = 150\n"
        "same_speaker_pause_ms = 80\n"
        "segment_pause_ms = 550\n"
        "normalize_loudness = true\n"
        "\n"
        "[voices]\n"
        f"{voices_block}"
        "\n"
        "[pronunciation]\n"
        '"CLI" = "C-L-I"\n'
        "\n"
        "[[segments]]\n"
        'file = "intro.md"\n'
        'title = "Opening"\n'
    )
    (src_dir / "DeepDive.toml").write_text(manifest_text, encoding="utf-8")

    intro_md = _starter_intro_md(engine_name, lang, speakers)
    (src_dir / "intro.md").write_text(intro_md, encoding="utf-8")

    rel_src = src_dir.relative_to(project_root)
    print(f"[ok] Initialized deep dive: {rel_src}")
    print(f"  Manifest: {rel_src / 'DeepDive.toml'}")
    print(f"  Next:     {cli_invocation(project_root)} check {slug}")
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    src_root = project_root / DEFAULT_SRC_REL
    if not src_root.is_dir():
        print(f"[info] No deep dives directory found at {src_root}")
        return 0
    manifests = sorted(src_root.glob("*/DeepDive.toml"))
    if not manifests:
        print(f"[info] No deep dives found in {src_root}")
        return 0

    for mf in manifests:
        slug = mf.parent.name
        data = read_manifest_raw(mf)
        dd = data["deepdive"]
        engine = str(dd.get("engine") or "kokoro")
        lang = str(dd.get("lang") or "en")
        fmts = dd.get("formats") or [dd.get("format", "mp3")]
        segs = data.get("segments") or []
        enabled = sum(1 for s in segs if (isinstance(s, str) or bool(s.get("enabled", True))))
        out_dir = read_manifest_output_dir(project_root, mf)
        built = [
            f
            for f in fmts
            if (
                (out_dir / f"{slug}.slidecast" / "slidecast.json").is_file()
                if f == "slidecast"
                else (out_dir / f"{slug}.{f}").is_file()
            )
        ]
        built_str = ", ".join(built) if built else "not built"
        print(
            f"- {slug}: lang={lang}, engine={engine}, formats={','.join(fmts)}, "
            f"segments={enabled}/{len(segs)}, built=[{built_str}]"
        )
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    manifest_path = resolve_manifest(project_root, args.slug)
    # Static check runs directly on host (zero Docker overhead, stdlib only)
    sys.path.insert(0, str(SCRIPT_DIR))
    import common  # pylint: disable=import-outside-toplevel

    try:
        return common.run_engine_pipeline(
            engine_name=read_manifest_engine(manifest_path),
            engine_version="static",
            synthesize_fn=lambda _t, _v, _p: None,
            manifest_path=manifest_path,
            repo_root=project_root,
            cache_dir=project_root / DEFAULT_CACHE_REL,
            output_dir=read_manifest_output_dir(project_root, manifest_path),
            action="check",
            only_segment=args.segment,
            strict=args.strict,
        )
    except (OSError, ValueError, RuntimeError, tomllib.TOMLDecodeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1


def cmd_preview(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    manifest_path = resolve_manifest(project_root, args.slug)
    engines = discover_engines()
    engine = require_engine(read_manifest_engine(manifest_path), engines)

    runner_args = ["--action", "preview"]
    if args.segment:
        runner_args.extend(["--segment", args.segment])
    if args.formats:
        runner_args.extend(["--formats", args.formats])
        req_fmts = [f.strip().lower() for f in args.formats.split(",") if f.strip()]
        pres = read_manifest_presentation(manifest_path)
        if pres:
            if "mp4" in req_fmts:
                ensure_presentation_slides(project_root, pres)
            if "slidecast" in req_fmts:
                ensure_presentation_slidecast(project_root, pres)
    return run_engine_container(
        engine,
        project_root,
        manifest_path,
        runner_args,
        image_override=args.image,
        timeout=resolve_docker_timeout(args.timeout),
    )


def cmd_build(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    engines = discover_engines()

    if args.all:
        src_root = project_root / DEFAULT_SRC_REL
        manifests = sorted(src_root.glob("*/DeepDive.toml")) if src_root.is_dir() else []
        if not manifests:
            print(f"[info] No deep dives found in {src_root}")
            return 0
    else:
        if not args.slug:
            sys.exit("[error] Provide <slug> or pass --all")
        manifests = [resolve_manifest(project_root, args.slug)]

    rc = 0
    for mf in manifests:
        engine = require_engine(read_manifest_engine(mf), engines)
        req_fmts = (
            [f.strip().lower() for f in args.formats.split(",") if f.strip()]
            if args.formats
            else read_manifest_formats(mf)
        )
        pres = read_manifest_presentation(mf)
        if pres:
            if "mp4" in req_fmts:
                ensure_presentation_slides(project_root, pres)
            if "slidecast" in req_fmts:
                ensure_presentation_slidecast(project_root, pres)

        runner_args = ["--action", "build"]
        if args.formats:
            runner_args.extend(["--formats", args.formats])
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


def _load_slidecast_pack():
    pres_dir = str(SCRIPT_DIR.parent / "presentation")
    if pres_dir not in sys.path:
        sys.path.insert(0, pres_dir)
    import slidecast_pack  # pylint: disable=import-outside-toplevel

    return slidecast_pack


def cmd_pack(args: argparse.Namespace) -> int:
    project_root = resolve_project_root(args.project_root)
    sp = _load_slidecast_pack()
    try:
        bundle_dirs = [
            sp.resolve_bundle_dir(t, project_root=project_root, kind="deepdive")
            for t in args.targets
        ]
        pack_id = sp.resolve_pack_id(bundle_dirs, pack_id=args.name)
        if args.out:
            raw_out = Path(args.out)
            out_path = raw_out if raw_out.is_absolute() else (project_root / raw_out)
        else:
            out_path = project_root / DEFAULT_OUTPUT_REL / f"{pack_id}.slidecast.json"

        result = sp.pack_slidecast(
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
        # Build context is agentic/tools/deepdive/ so each Dockerfile can COPY common.py cleanly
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
        print(f"[build-image] Building deepdive engine '{eng.name}' -> {image}")
        res = subprocess.run(cmd)
        if res.returncode != 0:
            return res.returncode
        print(f"[ok] Built Docker image: {image}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Author, lint, preview, and synthesize local TTS Deep Dive audio episodes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Scaffold a new Deep Dive under docs/deepdives/src/<slug>/")
    p_init.add_argument("slug", help="Deep dive folder / output stem (e.g. system-architecture)")
    p_init.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_init.add_argument("--title", default=None, help="Episode title")
    p_init.add_argument("--subtitle", default="", help="Episode subtitle")
    p_init.add_argument("--author", default="", help="Author / show name")
    p_init.add_argument("--lang", default="en", help="Language code (default: en)")
    p_init.add_argument("--engine", default=None, help="TTS engine (default: cosyvoice for ru, kokoro for en/es)")
    p_init.add_argument("--formats", default="mp3", help="Comma-separated formats: mp3,opus,wav,mp4,slidecast (default: mp3)")
    p_init.add_argument("--speakers", type=int, default=2, choices=[2, 3], help="Number of persona voices to scaffold (2 or 3; default: 2)")
    p_init.add_argument("--presentation", default="", help="Optional linked presentation slug under docs/presentations/src/")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing directory")
    p_init.set_defaults(func=cmd_init)

    p_list = sub.add_parser("list", help="List Deep Dives in docs/deepdives/src/")
    p_list.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_list.set_defaults(func=cmd_list)

    p_check = sub.add_parser("check", help="Validate DeepDive.toml, speakers, pronunciation, and TTS hygiene")
    p_check.add_argument("slug", help="Deep dive slug or path")
    p_check.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_check.add_argument("--segment", default=None, help="Check only a single segment")
    p_check.add_argument("--strict", action="store_true", help="Treat warnings as errors")
    p_check.set_defaults(func=cmd_check)

    p_prev = sub.add_parser("preview", help="Synthesize a preview MP3 (or MP4) into .cache/deepdive/<slug>/")
    p_prev.add_argument("slug", help="Deep dive slug or path")
    p_prev.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_prev.add_argument("--segment", default=None, help="Synthesize only a single segment")
    p_prev.add_argument("--formats", default=None, help="Override preview format (e.g. mp3,mp4,slidecast)")
    p_prev.add_argument("--image", default=None, help="Override engine Docker image")
    p_prev.add_argument("--timeout", type=int, default=None, help="Docker timeout in seconds (0 disables)")
    p_prev.set_defaults(func=cmd_preview)

    p_build = sub.add_parser("build", help="Synthesize final audio/video into output/deepdives/<slug>.<ext>")
    p_build.add_argument("slug", nargs="?", default=None, help="Deep dive slug or path")
    p_build.add_argument("--all", action="store_true", help="Build all deep dives")
    p_build.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_build.add_argument("--formats", default=None, help="Override comma-separated formats (mp3,opus,wav,mp4,slidecast)")
    p_build.add_argument("--force", action="store_true", help="Rebuild even if inputs hash matches")
    p_build.add_argument("--image", default=None, help="Override engine Docker image")
    p_build.add_argument("--timeout", type=int, default=None, help="Docker timeout in seconds (0 disables)")
    p_build.set_defaults(func=cmd_build)

    p_pack = sub.add_parser(
        "pack",
        help="Pack 1-N localized Deep Dive slidecast bundles into one portable .slidecast.json + HTML viewer (no Docker)",
    )
    p_pack.add_argument("targets", nargs="+", help="One or more deep dive slugs or bundle directory paths")
    p_pack.add_argument("--name", default=None, help="Output pack identifier (default: derived from first bundle)")
    p_pack.add_argument("--default-lang", default=None, help="Default language code (default: first bundle lang)")
    p_pack.add_argument("--out", default=None, help="Output .slidecast.json path (default: output/deepdives/<name>.slidecast.json)")
    p_pack.add_argument("--no-viewer", action="store_true", help="Skip generating sibling <name>.preview.html viewer")
    p_pack.add_argument(
        "--embed-audio",
        action="store_true",
        help="Inline base64 audio data URIs into <name>.preview.html for single-file sharing",
    )
    p_pack.add_argument("--project-root", default=None, help="Host project root (default: cwd)")
    p_pack.set_defaults(func=cmd_pack)

    p_img = sub.add_parser("build-image", help="Build the Docker image for a local TTS engine")
    p_img.add_argument("--engine", default="kokoro", help="Engine name (kokoro, cosyvoice, silero, piper) or 'all'")
    p_img.add_argument("--image", default=None, help="Custom Docker image tag")
    p_img.add_argument("--no-cache", action="store_true", help="Pass --no-cache to docker build")
    p_img.set_defaults(func=cmd_build_image)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
