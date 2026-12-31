#!/usr/bin/env python3
"""Unit tests for agentic/scripts/bootstrap.py (stdlib unittest)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "bootstrap.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bootstrap_mod = load_module("bootstrap_cli", SCRIPT_PATH)


def make_fake_agentic(root: Path) -> Path:
    ag = root / "agentic"
    (ag / "skills" / "demo").mkdir(parents=True)
    (ag / "skills" / "demo" / "SKILL.md").write_text("---\nname: demo\ndescription: x\n---\n", encoding="utf-8")
    (ag / "AGENTS.md").write_text("# Router\n", encoding="utf-8")
    (ag / "scripts").mkdir(parents=True)
    real_link_skills = SCRIPT_PATH.parent / "link-skills.py"
    (ag / "scripts" / "link-skills.py").write_text(real_link_skills.read_text(encoding="utf-8"), encoding="utf-8")
    return ag


class TestBootstrap(unittest.TestCase):
    def test_fresh_workspace_and_idempotent_rerun(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            ag = make_fake_agentic(ws)
            with mock.patch.object(bootstrap_mod, "AGENTIC_ROOT", ag), contextlib.redirect_stdout(io.StringIO()):
                rc1 = bootstrap_mod.main(["--workspace", str(ws), "--client", "all", "--init-notes"])
                rc2 = bootstrap_mod.main(["--workspace", str(ws), "--client", "all", "--init-notes"])
            self.assertEqual((rc1, rc2), (0, 0))
            self.assertEqual(os.readlink(ws / "AGENTS.md"), "agentic/AGENTS.md")
            self.assertTrue((ws / "project").is_dir())
            self.assertTrue((ws / ".claude" / "skills" / "demo").is_symlink())
            self.assertTrue((ws / ".agents" / "skills.json").is_file())
            self.assertTrue((ws / "docs" / "NOTES.md").is_file())

    def test_preserves_existing_agents_and_notes_and_warns_unignored_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            ag = make_fake_agentic(ws)
            subprocess.run(["git", "-C", str(ws), "init", "-q"], check=True)
            (ws / "AGENTS.md").write_text("custom router\n", encoding="utf-8")
            (ws / "docs").mkdir()
            (ws / "docs" / "NOTES.md").write_text("keep my notes\n", encoding="utf-8")

            err = io.StringIO()
            with (
                mock.patch.object(bootstrap_mod, "AGENTIC_ROOT", ag),
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(err),
            ):
                rc = bootstrap_mod.main(["--workspace", str(ws), "--client", "claude", "--init-notes"])
            self.assertEqual(rc, 0)
            self.assertFalse((ws / "AGENTS.md").is_symlink())
            self.assertEqual((ws / "AGENTS.md").read_text(encoding="utf-8"), "custom router\n")
            self.assertEqual((ws / "docs" / "NOTES.md").read_text(encoding="utf-8"), "keep my notes\n")
            self.assertIn("Preserving existing non-matching AGENTS.md", err.getvalue())
            # Note: global gitignore may or may not ignore project/ on host machine; check cleanly if not ignored.
            check = subprocess.run(["git", "-C", str(ws), "check-ignore", "-q", "project/"])
            if check.returncode != 0:
                self.assertIn("'project/' is not ignored by Git", err.getvalue())

    def test_missing_workspace_exits(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            bootstrap_mod.main(["--workspace", "/nonexistent/path/for/agentic/bootstrap"])


if __name__ == "__main__":
    unittest.main()
