#!/usr/bin/env python3
"""Unit tests for agentic/scripts/link-skills.py (stdlib unittest)."""

from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "link-skills.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


link_skills_mod = load_module("link_skills_cli", SCRIPT_PATH)


class TestLinkSkills(unittest.TestCase):
    def test_relative_claude_symlinks_upgrade_and_preserve_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            fake_agentic = ws / "agentic"
            skill_a = fake_agentic / "skills" / "alpha"
            skill_b = fake_agentic / "skills" / "beta"
            ignored = fake_agentic / "skills" / "not-a-skill"
            skill_a.mkdir(parents=True)
            skill_b.mkdir(parents=True)
            ignored.mkdir(parents=True)
            (skill_a / "SKILL.md").write_text("---\nname: alpha\n---\n", encoding="utf-8")
            (skill_b / "SKILL.md").write_text("---\nname: beta\n---\n", encoding="utf-8")

            # Pre-create an absolute symlink for alpha (must upgrade to relative)
            # and a conflicting regular directory for beta (must be preserved).
            claude_dir = ws / ".claude" / "skills"
            claude_dir.mkdir(parents=True)
            (claude_dir / "alpha").symlink_to(skill_a.resolve())
            (claude_dir / "beta").mkdir()
            (claude_dir / "beta" / "custom.txt").write_text("keep", encoding="utf-8")

            with mock.patch.object(link_skills_mod, "AGENTIC_ROOT", fake_agentic):
                rc = link_skills_mod.main(["--workspace", str(ws), "--client", "all"])
                self.assertEqual(rc, 0)
                # Second run must be idempotent (no duplicate entries in skills.json).
                rc2 = link_skills_mod.main(["--workspace", str(ws), "--client", "all"])
                self.assertEqual(rc2, 0)

            skills_json = json.loads((ws / ".agents" / "skills.json").read_text(encoding="utf-8"))
            self.assertEqual(skills_json["entries"], [{"path": "agentic/skills"}])

            raw_alpha = os.readlink(claude_dir / "alpha")
            self.assertEqual(raw_alpha, os.path.join("..", "..", "agentic", "skills", "alpha"))
            self.assertFalse(Path(raw_alpha).is_absolute())
            self.assertEqual((claude_dir / "alpha").resolve(), skill_a.resolve())

            self.assertFalse((claude_dir / "beta").is_symlink())
            self.assertTrue((claude_dir / "beta" / "custom.txt").is_file())
            self.assertFalse((claude_dir / "not-a-skill").exists())

    def test_falls_back_to_absolute_symlink_outside_workspace(self) -> None:
        with tempfile.TemporaryDirectory() as ws_tmp, tempfile.TemporaryDirectory() as ext_tmp:
            ws = Path(ws_tmp)
            ext_agentic = Path(ext_tmp) / "agentic"
            skill_ext = ext_agentic / "skills" / "gamma"
            skill_ext.mkdir(parents=True)
            (skill_ext / "SKILL.md").write_text("---\nname: gamma\n---\n", encoding="utf-8")

            with mock.patch.object(link_skills_mod, "AGENTIC_ROOT", ext_agentic):
                rc = link_skills_mod.main(["--workspace", str(ws), "--client", "all"])
            self.assertEqual(rc, 0)

            skills_json = json.loads((ws / ".agents" / "skills.json").read_text(encoding="utf-8"))
            self.assertEqual(skills_json["entries"], [{"path": (ext_agentic / "skills").resolve().as_posix()}])

            raw_gamma = os.readlink(ws / ".claude" / "skills" / "gamma")
            self.assertTrue(Path(raw_gamma).is_absolute())
            self.assertEqual(Path(raw_gamma), skill_ext.resolve())

    def test_prune_removes_stale_agentic_links_and_keeps_custom_links(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            fake_agentic = ws / "agentic"
            skill_a = fake_agentic / "skills" / "alpha"
            skill_a.mkdir(parents=True)
            (skill_a / "SKILL.md").write_text("---\nname: alpha\n---\n", encoding="utf-8")

            custom_target = ws / "my-skills" / "custom"
            custom_target.mkdir(parents=True)
            claude_dir = ws / ".claude" / "skills"
            claude_dir.mkdir(parents=True)
            # Broken symlink pointing to removed skill inside agentic/skills
            (claude_dir / "removed").symlink_to(Path("..", "..", "agentic", "skills", "removed"))
            # External custom symlink that must NOT be pruned
            (claude_dir / "custom").symlink_to(custom_target)

            with mock.patch.object(link_skills_mod, "AGENTIC_ROOT", fake_agentic):
                rc = link_skills_mod.main(["--workspace", str(ws), "--client", "claude", "--prune"])
            self.assertEqual(rc, 0)
            self.assertTrue((claude_dir / "alpha").is_symlink())
            self.assertFalse((claude_dir / "removed").is_symlink())
            self.assertTrue((claude_dir / "custom").is_symlink())

    def test_rejects_malformed_skills_json_entries(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            fake_agentic = ws / "agentic"
            (fake_agentic / "skills").mkdir(parents=True)
            (ws / ".agents").mkdir(parents=True)
            (ws / ".agents" / "skills.json").write_text('{"entries": "invalid"}\n', encoding="utf-8")

            with mock.patch.object(link_skills_mod, "AGENTIC_ROOT", fake_agentic):
                with self.assertRaises(SystemExit):
                    link_skills_mod.main(["--workspace", str(ws), "--client", "agy"])


if __name__ == "__main__":
    unittest.main()
