#!/usr/bin/env python3
"""Unit tests for deepdive common pipeline and host CLI (stdlib unittest, no Docker needed)."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

DEEPDIVE_DIR = Path(__file__).resolve().parent.parent
COMMON_PATH = DEEPDIVE_DIR / "common.py"
CLI_PATH = DEEPDIVE_DIR / "deepdive.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


common = load_module("deepdive_common", COMMON_PATH)
cli = load_module("deepdive_cli", CLI_PATH)


class TestDialogueParsingAndPronunciation(unittest.TestCase):
    def test_pronunciation_and_markdown_cleanup(self) -> None:
        pron = {"CLI": "C-L-I", "SQLite": "sequel-light", "gRPC": "G-R-P-C"}
        raw = "Use **the `CLI`** with [SQLite docs](https://example.com) — via `gRPC`!"
        out = common.prepare_speech_text(raw, pron)
        self.assertEqual(out, "Use the C-L-I with sequel-light docs, via G-R-P-C!")

    def test_parse_turns_multiline_and_pauses(self) -> None:
        md = (
            "# Opening\n\n"
            "<!-- slide: title -->\n"
            "**Alex:** First line of the turn\n"
            "continued on the second line.\n\n"
            "<!-- pause: 450ms -->\n\n"
            "<!-- editor note ignored -->\n\n"
            "<!-- slide: overview.md#1 -->\n"
            "**Maya:** Short reply.\n\n"
            "<!-- pause: 1.5s -->\n"
        )
        items, errs = common.parse_segment_markdown("intro.md", md, {})
        self.assertEqual(errs, [])
        self.assertEqual(len(items), 6)
        self.assertEqual(items[0].kind, "slide")
        self.assertEqual(items[0].slide_ref, "title")
        self.assertEqual(items[1].kind, "turn")
        self.assertEqual(items[1].speaker, "Alex")
        self.assertIn("continued on the second line.", items[1].speech_text)
        self.assertEqual(items[2].kind, "pause")
        self.assertEqual(items[2].pause_ms, 450)
        self.assertEqual(items[3].kind, "slide")
        self.assertEqual(items[3].slide_ref, "overview.md#1")
        self.assertEqual(items[4].speaker, "Maya")
        self.assertEqual(items[5].pause_ms, 1500)

    def test_srt_and_ffmetadata_generation(self) -> None:
        srt = common.build_srt_content(
            [(0.0, 4.5, "Alex", "Check `service-cli` with **core_engine** right away.")]
        )
        self.assertIn("00:00:00,000 --> 00:00:04,500", srt)
        self.assertIn("Alex: Check service-cli with core_engine right away.", srt)

        meta = common.build_ffmetadata(
            {"title": "Test = Show"},
            [("Intro", 0, 5000), ("Walkthrough", 5000, 12000)],
        )
        self.assertIn(";FFMETADATA1", meta)
        self.assertIn("title=Test \\= Show", meta)
        self.assertIn("START=5000", meta)

    def test_slide_ref_resolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            sdir = Path(tmp)
            (sdir / "slide.001.png").write_bytes(b"png1")
            (sdir / "slide.002.png").write_bytes(b"png2")
            slides = [
                {"slide": 1, "file": "slide.001.png", "source": "Presentation.toml"},
                {"slide": 2, "file": "slide.002.png", "source": "overview.md#1"},
            ]
            self.assertEqual(common.resolve_slide_ref("title", sdir, slides).name, "slide.001.png")
            self.assertEqual(common.resolve_slide_ref("2", sdir, slides).name, "slide.002.png")
            self.assertEqual(common.resolve_slide_ref("overview.md#1", sdir, slides).name, "slide.002.png")
            with self.assertRaises(ValueError):
                common.resolve_slide_ref("missing.md#9", sdir, slides)

    def test_rejects_fenced_code_and_stray_text(self) -> None:
        md = "Loose text without speaker\n\n```sh\necho hi\n```\n"
        _items, errs = common.parse_segment_markdown("bad.md", md, {})
        self.assertEqual(len(errs), 2)


class TestManifestAndLint(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.src = self.repo / "docs" / "deepdives" / "src" / "sample"
        self.src.mkdir(parents=True)
        (self.src / "DeepDive.toml").write_text(
            '[deepdive]\n'
            'title = "Sample Deep Dive"\n'
            'lang = "en"\n'
            'engine = "kokoro"\n'
            'formats = ["mp3"]\n\n'
            '[voices]\n'
            'Alex = { voice = "am_michael", speed = 1.0 }\n'
            'Maya = { voice = "af_heart", speed = 1.0 }\n\n'
            '[lint]\n'
            'min_words = 10\n'
            'max_turn_words = 30\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Intro"\n',
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_lint_clean_script(self) -> None:
        (self.src / "intro.md").write_text(
            "**Alex:** Welcome to the show, today we explore caching.\n\n"
            "**Maya:** Glad to be here, let's dive into how content hashing works.\n",
            encoding="utf-8",
        )
        cfg = common.parse_manifest(self.src / "DeepDive.toml")
        items, perrs = common.load_script(cfg)
        errs, warns, stats = common.lint_script(cfg, items, perrs)
        self.assertEqual(errs, [])
        self.assertEqual(warns, [])
        self.assertEqual(stats["turns"], 2)

    def test_lint_catches_unknown_speaker_urls_paths_and_hex(self) -> None:
        (self.src / "intro.md").write_text(
            "**Ghost:** Check https://example.com and /etc/app/config.toml with hash deadbeef123456.\n",
            encoding="utf-8",
        )
        cfg = common.parse_manifest(self.src / "DeepDive.toml")
        items, perrs = common.load_script(cfg)
        errs, warns, _ = common.lint_script(cfg, items, perrs)
        self.assertTrue(any("unknown speaker" in e for e in errs))
        self.assertTrue(any("raw URL" in w for w in warns))
        self.assertTrue(any("filesystem path" in w for w in warns))
        self.assertTrue(any("hex string" in w for w in warns))

    def test_turn_cache_key_changes_when_voice_or_text_changes(self) -> None:
        v1 = common.VoiceSpec(speaker="Alex", voice="am_michael", speed=1.0, lang="en")
        v2 = common.VoiceSpec(speaker="Alex", voice="af_heart", speed=1.0, lang="en")
        k1 = common.turn_cache_key("kokoro", "1.0", v1, "Hello world")
        k2 = common.turn_cache_key("kokoro", "1.0", v2, "Hello world")
        k3 = common.turn_cache_key("kokoro", "1.0", v1, "Hello worlds")
        self.assertNotEqual(k1, k2)
        self.assertNotEqual(k1, k3)


class TestHostCLI(unittest.TestCase):
    def test_init_check_and_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = cli.main(
                ["init", "arch-overview", "--project-root", tmp, "--title", "Arch Overview"]
            )
            self.assertEqual(rc, 0)
            mf = Path(tmp) / "docs" / "deepdives" / "src" / "arch-overview" / "DeepDive.toml"
            self.assertTrue(mf.is_file())
            self.assertEqual(cli.main(["check", "arch-overview", "--project-root", tmp]), 0)
            self.assertEqual(cli.main(["list", "--project-root", tmp]), 0)

    def test_init_rejects_invalid_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                cli.main(["init", "bad-fmt", "--project-root", tmp, "--formats", "flac"])

    def test_engine_discovery(self) -> None:
        engines = cli.discover_engines()
        self.assertIn("kokoro", engines)
        self.assertIn("piper", engines)

    def test_docker_timeout_resolution_and_expiry(self) -> None:
        import contextlib, io, os, subprocess
        from unittest import mock

        self.assertEqual(cli.resolve_docker_timeout(90), 90)
        self.assertIsNone(cli.resolve_docker_timeout(0))
        with mock.patch.dict(os.environ, {"DEEPDIVE_DOCKER_TIMEOUT": "300"}):
            self.assertEqual(cli.resolve_docker_timeout(None), 300)
        with self.assertRaises(SystemExit):
            cli.resolve_docker_timeout(-1)

        with tempfile.TemporaryDirectory() as tmp:
            cli.main(["init", "tdiv", "--project-root", tmp, "--title", "T"])
            mf = Path(tmp) / "docs" / "deepdives" / "src" / "tdiv" / "DeepDive.toml"
            eng = cli.discover_engines()["kokoro"]
            err = io.StringIO()
            with (
                mock.patch.object(cli, "ensure_docker"),
                mock.patch.object(cli, "image_exists", return_value=True),
                mock.patch.object(cli.subprocess, "run", side_effect=subprocess.TimeoutExpired(["docker"], 15)),
                contextlib.redirect_stderr(err),
            ):
                rc = cli.run_engine_container(eng, Path(tmp), mf, ["--action", "build"], timeout=15)
            self.assertEqual(rc, 124)
            self.assertIn("timed out after 15s", err.getvalue())


if __name__ == "__main__":
    unittest.main()
