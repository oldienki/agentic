#!/usr/bin/env python3
"""Unit tests for presentation CLI and Marp engine runner (stdlib unittest, no Docker needed)."""

from __future__ import annotations

import base64
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

PRESENTATION_DIR = Path(__file__).resolve().parent.parent
RUNNER_PATH = PRESENTATION_DIR / "engines" / "marp" / "runner.py"
CLI_PATH = PRESENTATION_DIR / "presentation.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


runner = load_module("marp_runner", RUNNER_PATH)
cli = load_module("presentation_cli", CLI_PATH)


class TestSlideSplitting(unittest.TestCase):
    def test_splits_slides_ignoring_fenced_code_separators(self) -> None:
        md = (
            "# Slide 1\n\n"
            "```yaml\n"
            "---\n"
            "key: value\n"
            "---\n"
            "```\n\n"
            "---\n\n"
            "# Slide 2\n\n"
            "~~~markdown\n"
            "---\n"
            "~~~\n"
        )
        slides = runner.split_slides(md)
        self.assertEqual(len(slides), 2)
        self.assertIn("key: value", slides[0])
        self.assertIn("# Slide 2", slides[1])

    def test_strip_yaml_frontmatter(self) -> None:
        md = "---\nmarp: true\ntheme: default\n---\n\n# Real Heading\n"
        cleaned, stripped = runner.strip_yaml_frontmatter(md)
        self.assertTrue(stripped)
        self.assertEqual(cleaned.strip(), "# Real Heading")

    def test_does_not_strip_normal_slide_divider(self) -> None:
        md = "# First\n\n---\n\n# Second\n"
        cleaned, stripped = runner.strip_yaml_frontmatter(md)
        self.assertFalse(stripped)
        self.assertEqual(cleaned, md)


