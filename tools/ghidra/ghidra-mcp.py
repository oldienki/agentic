#!/usr/bin/env python3
"""Manage a project-scoped headless Ghidra MCP backend and agent client connections."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
AGENTIC_ROOT = SCRIPT_DIR.parent.parent
DEFAULT_IMAGE = os.environ.get("GHIDRA_MCP_IMAGE", "ghcr.io/oldienki/ghidra-mcp:latest")
DEFAULT_PROJECT_FILE = ".ghidra.json"


@dataclass
class ProjectConfig:
    project_root: Path
    project_name: str
    port: int = 8000
    container_name: str = ""
    projects_dir: Path = field(default_factory=Path)
    exports_dir: Path = field(default_factory=Path)
    image: str = DEFAULT_IMAGE
    extra_mounts: list[dict[str, Any]] = field(default_factory=list)


def sanitize_name(raw: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_.-]+", "-", raw).strip("-") or "default"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def run(cmd: list[str], *, check: bool = True, capture: bool = False) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=check, text=True, capture_output=capture)


def ensure_docker() -> None:
    if shutil.which("docker") is None:
        sys.exit("[error] 'docker' binary not found in PATH.")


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


def resolve_project_config(args: argparse.Namespace) -> ProjectConfig:
    """Load .ghidra.json (if present) and merge CLI overrides."""
    project_file_arg = getattr(args, "project_file", None)
    project_root_arg = getattr(args, "project_root", None)

    if project_file_arg:
        cfg_path = Path(project_file_arg).expanduser().resolve()
        if not cfg_path.is_file():
            sys.exit(f"[error] Project file not found: {cfg_path}")
        project_root = cfg_path.parent
        raw = load_json_file(cfg_path)
    else:
        project_root = Path(project_root_arg or ".").expanduser().resolve()
        cfg_path = project_root / DEFAULT_PROJECT_FILE
        raw = load_json_file(cfg_path) if cfg_path.is_file() else {}

    def resolve_dir(val: str | None, default_rel: str) -> Path:
        raw_val = val or default_rel
        p = Path(raw_val).expanduser()
        return p.resolve() if p.is_absolute() else (project_root / p).resolve()

    project_name = (
        getattr(args, "project_name", None)
        or raw.get("project_name")
        or sanitize_name(project_root.name)
    )
    port = int(getattr(args, "port", None) or raw.get("port") or 8000)
    container_name = (
        getattr(args, "container_name", None)
        or raw.get("container_name")
        or f"agentic-ghidra-{sanitize_name(project_name)}"
    )
    projects_dir = resolve_dir(
        getattr(args, "projects_dir", None) or raw.get("projects_dir"),
        ".cache/ghidra",
    )
    exports_dir = resolve_dir(
        getattr(args, "exports_dir", None) or raw.get("exports_dir"),
        "docs/re-exports",
    )
    image = getattr(args, "image", None) or raw.get("image") or DEFAULT_IMAGE
    extra_mounts = raw.get("extra_mounts") or []
    if not isinstance(extra_mounts, list):
        sys.exit(f"[error] 'extra_mounts' in {cfg_path} must be a JSON array.")

    return ProjectConfig(
        project_root=project_root,
        project_name=project_name,
        port=port,
        container_name=container_name,
        projects_dir=projects_dir,
        exports_dir=exports_dir,
        image=image,
        extra_mounts=extra_mounts,
    )


def container_state(name: str) -> str | None:
    proc = run(
        ["docker", "inspect", "-f", "{{.State.Status}}", name],
        check=False,
        capture=True,
    )
    if proc.returncode != 0:
        return None
    return proc.stdout.strip()


def wait_for_port(host: str, port: int, timeout: int) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with socket.create_connection((host, port), timeout=1.0):
                return True
        except OSError:
            time.sleep(0.5)
    return False


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.project_root).expanduser().resolve()
    cfg_path = Path(args.project_file).expanduser().resolve() if args.project_file else root / DEFAULT_PROJECT_FILE
    if cfg_path.exists() and not args.force:
        sys.exit(f"[error] Project file already exists: {cfg_path} (pass --force to overwrite)")

    project_name = args.project_name or sanitize_name(root.name)
    data = {
        "project_name": project_name,
        "port": args.port,
        "container_name": f"agentic-ghidra-{sanitize_name(project_name)}",
        "projects_dir": args.projects_dir,
        "exports_dir": args.exports_dir,
        "extra_mounts": [],
    }
    save_json_file(cfg_path, data)
    print(f"[ok] Created Ghidra project config: {cfg_path}")
    return 0


def cmd_build(args: argparse.Namespace) -> int:
    ensure_docker()
    cmd = [
        "docker",
        "build",
        "-t",
        args.image,
        "-f",
        str(SCRIPT_DIR / "Dockerfile"),
    ]
    if args.base_image:
        cmd.extend(["--build-arg", f"BASE_IMAGE={args.base_image}"])
    cmd.append(str(SCRIPT_DIR))
    print(f"[info] Building image {args.image} ...")
    run(cmd)
    print(f"[ok] Built {args.image}")
    return 0


def cmd_up(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    cfg.projects_dir.mkdir(parents=True, exist_ok=True)
    cfg.exports_dir.mkdir(parents=True, exist_ok=True)

    if args.pull:
        print(f"[info] Pulling {cfg.image} ...")
        run(["docker", "pull", cfg.image])

    if container_state(cfg.container_name) is not None:
        print(f"[info] Removing existing container '{cfg.container_name}' ...")
        run(["docker", "rm", "-f", cfg.container_name])

    cmd = [
        "docker",
        "run",
        "-d",
        "--name",
        cfg.container_name,
        "--restart",
        "unless-stopped",
        "-p",
        f"127.0.0.1:{cfg.port}:8000",
        "-v",
        f"{cfg.project_root}:/workspace/repo:ro",
        "-v",
        f"{cfg.projects_dir}:/workspace/projects:rw",
        "-v",
        f"{cfg.exports_dir}:/workspace/exports:rw",
    ]

    for idx, m in enumerate(cfg.extra_mounts):
        if not isinstance(m, dict) or "host" not in m:
            sys.exit(f"[error] Invalid extra_mounts[{idx}] entry; expected object with 'host'.")
        host_p = Path(m["host"]).expanduser()
        host_p = host_p.resolve() if host_p.is_absolute() else (cfg.project_root / host_p).resolve()
        if not host_p.exists():
            print(f"[warn] Skipping missing extra mount: {host_p}", file=sys.stderr)
            continue
        target_p = m.get("container") or f"/workspace/extra/{host_p.name}"
        mode = "ro" if m.get("readonly", True) else "rw"
        cmd.extend(["-v", f"{host_p}:{target_p}:{mode}"])

    cmd.extend(
        [
            cfg.image,
            "--transport",
            "streamable-http",
            "--host",
            "0.0.0.0",
            "--port",
            "8000",
            "--project-path",
            "/workspace/projects",
            "--project-name",
            cfg.project_name,
        ]
    )

    print(
        f"[info] Starting '{cfg.container_name}' for project '{cfg.project_name}' "
        f"(repo={cfg.project_root} -> /workspace/repo:ro) ..."
    )
    run(cmd)

    if wait_for_port("127.0.0.1", cfg.port, args.wait_timeout):
        print(f"[ok] Ghidra MCP server is listening at http://127.0.0.1:{cfg.port}/mcp")
        return 0

    print(
        f"[warn] Container started, but port {cfg.port} did not open within {args.wait_timeout}s. "
        f"Check logs with:\n  {sys.argv[0]} logs --project-root {cfg.project_root}",
        file=sys.stderr,
    )
    return 0


def cmd_down(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    if container_state(cfg.container_name) is None:
        print(f"[info] Container '{cfg.container_name}' does not exist.")
        return 0
    run(["docker", "rm", "-f", cfg.container_name])
    print(f"[ok] Removed container '{cfg.container_name}'.")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    state = container_state(cfg.container_name)
    if state is None:
        print(f"Project '{cfg.project_name}' | Container '{cfg.container_name}': not found")
        return 1
    reachable = wait_for_port("127.0.0.1", cfg.port, 1)
    manifest_path = cfg.projects_dir / ".agentic-manifest.json"
    manifest = load_json_file(manifest_path).get(cfg.project_name, {})
    print(f"Project:   {cfg.project_name}")
    print(f"Container: {cfg.container_name} ({state})")
    print(f"Endpoint:  http://127.0.0.1:{cfg.port}/mcp ({'reachable' if reachable else 'not listening'})")
    print(f"Projects:  {cfg.projects_dir}")
    print(f"Exports:   {cfg.exports_dir}")
    print(f"Imported:  {len(manifest)} binary(s) tracked in manifest")
    for prog, meta in sorted(manifest.items()):
        print(f"  - {prog} (sha256:{str(meta.get('sha256', ''))[:12]}, source={meta.get('source', '')})")
    return 0 if state == "running" else 1


def cmd_logs(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    cmd = ["docker", "logs", "--tail", str(args.tail)]
    if args.follow:
        cmd.append("-f")
    cmd.append(cfg.container_name)
    run(cmd, check=False)
    return 0


def run_helper_with_lock_guard(
    container_name: str,
    image: str,
    mounts: list[str],
    script_path: str,
    script_args: list[str],
) -> int:
    """Pause the running MCP server so Ghidra project locks do not collide, then resume it."""
    was_running = container_state(container_name) == "running"
    if was_running:
        print(f"[info] Pausing '{container_name}' to avoid Ghidra project lock conflict ...")
        run(["docker", "stop", container_name])

    rc = 0
    try:
        cmd = [
            "docker",
            "run",
            "--rm",
            "--entrypoint",
            "python3",
            *mounts,
            image,
            script_path,
            *script_args,
        ]
        proc = run(cmd, check=False)
        rc = proc.returncode
    finally:
        if was_running:
            print(f"[info] Restarting '{container_name}' ...")
            run(["docker", "start", container_name])
    return rc


def cmd_import_binary(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    cfg.projects_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = cfg.projects_dir / ".agentic-manifest.json"
    manifest = load_json_file(manifest_path).get(cfg.project_name, {})

    pending: list[tuple[Path, str, str]] = []
    for raw_bin in args.binaries:
        p = Path(raw_bin).expanduser()
        host_bin = p.resolve() if p.is_absolute() else (cfg.project_root / p).resolve()
        if not host_bin.is_file():
            sys.exit(f"[error] Binary file not found: {host_bin}")

        prog_name = args.program_name if (args.program_name and len(args.binaries) == 1) else host_bin.name
        digest = sha256_file(host_bin)
        existing = manifest.get(prog_name)
        if existing and existing.get("sha256") == digest and not args.force:
            print(f"[info] '{prog_name}' (sha256:{digest[:12]}) is already imported; skipping.")
            continue

        try:
            source_label = str(host_bin.relative_to(cfg.project_root))
        except ValueError:
            source_label = str(host_bin)
        pending.append((host_bin, prog_name, source_label))

    if not pending:
        return 0

    for host_bin, prog_name, source_label in pending:
        mounts = [
            "-v",
            f"{cfg.projects_dir}:/workspace/projects:rw",
            "-v",
            f"{host_bin.parent}:/workspace/binaries:ro",
        ]
        script_args = [
            "--project-path",
            "/workspace/projects",
            "--project-name",
            cfg.project_name,
            "--binary",
            f"/workspace/binaries/{host_bin.name}",
            "--program-name",
            prog_name,
            "--source-label",
            source_label,
        ]
        if args.force:
            script_args.append("--force")
        if args.no_analyze:
            script_args.append("--no-analyze")

        rc = run_helper_with_lock_guard(
            cfg.container_name,
            cfg.image,
            mounts,
            "/opt/agentic-ghidra/scripts/import_binary.py",
            script_args,
        )
        if rc != 0:
            return rc

    return 0


def cmd_import_headers(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    raw_hdr = Path(args.headers).expanduser()
    headers_path = raw_hdr.resolve() if raw_hdr.is_absolute() else (cfg.project_root / raw_hdr).resolve()
    if not headers_path.exists():
        sys.exit(f"[error] Headers path does not exist: {headers_path}")

    container_header_target = "/workspace/headers"
    mounts = ["-v", f"{cfg.projects_dir}:/workspace/projects:rw"]
    if headers_path.is_file():
        mounts.extend(["-v", f"{headers_path.parent}:/workspace/headers:ro"])
        container_header_target = f"/workspace/headers/{headers_path.name}"
    else:
        mounts.extend(["-v", f"{headers_path}:/workspace/headers:ro"])

    script_args = [
        "--project-path",
        "/workspace/projects",
        "--project-name",
        cfg.project_name,
        "--headers",
        container_header_target,
    ]
    if args.program:
        script_args.extend(["--program", args.program])
    for macro in args.define:
        script_args.extend(["-D", macro])
    if args.replace:
        script_args.append("--replace")

    return run_helper_with_lock_guard(
        cfg.container_name,
        cfg.image,
        mounts,
        "/opt/agentic-ghidra/scripts/import_headers.py",
        script_args,
    )


def cmd_export(args: argparse.Namespace) -> int:
    ensure_docker()
    cfg = resolve_project_config(args)
    cfg.exports_dir.mkdir(parents=True, exist_ok=True)

    mounts = [
        "-v",
        f"{cfg.projects_dir}:/workspace/projects:rw",
        "-v",
        f"{cfg.exports_dir}:/workspace/exports:rw",
    ]
    script_args = [
        "--project-path",
        "/workspace/projects",
        "--project-name",
        cfg.project_name,
        "--output-dir",
        "/workspace/exports",
    ]
    if args.program:
        script_args.extend(["--program", args.program])
    if args.functions:
        script_args.append("--functions")
        script_args.extend(args.functions)
    if args.function_pattern:
        script_args.extend(["--function-pattern", args.function_pattern])
    if args.annotated_only:
        script_args.append("--annotated-only")
    if args.types:
        script_args.append("--types")
        script_args.extend(args.types)
    if args.type_pattern:
        script_args.extend(["--type-pattern", args.type_pattern])

    return run_helper_with_lock_guard(
        cfg.container_name,
        cfg.image,
        mounts,
        "/opt/agentic-ghidra/scripts/export_readable.py",
        script_args,
    )


def connect_agy(server_name: str, url: str) -> None:
    cfg_path = Path.home() / ".gemini" / "config" / "mcp_config.json"
    cfg = load_json_file(cfg_path)
    servers = cfg.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        sys.exit(f"[error] 'mcpServers' in {cfg_path} is not a JSON object.")
    servers[server_name] = {"url": url}
    save_json_file(cfg_path, cfg)
    print(f"[ok] Updated agy MCP config: {cfg_path} ({server_name} -> {url})")


def connect_claude(server_name: str, url: str, workspace: Path, scope: str) -> None:
    cfg_path = workspace / ".mcp.json" if scope == "project" else Path.home() / ".claude.json"
    cfg = load_json_file(cfg_path)
    servers = cfg.setdefault("mcpServers", {})
    if not isinstance(servers, dict):
        sys.exit(f"[error] 'mcpServers' in {cfg_path} is not a JSON object.")
    servers[server_name] = {"type": "http", "url": url}
    save_json_file(cfg_path, cfg)
    print(f"[ok] Updated Claude MCP config: {cfg_path} ({server_name} -> {url})")


def link_skills(workspace: Path, client: str) -> None:
    skills_src = AGENTIC_ROOT / "skills"
    if not skills_src.is_dir():
        print(f"[warn] Skills directory not found: {skills_src}", file=sys.stderr)
        return

    try:
        rel_skills = str(skills_src.relative_to(workspace))
    except ValueError:
        rel_skills = str(skills_src)

    if client in ("agy", "all"):
        skills_json = workspace / ".agents" / "skills.json"
        cfg = load_json_file(skills_json)
        entries = cfg.setdefault("entries", [])
        if not isinstance(entries, list):
            sys.exit(f"[error] 'entries' in {skills_json} is not a JSON array.")
        existing_paths = {e.get("path") for e in entries if isinstance(e, dict)}
        if rel_skills not in existing_paths:
            entries.append({"path": rel_skills})
            save_json_file(skills_json, cfg)
            print(f"[ok] Registered skills in {skills_json}: {rel_skills}")
        else:
            print(f"[info] Skills already registered in {skills_json}: {rel_skills}")

    if client in ("claude", "all"):
        claude_skills_dir = workspace / ".claude" / "skills"
        claude_skills_dir.mkdir(parents=True, exist_ok=True)
        for skill_dir in sorted(skills_src.iterdir()):
            if not skill_dir.is_dir() or not (skill_dir / "SKILL.md").is_file():
                continue
            target_link = claude_skills_dir / skill_dir.name
            if target_link.is_symlink() or target_link.exists():
                if target_link.resolve() == skill_dir.resolve():
                    print(f"[info] Claude skill link already exists: {target_link}")
                    continue
                print(f"[warn] Skipping existing non-matching path: {target_link}", file=sys.stderr)
                continue
            target_link.symlink_to(skill_dir)
            print(f"[ok] Linked Claude skill: {target_link} -> {skill_dir}")


def detect_clients() -> list[str]:
    found: list[str] = []
    if shutil.which("agy") is not None or (Path.home() / ".gemini").exists():
        found.append("agy")
    if shutil.which("claude") is not None or (Path.home() / ".claude").exists():
        found.append("claude")
    return found


def cmd_connect(args: argparse.Namespace) -> int:
    cfg = resolve_project_config(args)
    url = args.url or f"http://127.0.0.1:{cfg.port}/mcp"
    workspace = Path(args.workspace).expanduser().resolve() if args.workspace else cfg.project_root

    if args.client == "auto":
        targets = detect_clients()
        if not targets:
            sys.exit("[error] Neither 'agy' nor 'claude' was detected on this machine.")
        print(f"[info] Detected client(s): {', '.join(targets)}")
    elif args.client == "all":
        targets = ["agy", "claude"]
    else:
        targets = [args.client]

    if "agy" in targets:
        connect_agy(args.server_name, url)
    if "claude" in targets:
        connect_claude(args.server_name, url, workspace, args.claude_scope)
    if args.link_skills:
        for client_name in targets:
            link_skills(workspace, client_name)
    return 0


def add_project_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--project-root", default=None, help="Host project root directory (default: current dir)")
    p.add_argument("--project-file", default=None, help="Path to .ghidra.json project file")
    p.add_argument("--project-name", default=None, help="Override Ghidra project name")
    p.add_argument("--projects-dir", default=None, help="Override persistent Ghidra projects dir")
    p.add_argument("--exports-dir", default=None, help="Override readable exports dir")
    p.add_argument("--port", type=int, default=None, help="Override localhost port")
    p.add_argument("--image", default=None, help=f"Override Docker image (default: {DEFAULT_IMAGE})")
    p.add_argument("--container-name", default=None, help="Override Docker container name")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Manage a project-scoped headless Ghidra MCP backend and agent connections."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init
    p_init = sub.add_parser("init", help="Create a .ghidra.json project file in a project root.")
    p_init.add_argument("--project-root", default=".", help="Target project root directory")
    p_init.add_argument("--project-file", default=None, help="Explicit path for the project file")
    p_init.add_argument("--project-name", default=None, help="Ghidra project name (default: directory name)")
    p_init.add_argument("--port", type=int, default=8000, help="Localhost port (default: 8000)")
    p_init.add_argument("--projects-dir", default=".cache/ghidra", help="Relative or absolute projects dir")
    p_init.add_argument("--exports-dir", default="docs/re-exports", help="Relative or absolute exports dir")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing project file")
    p_init.set_defaults(func=cmd_init)

    # build
    p_build = sub.add_parser("build", help="Build the custom Ghidra MCP Docker image locally.")
    p_build.add_argument("--image", default=DEFAULT_IMAGE, help=f"Target image tag (default: {DEFAULT_IMAGE})")
    p_build.add_argument("--base-image", default=None, help="Override BASE_IMAGE build arg")
    p_build.set_defaults(func=cmd_build)

    # up
    p_up = sub.add_parser("up", help="Start the persistent Ghidra MCP Streamable HTTP backend for a project.")
    add_project_args(p_up)
    p_up.add_argument("--pull", action="store_true", help="Pull latest image before starting")
    p_up.add_argument("--wait-timeout", type=int, default=30, help="Seconds to wait for HTTP port")
    p_up.set_defaults(func=cmd_up)

    # down
    p_down = sub.add_parser("down", help="Stop and remove the project's Ghidra MCP container.")
    add_project_args(p_down)
    p_down.set_defaults(func=cmd_down)

    # status
    p_status = sub.add_parser("status", help="Show container, endpoint, and imported binaries status.")
    add_project_args(p_status)
    p_status.set_defaults(func=cmd_status)

    # logs
    p_logs = sub.add_parser("logs", help="Show Ghidra MCP container logs.")
    add_project_args(p_logs)
    p_logs.add_argument("--tail", type=int, default=100)
    p_logs.add_argument("-f", "--follow", action="store_true")
    p_logs.set_defaults(func=cmd_logs)

    # import-binary
    p_bin = sub.add_parser("import-binary", help="Incrementally import one or more binaries into the project.")
    add_project_args(p_bin)
    p_bin.add_argument("binaries", nargs="+", help="Path(s) to .so/.a/ELF binaries (relative to project root or absolute)")
    p_bin.add_argument("--program-name", default=None, help="Custom program name (when importing a single binary)")
    p_bin.add_argument("--force", action="store_true", help="Re-import even if same SHA256 is already recorded")
    p_bin.add_argument("--no-analyze", action="store_true", help="Skip auto-analysis during import")
    p_bin.set_defaults(func=cmd_import_binary)

    # import-headers
    p_hdr = sub.add_parser("import-headers", help="Incrementally import SDK C headers (.h) into the project.")
    add_project_args(p_hdr)
    p_hdr.add_argument("headers", help="Path to a .h file or header directory (relative to project root or absolute)")
    p_hdr.add_argument("--program", default=None, help="Target program path inside project (default: all)")
    p_hdr.add_argument("-D", "--define", action="append", default=[], help="Preprocessor macro (repeatable)")
    p_hdr.add_argument("--replace", action="store_true", help="Replace existing data types on conflict")
    p_hdr.set_defaults(func=cmd_import_headers)

    # export
    p_exp = sub.add_parser("export", help="Export readable decompiled C functions and struct layouts.")
    add_project_args(p_exp)
    p_exp.add_argument("--program", default=None)
    p_exp.add_argument("--functions", nargs="*", default=[], help="Exact function names or 0x addresses")
    p_exp.add_argument("--function-pattern", default=None, help="Regex for function names")
    p_exp.add_argument("--annotated-only", action="store_true", help="Export all agent-annotated functions")
    p_exp.add_argument("--types", nargs="*", default=[], help="Exact struct/enum names")
    p_exp.add_argument("--type-pattern", default=None, help="Regex for struct/enum names")
    p_exp.set_defaults(func=cmd_export)

    # connect
    p_conn = sub.add_parser("connect", help="Register the Ghidra MCP server (and optionally skills) in agy/claude.")
    add_project_args(p_conn)
    p_conn.add_argument("--client", choices=["auto", "agy", "claude", "all"], default="auto")
    p_conn.add_argument("--server-name", default="ghidra", help="MCP server key name (default: ghidra)")
    p_conn.add_argument("--url", default=None, help="Explicit Streamable HTTP URL (overrides port)")
    p_conn.add_argument("--workspace", default=None, help="Project workspace root (default: project_root)")
    p_conn.add_argument(
        "--claude-scope",
        choices=["project", "user"],
        default="project",
        help="Write Claude MCP config to <workspace>/.mcp.json or ~/.claude.json",
    )
    p_conn.add_argument(
        "--link-skills",
        action="store_true",
        help="Also register agentic/skills in .agents/skills.json and .claude/skills/",
    )
    p_conn.set_defaults(func=cmd_connect)

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
