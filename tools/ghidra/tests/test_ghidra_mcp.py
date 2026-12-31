#!/usr/bin/env python3
"""Unit tests for agentic/tools/ghidra (stdlib unittest, no Docker, no Ghidra).

The host CLI (ghidra-mcp.py) is tested with `run`, `container_state`, `wait_for_port`, and
`ensure_docker` replaced by fakes that record the docker commands. The in-container helper
scripts are tested through their pure helpers with fake Ghidra objects; their `main()` needs
pyghidra and is not exercised here.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

GHIDRA_DIR = Path(__file__).resolve().parent.parent


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


cli = load_module("ghidra_mcp_cli", GHIDRA_DIR / "ghidra-mcp.py")
import_binary = load_module("ghidra_import_binary", GHIDRA_DIR / "scripts" / "import_binary.py")
import_headers = load_module("ghidra_import_headers", GHIDRA_DIR / "scripts" / "import_headers.py")
export_readable = load_module("ghidra_export_readable", GHIDRA_DIR / "scripts" / "export_readable.py")


def parse(*argv: str) -> argparse.Namespace:
    return cli.build_parser().parse_args(list(argv))


class FakeDocker:
    """Records docker commands and simulates container state."""

    def __init__(self, state: str | None = None, helper_rc: int = 0) -> None:
        self.state = state
        self.helper_rc = helper_rc
        self.commands: list[list[str]] = []

    def run(self, cmd, *, check=True, capture=False):
        self.commands.append(list(cmd))
        rc = self.helper_rc if cmd[:2] == ["docker", "run"] and "--rm" in cmd else 0
        return subprocess.CompletedProcess(cmd, rc, "", "")

    def container_state(self, name):
        return self.state

    def patches(self, port_open: bool = True) -> contextlib.ExitStack:
        stack = contextlib.ExitStack()
        stack.enter_context(mock.patch.object(cli, "run", self.run))
        stack.enter_context(mock.patch.object(cli, "container_state", self.container_state))
        stack.enter_context(mock.patch.object(cli, "wait_for_port", lambda *a, **k: port_open))
        stack.enter_context(mock.patch.object(cli, "ensure_docker", lambda: None))
        return stack

    def by_prefix(self, *prefix: str) -> list[list[str]]:
        return [c for c in self.commands if c[: len(prefix)] == list(prefix)]


def quiet() -> contextlib.ExitStack:
    stack = contextlib.ExitStack()
    stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
    stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
    return stack


def mount_values(cmd: list[str]) -> list[str]:
    return [cmd[i + 1] for i, part in enumerate(cmd) if part == "-v"]


class ProjectTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "My Project!"
        self.root.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_config(self, **data) -> Path:
        path = self.root / ".ghidra.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


# --------------------------------------------------------------------------- host CLI: happy path


class TestHostHappyPath(ProjectTestCase):
    def test_init_then_resolve_uses_relative_dirs_and_sanitized_names(self) -> None:
        with quiet():
            self.assertEqual(cli.cmd_init(parse("init", "--project-root", str(self.root))), 0)
        data = json.loads((self.root / ".ghidra.json").read_text())
        self.assertEqual(data["project_name"], "My-Project")
        self.assertEqual(data["container_name"], "agentic-ghidra-My-Project")

        cfg = cli.resolve_project_config(parse("status", "--project-root", str(self.root)))
        self.assertEqual(cfg.project_root, self.root.resolve())
        self.assertEqual(cfg.projects_dir, (self.root / ".cache/ghidra").resolve())
        self.assertEqual(cfg.exports_dir, (self.root / "docs/re-exports").resolve())
        self.assertEqual(cfg.port, 8000)

    def test_up_binds_localhost_and_mounts_repo_read_only(self) -> None:
        (self.root / "sdk").mkdir()
        self.write_config(project_name="demo", port=8123,
                          extra_mounts=[{"host": "sdk"}, {"host": "sdk", "container": "/x", "readonly": False}])
        docker = FakeDocker(state=None)
        with docker.patches(), quiet():
            rc = cli.cmd_up(parse("up", "--project-root", str(self.root)))
        self.assertEqual(rc, 0)
        [cmd] = docker.by_prefix("docker", "run")
        self.assertIn("127.0.0.1:8123:8000", cmd)
        self.assertIn("HOME=/tmp", cmd)
        if hasattr(os, "getuid") and hasattr(os, "getgid"):
            self.assertIn(f"{os.getuid()}:{os.getgid()}", cmd)
        mounts = mount_values(cmd)
        sdk = (self.root / "sdk").resolve()
        self.assertIn(f"{self.root.resolve()}:/workspace/repo:ro", mounts)
        self.assertIn(f"{sdk}:/workspace/extra/sdk:ro", mounts)
        self.assertIn(f"{sdk}:/x:rw", mounts)
        self.assertEqual(cmd[cmd.index("--project-name") + 1], "demo")
        self.assertEqual(docker.by_prefix("docker", "rm"), [])

    def test_up_replaces_existing_container(self) -> None:
        docker = FakeDocker(state="exited")
        with docker.patches(), quiet():
            cli.cmd_up(parse("up", "--project-root", str(self.root)))
        self.assertEqual(len(docker.by_prefix("docker", "rm", "-f")), 1)

    def test_import_binary_runs_helper_with_lock_guard(self) -> None:
        (self.root / "lib").mkdir()
        (self.root / "lib" / "libx.so").write_bytes(b"\x7fELF demo")
        docker = FakeDocker(state="running")
        with docker.patches(), quiet():
            rc = cli.cmd_import_binary(parse("import-binary", "--project-root", str(self.root), "lib/libx.so", "--no-analyze"))
        self.assertEqual(rc, 0)
        self.assertEqual([c[:2] for c in docker.commands if c[1] in ("stop", "start")],
                         [["docker", "stop"], ["docker", "start"]])
        [helper] = [c for c in docker.commands if "--rm" in c]
        self.assertIn("HOME=/tmp", helper)
        if hasattr(os, "getuid") and hasattr(os, "getgid"):
            self.assertIn(f"{os.getuid()}:{os.getgid()}", helper)
        self.assertIn("/opt/agentic-ghidra/scripts/import_binary.py", helper)
        self.assertEqual(helper[helper.index("--source-label") + 1], "lib/libx.so")
        self.assertIn("--no-analyze", helper)
        self.assertIn(f"{(self.root / 'lib').resolve()}:/workspace/binaries:ro", mount_values(helper))

    def test_export_maps_cli_options_to_helper_args(self) -> None:
        docker = FakeDocker(state=None)
        with docker.patches(), quiet():
            cli.cmd_export(parse("export", "--project-root", str(self.root), "--program", "/libx.so",
                                 "--functions", "init", "0x1000", "--types", "ctx_t", "--annotated-only"))
        [helper] = [c for c in docker.commands if "--rm" in c]
        tail = helper[helper.index("/opt/agentic-ghidra/scripts/export_readable.py") + 1:]
        self.assertEqual(tail[tail.index("--functions") + 1: tail.index("--functions") + 3], ["init", "0x1000"])
        self.assertIn("--annotated-only", tail)
        self.assertEqual(tail[tail.index("--types") + 1], "ctx_t")

    def test_connect_claude_project_scope_keeps_other_servers(self) -> None:
        (self.root / ".mcp.json").write_text(json.dumps({"mcpServers": {"other": {"url": "x"}}}))
        with quiet():
            cli.cmd_connect(parse("connect", "--project-root", str(self.root), "--client", "claude", "--port", "8200"))
        servers = json.loads((self.root / ".mcp.json").read_text())["mcpServers"]
        self.assertEqual(servers["other"], {"url": "x"})
        self.assertEqual(servers["ghidra"], {"type": "http", "url": "http://127.0.0.1:8200/mcp"})

    def test_connect_agy_writes_home_config(self) -> None:
        home = Path(self._tmp.name) / "home"
        with mock.patch.object(cli.Path, "home", return_value=home), quiet():
            cli.cmd_connect(parse("connect", "--project-root", str(self.root), "--client", "agy", "--url", "http://h:1/mcp"))
        cfg = json.loads((home / ".gemini" / "config" / "mcp_config.json").read_text())
        self.assertEqual(cfg["mcpServers"]["ghidra"], {"url": "http://h:1/mcp"})

    def test_connect_agy_warns_only_when_overwriting_different_url(self) -> None:
        home = Path(self._tmp.name) / "home"
        with mock.patch.object(cli.Path, "home", return_value=home):
            err_same = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err_same):
                cli.cmd_connect(parse("connect", "--project-root", str(self.root), "--client", "agy", "--url", "http://h:1/mcp"))
                cli.cmd_connect(parse("connect", "--project-root", str(self.root), "--client", "agy", "--url", "http://h:1/mcp"))
            self.assertEqual(err_same.getvalue(), "")

            err_diff = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err_diff):
                cli.cmd_connect(parse("connect", "--project-root", str(self.root), "--client", "agy", "--url", "http://h:2/mcp"))
            self.assertIn("Overwriting global MCP server 'ghidra'", err_diff.getvalue())
            self.assertIn("--server-name", err_diff.getvalue())


# --------------------------------------------------------------------------- host CLI: edge cases


class TestHostEdgeCases(ProjectTestCase):
    def test_sanitize_name(self) -> None:
        self.assertEqual(cli.sanitize_name("a b/c"), "a-b-c")
        self.assertEqual(cli.sanitize_name("v1.2_x-y"), "v1.2_x-y")
        self.assertEqual(cli.sanitize_name("!!!"), "default")
        self.assertEqual(cli.sanitize_name(""), "default")

    def test_cli_overrides_beat_project_file(self) -> None:
        self.write_config(project_name="fromfile", port=9000, projects_dir="/abs/projects")
        cfg = cli.resolve_project_config(parse("status", "--project-root", str(self.root),
                                               "--project-name", "fromcli", "--port", "9100"))
        self.assertEqual((cfg.project_name, cfg.port), ("fromcli", 9100))
        self.assertEqual(cfg.projects_dir, Path("/abs/projects"))
        self.assertEqual(cfg.container_name, "agentic-ghidra-fromcli")

    def test_explicit_project_file_sets_root(self) -> None:
        other = self.root / "nested"
        other.mkdir()
        cfg_path = other / "custom.json"
        cfg_path.write_text(json.dumps({"project_name": "p"}))
        cfg = cli.resolve_project_config(parse("status", "--project-file", str(cfg_path)))
        self.assertEqual(cfg.project_root, other.resolve())

    def test_up_skips_missing_extra_mount(self) -> None:
        self.write_config(extra_mounts=[{"host": "missing"}])
        docker = FakeDocker()
        err = io.StringIO()
        with docker.patches(), contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            cli.cmd_up(parse("up", "--project-root", str(self.root)))
        [cmd] = docker.by_prefix("docker", "run")
        self.assertFalse(any("missing" in m for m in mount_values(cmd)))
        self.assertIn("Skipping missing extra mount", err.getvalue())

    def test_import_binary_skips_unchanged_manifest_entry(self) -> None:
        binary = self.root / "libx.so"
        binary.write_bytes(b"same")
        projects = self.root / ".cache" / "ghidra"
        projects.mkdir(parents=True)
        name = cli.sanitize_name(self.root.name)
        (projects / ".agentic-manifest.json").write_text(json.dumps(
            {name: {"libx.so": {"sha256": hashlib.sha256(b"same").hexdigest()}}}))
        docker = FakeDocker(state="running")
        with docker.patches(), quiet():
            self.assertEqual(cli.cmd_import_binary(parse("import-binary", "--project-root", str(self.root), "libx.so")), 0)
        self.assertEqual(docker.commands, [])

    def test_import_headers_single_file_mounts_parent(self) -> None:
        (self.root / "inc").mkdir()
        (self.root / "inc" / "api.h").write_text("int f(void);\n")
        docker = FakeDocker()
        with docker.patches(), quiet():
            cli.cmd_import_headers(parse("import-headers", "--project-root", str(self.root), "inc/api.h", "-D", "X=1"))
        [helper] = [c for c in docker.commands if "--rm" in c]
        self.assertIn(f"{(self.root / 'inc').resolve()}:/workspace/headers:ro", mount_values(helper))
        self.assertEqual(helper[helper.index("--headers") + 1], "/workspace/headers/api.h")
        self.assertEqual(helper[helper.index("-D") + 1], "X=1")

    def test_lock_guard_leaves_stopped_container_alone(self) -> None:
        docker = FakeDocker(state="exited")
        with docker.patches(), quiet():
            cli.run_helper_with_lock_guard("c", "img", [], "/s.py", [])
        self.assertEqual([c for c in docker.commands if c[1] in ("stop", "start")], [])


# --------------------------------------------------------------------------- host CLI: negative cases


class TestHostNegativeCases(ProjectTestCase):
    def test_init_refuses_to_overwrite_without_force(self) -> None:
        self.write_config(project_name="keep")
        with quiet(), self.assertRaises(SystemExit):
            cli.cmd_init(parse("init", "--project-root", str(self.root)))
        self.assertEqual(json.loads((self.root / ".ghidra.json").read_text())["project_name"], "keep")

    def test_missing_project_file_exits(self) -> None:
        with self.assertRaises(SystemExit):
            cli.resolve_project_config(parse("status", "--project-file", str(self.root / "nope.json")))

    def test_non_object_json_exits(self) -> None:
        (self.root / ".ghidra.json").write_text("[1, 2]")
        with self.assertRaises(SystemExit):
            cli.resolve_project_config(parse("status", "--project-root", str(self.root)))

    def test_extra_mounts_must_be_list(self) -> None:
        self.write_config(extra_mounts={"host": "x"})
        with self.assertRaises(SystemExit):
            cli.resolve_project_config(parse("status", "--project-root", str(self.root)))

    def test_invalid_extra_mount_entry_exits_before_docker_run(self) -> None:
        self.write_config(extra_mounts=[{"container": "/x"}])
        docker = FakeDocker()
        with docker.patches(), quiet(), self.assertRaises(SystemExit):
            cli.cmd_up(parse("up", "--project-root", str(self.root)))
        self.assertEqual(docker.by_prefix("docker", "run"), [])

    def test_import_binary_missing_file_exits(self) -> None:
        docker = FakeDocker()
        with docker.patches(), quiet(), self.assertRaises(SystemExit):
            cli.cmd_import_binary(parse("import-binary", "--project-root", str(self.root), "absent.so"))
        self.assertEqual(docker.commands, [])

    def test_import_binary_stops_on_helper_failure_and_restarts_container(self) -> None:
        for name in ("a.so", "b.so"):
            (self.root / name).write_bytes(name.encode())
        docker = FakeDocker(state="running", helper_rc=3)
        with docker.patches(), quiet():
            rc = cli.cmd_import_binary(parse("import-binary", "--project-root", str(self.root), "a.so", "b.so"))
        self.assertEqual(rc, 3)
        self.assertEqual(len([c for c in docker.commands if "--rm" in c]), 1)
        self.assertEqual(docker.commands[-1][:2], ["docker", "start"])

    def test_lock_guard_restarts_container_when_helper_raises(self) -> None:
        docker = FakeDocker(state="running")

        def failing_run(cmd, *, check=True, capture=False):
            docker.commands.append(list(cmd))
            if "--rm" in cmd:
                raise OSError("docker crashed")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with docker.patches(), mock.patch.object(cli, "run", failing_run), quiet(), self.assertRaises(OSError):
            cli.run_helper_with_lock_guard("c", "img", [], "/s.py", [])
        self.assertEqual(docker.commands[-1], ["docker", "start", "c"])

    def test_connect_rejects_non_object_mcp_servers(self) -> None:
        (self.root / ".mcp.json").write_text(json.dumps({"mcpServers": []}))
        with quiet(), self.assertRaises(SystemExit):
            cli.cmd_connect(parse("connect", "--project-root", str(self.root), "--client", "claude"))

    def test_connect_auto_without_clients_exits(self) -> None:
        with mock.patch.object(cli, "detect_clients", return_value=[]), quiet(), self.assertRaises(SystemExit):
            cli.cmd_connect(parse("connect", "--project-root", str(self.root)))

    def test_parser_requires_a_command(self) -> None:
        with quiet(), self.assertRaises(SystemExit):
            cli.build_parser().parse_args([])


# --------------------------------------------------------------------------- in-container helpers


class FakeDataFile:
    def __init__(self, path: str, kind: str = "Program") -> None:
        self.path, self.kind = path, kind

    def getContentType(self) -> str:
        return self.kind

    def getPathname(self) -> str:
        return self.path


class FakeFolder:
    def __init__(self, files=(), folders=()) -> None:
        self.files, self.folders = list(files), list(folders)

    def getFiles(self):
        return self.files

    def getFolders(self):
        return self.folders


class FakeProject:
    def __init__(self, root: FakeFolder) -> None:
        self.root = root

    def getProjectData(self):
        return self

    def getRootFolder(self):
        return self.root


class FakeType:
    def __init__(self, name: str) -> None:
        self.name = name

    def getDisplayName(self) -> str:
        return self.name


class FakeComponent:
    def __init__(self, offset: int, length: int, dtype: str, name: str | None, comment: str | None = None) -> None:
        self.offset, self.length, self.dtype, self.name, self.comment = offset, length, dtype, name, comment

    def getOffset(self):
        return self.offset

    def getLength(self):
        return self.length

    def getDataType(self):
        return FakeType(self.dtype)

    def getFieldName(self):
        return self.name

    def getComment(self):
        return self.comment


class FakeStruct:
    def __init__(self, components) -> None:
        self.components = components

    def getPathName(self):
        return "/sdk/ctx_t"

    def getName(self):
        return "ctx_t"

    def getLength(self):
        return 24

    def getComponents(self):
        return self.components


class FakeEnum:
    def __init__(self, values: dict[str, int]) -> None:
        self.values = values

    def getPathName(self):
        return "/sdk/mode_t"

    def getName(self):
        return "mode_t"

    def getLength(self):
        return 4

    def getNames(self):
        return list(self.values)

    def getValue(self, name):
        return self.values[name]


class TestContainerHelpers(unittest.TestCase):
    def test_list_project_programs_walks_nested_folders(self) -> None:
        root = FakeFolder(files=[FakeDataFile("/a.so"), FakeDataFile("/notes", "Text")],
                          folders=[FakeFolder(files=[FakeDataFile("/sub/b.so")], folders=[FakeFolder()])])
        for mod in (export_readable, import_headers):
            self.assertEqual(mod.list_project_programs(FakeProject(root)), ["/a.so", "/sub/b.so"])
        self.assertEqual(export_readable.list_project_programs(FakeProject(FakeFolder())), [])

    def test_format_structure_names_unnamed_fields_and_keeps_comments(self) -> None:
        text = export_readable.format_structure(FakeStruct([
            FakeComponent(0, 4, "int", "flags", "bit 0: enabled"),
            FakeComponent(0x10, 8, "void *", None),
        ]))
        self.assertIn("Size: 24 (0x18) bytes", text)
        self.assertIn("/* +0x0000 (  4B) */ int flags; // bit 0: enabled", text)
        self.assertIn("/* +0x0010 (  8B) */ void * field_0x10;", text)
        self.assertTrue(text.endswith("};"))

    def test_format_enum_lists_hex_values(self) -> None:
        text = export_readable.format_enum(FakeEnum({"MODE_OFF": 0, "MODE_ON": 255}))
        self.assertIn("MODE_ON = 255 /* 0xff */,", text)
        self.assertEqual(export_readable.format_enum(FakeEnum({})).count("\n"), 2)

    def test_sanitize_filename(self) -> None:
        self.assertEqual(export_readable.sanitize_filename("ns::func<int>"), "ns_func_int")
        self.assertEqual(export_readable.sanitize_filename("///"), "unnamed")

    def test_collect_headers_files_dirs_and_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "inc" / "sub").mkdir(parents=True)
            for rel in ("inc/b.h", "inc/a.h", "inc/sub/c.h", "inc/readme.txt", "one.h"):
                (base / rel).write_text("")
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                found = import_headers.collect_headers([str(base / "one.h"), str(base / "inc"), str(base / "nope")])
            names = [Path(p).relative_to(base.resolve()).as_posix() for p in found]
            self.assertEqual(names, ["one.h", "inc/a.h", "inc/b.h", "inc/sub/c.h"])
            self.assertIn("does not exist", err.getvalue())

    def test_import_binary_manifest_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "projects" / ".agentic-manifest.json"
            self.assertEqual(import_binary.load_manifest(path), {})
            path.parent.mkdir()
            path.write_text("   ")
            self.assertEqual(import_binary.load_manifest(path), {})
            import_binary.save_manifest(path, {"p": {"libx.so": {"sha256": "ab"}}})
            self.assertEqual(import_binary.load_manifest(path), {"p": {"libx.so": {"sha256": "ab"}}})

    def test_import_binary_main_rejects_missing_binary_before_ghidra(self) -> None:
        argv = ["import_binary.py", "--project-path", "/tmp/x", "--project-name", "p", "--binary", "/nonexistent/libx.so"]
        with mock.patch.object(sys, "argv", argv), quiet():
            self.assertEqual(import_binary.main(), 1)

    def test_sha256_matches_between_host_and_container(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "bin"
            f.write_bytes(b"x" * (1024 * 1024 + 7))
            self.assertEqual(cli.sha256_file(f), import_binary.sha256_file(f))
            self.assertEqual(cli.sha256_file(f), hashlib.sha256(f.read_bytes()).hexdigest())


if __name__ == "__main__":
    unittest.main()