class TestManifestAndStitching(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.src = self.repo / "docs" / "presentations" / "src" / "demo"
        self.cache = self.repo / ".cache" / "presentation"
        (self.src / "assets").mkdir(parents=True)
        png_bytes = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
        (self.src / "assets" / "pixel.png").write_bytes(png_bytes)
        (self.src / "assets" / "orphan.png").write_bytes(png_bytes)

        (self.src / "Presentation.toml").write_text(
            '[presentation]\n'
            'title = "Демо презентация"\n'
            'subtitle = "Архитектура"\n'
            'author = "Team"\n'
            'lang = "ru"\n'
            'engine = "marp"\n'
            'theme = "technical-dark"\n'
            'formats = ["pdf", "html"]\n'
            'title_slide = true\n'
            'section_slides = true\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Введение"\n\n'
            '[[segments]]\n'
            'file = "flow.md"\n'
            'title = "Сценарий"\n\n'
            '[[segments]]\n'
            'file = "draft.md"\n'
            'enabled = false\n\n'
            '[variants.short]\n'
            'segments = ["intro.md"]\n',
            encoding="utf-8",
        )
        (self.src / "intro.md").write_text(
            "# Обзор\n\n![Pic](assets/pixel.png)\n\n<!-- Speaker note with many words ignored by lint -->\n",
            encoding="utf-8",
        )
        (self.src / "flow.md").write_text(
            "# Шаг 1\n\n"
            "```mermaid\n"
            "flowchart LR\n"
            "    A[Запрос] --> B[Обработчик]\n"
            "```\n\n"
            "---\n\n"
            "# Шаг 2\n\n- Пункт 1\n- Пункт 2\n",
            encoding="utf-8",
        )
        (self.src / "draft.md").write_text("# Черновик\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_stitch_full_deck_and_dry_run_does_not_poison_mermaid_cache(self) -> None:
        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        theme_name, theme_css = runner.resolve_theme_css(cfg, self.repo)
        self.assertEqual(theme_name, "technical-dark")
        self.assertIsNotNone(theme_css)

        res = runner.stitch_deck(
            cfg,
            self.repo,
            self.cache,
            theme_name,
            dry_run_mermaid=True,
        )
        # 1 auto title + 1 section(intro) + 1 intro slide + 1 section(flow) + 2 flow slides = 6
        self.assertEqual(len(res.slides), 6)
        self.assertEqual(res.mermaid_count, 1)
        self.assertEqual(res.missing_assets, [])
        self.assertIn("theme: technical-dark", res.markdown)
        self.assertIn("Демо презентация", res.markdown)
        self.assertNotIn("Черновик", res.markdown)

        # Critical invariant: dry-run must never write placeholder SVGs into the real mermaid cache
        mermaid_cache = self.cache / "mermaid"
        self.assertFalse(mermaid_cache.exists() and list(mermaid_cache.glob("*.svg")))

        unused = runner.find_unused_assets(cfg, res.referenced_assets)
        self.assertEqual([p.name for p in unused], ["orphan.png"])

    def test_variant_and_single_segment_selection(self) -> None:
        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        segs, inc_title = runner.resolve_active_segments(cfg, variant="short")
        self.assertTrue(inc_title)
        self.assertEqual([s.file for s in segs], ["intro.md"])

        segs_one, inc_title_one = runner.resolve_active_segments(cfg, only_segment="flow.md")
        self.assertFalse(inc_title_one)
        self.assertEqual([s.file for s in segs_one], ["flow.md"])

    def test_missing_asset_path_traversal_and_unknown_variant_errors(self) -> None:
        (self.src / "intro.md").write_text(
            "# Broken\n\n![Missing](assets/nope.png)\n\n![Escape](/etc/hosts)\n",
            encoding="utf-8",
        )
        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        res = runner.stitch_deck(cfg, self.repo, self.cache, "technical-dark", dry_run_mermaid=True)
        self.assertEqual(len(res.missing_assets), 2)
        reasons = [r for _, r in res.missing_assets]
        self.assertTrue(any("missing asset" in r for r in reasons))
        self.assertTrue(any("escapes repository root" in r for r in reasons))

        with self.assertRaises(ValueError):
            runner.resolve_active_segments(cfg, variant="nonexistent")

    def test_density_lint_ignores_speaker_notes_and_mermaid_blocks(self) -> None:
        long_note = "<!-- " + ("word " * 200) + "-->"
        clean_entry = runner.SlideEntry(
            global_index=1,
            source_file="intro.md",
            local_slide=1,
            markdown=f"# Title\n\n- Short bullet\n\n{long_note}",
        )
        self.assertEqual(runner.lint_slide_density(clean_entry, runner.LintConfig()), [])

        # A 25-line mermaid diagram should be stripped before density linting and not trigger max_code_lines
        long_mermaid = "```mermaid\nflowchart TD\n" + "\n".join(f"    N{i} --> N{i+1}" for i in range(25)) + "\n```"
        (self.src / "flow.md").write_text(f"# Big Diagram\n\n{long_mermaid}\n", encoding="utf-8")
        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        st = runner.stitch_deck(cfg, self.repo, self.cache, "technical-dark", dry_run_mermaid=True)
        flow_slides = [s for s in st.slides if s.source_file == "flow.md"]
        self.assertEqual(len(flow_slides), 1)
        self.assertEqual(runner.lint_slide_density(flow_slides[0], cfg.lint), [])

        dense_entry = runner.SlideEntry(
            global_index=2,
            source_file="intro.md",
            local_slide=2,
            markdown="# Dense\n\n" + "\n".join(f"- bullet {i}" for i in range(10)),
        )
        warns = runner.lint_slide_density(dense_entry, runner.LintConfig(max_bullets=7))
        self.assertTrue(any("too many bullets" in w for w in warns))

    def test_inline_html_assets_respects_allowed_roots(self) -> None:
        pixel = self.src / "assets" / "pixel.png"
        html = (
            f'<html><body><img src="{pixel}" />'
            '<img src="/etc/hosts" />'
            '<img src="https://example.com/a.png" /></body></html>'
        )
        out, count = runner.inline_html_assets(html, self.src, allowed_roots=[self.repo])
        self.assertEqual(count, 1)
        self.assertIn("data:image/png;base64,", out)
        self.assertIn('src="/etc/hosts"', out)
        self.assertIn("https://example.com/a.png", out)

    def test_stage_watch_assets_rewrites_paths_inside_watch_dir(self) -> None:
        pixel = (self.src / "assets" / "pixel.png").resolve()
        watch_dir = self.cache / "demo" / "watch"
        watch_dir.mkdir(parents=True)
        md = f"# Watch\n\n![Pic]({pixel})\n"
        staged = runner.stage_watch_assets(md, watch_dir, {pixel})
        self.assertNotIn(str(pixel), staged)
        self.assertIn("_assets/", staged)
        staged_files = list((watch_dir / "_assets").glob("*.png"))
        self.assertEqual(len(staged_files), 1)

    def test_deterministic_inputs_hash_changes_on_edit(self) -> None:
        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        segs, _ = runner.resolve_active_segments(cfg)
        st = runner.stitch_deck(cfg, self.repo, self.cache, "technical-dark", dry_run_mermaid=True)
        _, theme_css = runner.resolve_theme_css(cfg, self.repo)

        h1 = runner.compute_inputs_hash(
            cfg, segs, st.referenced_assets, theme_css, repo_root=self.repo, variant=None
        )
        h2 = runner.compute_inputs_hash(
            cfg, segs, st.referenced_assets, theme_css, repo_root=self.repo, variant=None
        )
        self.assertEqual(h1, h2)

        (self.src / "intro.md").write_text("# Обновлённый заголовок\n", encoding="utf-8")
        h3 = runner.compute_inputs_hash(
            cfg, segs, st.referenced_assets, theme_css, repo_root=self.repo, variant=None
        )
        self.assertNotEqual(h1, h3)


class TestHostCLI(unittest.TestCase):
    def test_init_and_static_check_and_list(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            rc = cli.main(
                [
                    "init",
                    "sample-deck",
                    "--project-root",
                    tmp,
                    "--title",
                    "Sample Deck",
                    "--lang",
                    "ru",
                ]
            )
            self.assertEqual(rc, 0)
            mf = Path(tmp) / "docs" / "presentations" / "src" / "sample-deck" / "Presentation.toml"
            self.assertTrue(mf.is_file())

            rc_check = cli.main(["check", "sample-deck", "--project-root", tmp, "--static-only"])
            self.assertEqual(rc_check, 0)

            rc_list = cli.main(["list", "--project-root", tmp])
            self.assertEqual(rc_list, 0)

    def test_init_rejects_invalid_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(SystemExit):
                cli.main(
                    [
                        "init",
                        "bad-fmt",
                        "--project-root",
                        tmp,
                        "--formats",
                        "docx",
                    ]
                )

    def test_engine_discovery(self) -> None:
        engines = cli.discover_engines()
        self.assertIn("marp", engines)
        self.assertTrue((engines["marp"].dockerfile_dir / "Dockerfile").is_file())

    def test_docker_timeout_resolution_and_expiry(self) -> None:
        import contextlib, io, os, subprocess
        from unittest import mock

        self.assertEqual(cli.resolve_docker_timeout(45), 45)
        self.assertIsNone(cli.resolve_docker_timeout(0))
        with mock.patch.dict(os.environ, {"PRESENTATION_DOCKER_TIMEOUT": "120"}):
            self.assertEqual(cli.resolve_docker_timeout(None), 120)
        with self.assertRaises(SystemExit):
            cli.resolve_docker_timeout(-5)

        with tempfile.TemporaryDirectory() as tmp:
            cli.main(["init", "tdeck", "--project-root", tmp, "--title", "T"])
            mf = Path(tmp) / "docs" / "presentations" / "src" / "tdeck" / "Presentation.toml"
            eng = cli.discover_engines()["marp"]
            err = io.StringIO()
            with (
                mock.patch.object(cli, "ensure_docker"),
                mock.patch.object(cli, "image_exists", return_value=True),
                mock.patch.object(cli.subprocess, "run", side_effect=subprocess.TimeoutExpired(["docker"], 10)),
                contextlib.redirect_stderr(err),
            ):
                rc = cli.run_engine_container(eng, Path(tmp), mf, ["--action", "build"], timeout=10)
            self.assertEqual(rc, 124)
            self.assertIn("timed out after 10s", err.getvalue())


if __name__ == "__main__":
    unittest.main()
