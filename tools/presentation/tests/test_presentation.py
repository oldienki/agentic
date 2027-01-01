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


class TestDualThemesNotesAndParity(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.src = self.repo / "docs" / "presentations" / "src" / "deck-ru"
        self.cache = self.repo / ".cache" / "presentation"
        self.src.mkdir(parents=True)
        themes_dir = self.repo / "docs" / "presentations" / "themes"
        themes_dir.mkdir(parents=True)
        (themes_dir / "custom-dark.css").write_text(
            "/* @theme custom-dark */\nsection { background: #111; color: #eee; }\n",
            encoding="utf-8",
        )
        (self.src / "Presentation.toml").write_text(
            '[presentation]\n'
            'title = "Демо"\n'
            'lang = "ru"\n'
            'engine = "marp"\n'
            'theme = "clean-light"\n'
            'formats = ["pdf", "slidecast"]\n'
            'title_slide = true\n'
            'section_slides = false\n\n'
            '[themes]\n'
            'light = "clean-light"\n'
            'dark = "custom-dark"\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Введение"\n\n'
            '[[segments]]\n'
            'file = "flow.md"\n'
            'title = "Поток"\n',
            encoding="utf-8",
        )
        (self.src / "intro.md").write_text("# Введение\n\n- Пункт\n", encoding="utf-8")
        (self.src / "flow.md").write_text("# Шаг 1\n\n---\n\n# Шаг 2\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_dual_themes_and_custom_dark_mermaid_palette(self) -> None:
        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        self.assertEqual(cfg.themes["light"], "clean-light")
        self.assertEqual(cfg.themes["dark"], "custom-dark")

        # default auto-selects all when slidecast is in formats
        variants = runner.resolve_theme_variants(cfg, self.repo, "default")
        self.assertEqual([v[0] for v in variants], ["light", "dark"])
        self.assertEqual(variants[1][1], "custom-dark")
        self.assertTrue(variants[1][3])

        dark_mermaid = runner.build_mermaid_config(cfg, "custom-dark", is_dark=True)
        light_mermaid = runner.build_mermaid_config(cfg, "clean-light", is_dark=False)
        self.assertEqual(dark_mermaid["themeVariables"]["primaryTextColor"], "#e5ebf5")
        self.assertEqual(light_mermaid["themeVariables"]["primaryTextColor"], "#18202c")

        # Path traversal in custom dark theme CSS must fail
        cfg_bad = runner.parse_manifest(self.src / "Presentation.toml")
        cfg_bad.themes["dark"] = "/etc/hosts"
        with self.assertRaises(ValueError):
            runner.resolve_theme_variants(cfg_bad, self.repo, "dark")

    def test_speaker_notes_extraction_and_slide_ids(self) -> None:
        md = (
            "<!-- _class: compact -->\n"
            "<!-- paginate: false -->\n"
            "# Slide\n\n"
            "```html\n"
            "<!-- comment inside fenced code must be ignored -->\n"
            "```\n\n"
            "<!-- mermaid-dry-run -->\n"
            "<!-- First real speaker note.\n"
            "Second line of note. -->\n\n"
            "<!-- Another note. -->\n"
        )
        notes = runner.extract_speaker_notes(md)
        self.assertIn("First real speaker note.", notes)
        self.assertIn("Another note.", notes)
        self.assertNotIn("_class", notes)
        self.assertNotIn("paginate", notes)
        self.assertNotIn("fenced code", notes)
        self.assertNotIn("mermaid-dry-run", notes)

        self.assertEqual(runner.extract_speaker_notes("# Plain slide\n\n- bullet\n"), "")
        self.assertEqual(runner.slide_id_for_parts("Presentation.toml", 0), "title")
        self.assertEqual(runner.slide_id_for_parts("section:intro.md", 0), "section:intro.md")
        self.assertEqual(runner.slide_id_for_parts("intro.md", 2), "intro.md#2")

    def test_check_static_only_forwards_theme_and_preview_syncs_canonical_slides(self) -> None:
        from unittest import mock

        rc = cli.main(
            ["check", "deck-ru", "--project-root", str(self.repo), "--static-only", "--theme", "all"]
        )
        self.assertEqual(rc, 0)

        cfg = runner.parse_manifest(self.src / "Presentation.toml")

        def fake_run_marp(deck_md: Path, *, output: Path, fmt: str, theme_css: Path | None, allow_html: bool) -> None:
            self.assertEqual(fmt, "png")
            tag = b"DARK" if (theme_css and "custom-dark" in theme_css.name) else b"LIGHT"
            for i in range(1, 5):
                (output.parent / f"slide.{i:03d}.png").write_bytes(tag)

        with mock.patch.object(runner, "run_marp", side_effect=fake_run_marp):
            rc_prev = runner.action_preview(
                cfg, self.repo, self.cache, variant=None, only_segment=None, theme_selector="all"
            )
        self.assertEqual(rc_prev, 0)
        doc_cache = self.cache / "deck-ru"
        self.assertTrue((doc_cache / "slides-light" / "manifest.json").is_file())
        self.assertTrue((doc_cache / "slides-dark" / "manifest.json").is_file())
        # Primary theme is clean-light -> canonical slides/ must exist and match light
        self.assertTrue((doc_cache / "slides" / "manifest.json").is_file())
        self.assertEqual((doc_cache / "slides" / "slide.001.png").read_bytes(), b"LIGHT")

    def test_check_parity_happy_edge_and_negative_cases(self) -> None:
        loc_en = self.repo / "docs" / "presentations" / "src" / "deck-en"
        loc_en.mkdir(parents=True)
        (loc_en / "Presentation.toml").write_text(
            '[presentation]\n'
            'title = "Demo"\n'
            'lang = "en"\n'
            'master = "deck-ru"\n'
            'engine = "marp"\n'
            'formats = ["slidecast"]\n'
            'title_slide = true\n'
            'section_slides = false\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Intro"\n\n'
            '[[segments]]\n'
            'file = "flow.md"\n'
            'title = "Flow"\n',
            encoding="utf-8",
        )
        (loc_en / "intro.md").write_text("# Intro\n", encoding="utf-8")
        (loc_en / "flow.md").write_text("# Step 1\n\n---\n\n# Step 2\n", encoding="utf-8")

        self.assertEqual(
            cli.main(["check-parity", "deck-ru", "deck-en", "--project-root", str(self.repo), "--strict"]),
            0,
        )

        # Negative: missing master metadata fails under --strict
        loc_es = self.repo / "docs" / "presentations" / "src" / "deck-es"
        loc_es.mkdir(parents=True)
        (loc_es / "Presentation.toml").write_text(
            '[presentation]\n'
            'title = "Demo ES"\n'
            'lang = "ru"\n'
            'engine = "marp"\n'
            'formats = ["slidecast"]\n'
            'title_slide = true\n'
            'section_slides = false\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Intro"\n\n'
            '[[segments]]\n'
            'file = "flow.md"\n'
            'title = "Flujo"\n',
            encoding="utf-8",
        )
        (loc_es / "intro.md").write_text("# Intro\n", encoding="utf-8")
        (loc_es / "flow.md").write_text("# Paso 1\n\n---\n\n# Paso 2\n", encoding="utf-8")
        # Non-strict passes with warnings; strict fails
        self.assertEqual(
            cli.main(["check-parity", "deck-ru", "deck-es", "--project-root", str(self.repo)]),
            0,
        )
        self.assertEqual(
            cli.main(["check-parity", "deck-ru", "deck-es", "--project-root", str(self.repo), "--strict"]),
            1,
        )

        # Negative: slide count mismatch fails even without --strict
        (loc_es / "flow.md").write_text("# Only One Slide\n", encoding="utf-8")
        self.assertEqual(
            cli.main(["check-parity", "deck-ru", "deck-es", "--project-root", str(self.repo)]),
            1,
        )


def _make_png_header(width: int, height: int) -> bytes:
    import struct

    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", width, height) + b"\x08\x02\x00\x00\x00"


class TestSlidecastBuildAndDockerContext(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.src = self.repo / "docs" / "presentations" / "src" / "sc-demo"
        self.cache = self.repo / ".cache" / "presentation"
        self.out_dir = self.repo / "docs" / "presentations"
        self.sc_dir = self.repo / "output" / "slidecasts"
        self.src.mkdir(parents=True)
        themes_dir = self.repo / "docs" / "presentations" / "themes"
        themes_dir.mkdir(parents=True)
        self.dark_css = themes_dir / "custom-dark.css"
        self.dark_css.write_text(
            "/* @theme custom-dark */\nsection { background: #101010; color: #f0f0f0; }\n",
            encoding="utf-8",
        )
        (self.src / "Presentation.toml").write_text(
            '[presentation]\n'
            'title = "Slidecast Demo"\n'
            'subtitle = "Dual Theme"\n'
            'author = "Team"\n'
            'date = "2027-01"\n'
            'lang = "ru"\n'
            'master = "sc-demo-en"\n'
            'engine = "marp"\n'
            'theme = "clean-light"\n'
            'aspect_ratio = "16:9"\n'
            'formats = ["pdf", "slidecast"]\n'
            'title_slide = true\n'
            'section_slides = false\n\n'
            '[themes]\n'
            'light = "clean-light"\n'
            'dark = "custom-dark"\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Overview"\n\n'
            '[[segments]]\n'
            'file = "deep.md"\n'
            'title = "Deep Dive"\n\n'
            '[variants.short]\n'
            'segments = ["intro.md"]\n',
            encoding="utf-8",
        )
        (self.src / "intro.md").write_text(
            "<!-- _class: compact -->\n# Intro Heading\n\n- A\n\n<!-- Intro note text. -->\n",
            encoding="utf-8",
        )
        (self.src / "deep.md").write_text("# Deep Slide\n\n- B\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_png_dimensions_valid_and_invalid(self) -> None:
        p169 = self.repo / "a.png"
        p43 = self.repo / "b.png"
        bad = self.repo / "bad.png"
        p169.write_bytes(_make_png_header(1600, 900))
        p43.write_bytes(_make_png_header(1200, 900))
        bad.write_bytes(b"not a png")
        self.assertEqual(runner.png_dimensions(p169), (1600, 900))
        self.assertEqual(runner.png_dimensions(p43), (1200, 900))
        with self.assertRaises(ValueError):
            runner.png_dimensions(bad)

    def test_slidecast_build_per_format_hashing_variant_and_list(self) -> None:
        import contextlib, io, json
        from unittest import mock

        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        calls: list[tuple[str, str]] = []

        def fake_run_marp(deck_md: Path, *, output: Path, fmt: str, theme_css: Path | None, allow_html: bool) -> None:
            calls.append((fmt, theme_css.name if theme_css else ""))
            if fmt == "pdf":
                output.write_bytes(b"%PDF-1.4")
            elif fmt == "png":
                # Count slides by splitting deck body
                count = 3 if "Deep Slide" in deck_md.read_text(encoding="utf-8") else 2
                for i in range(1, count + 1):
                    (output.parent / f"slide.{i:03d}.png").write_bytes(_make_png_header(1600, 900))

        def fake_cwebp(src_png: Path, dst_webp: Path) -> None:
            dst_webp.parent.mkdir(parents=True, exist_ok=True)
            dst_webp.write_bytes(b"RIFFWEBP" + src_png.name.encode("utf-8"))

        with (
            mock.patch.object(runner, "run_marp", side_effect=fake_run_marp),
            mock.patch.object(runner, "convert_png_to_webp", side_effect=fake_cwebp),
        ):
            rc = runner.action_build(
                cfg,
                self.repo,
                self.cache,
                self.out_dir,
                variant=None,
                formats_override=None,
                force=False,
                slidecast_dir=self.sc_dir,
            )
            self.assertEqual(rc, 0)
            self.assertEqual(len(calls), 3)  # 1 pdf + 2 png passes (light, dark)

            bundle = self.sc_dir / "sc-demo"
            sc_json = json.loads((bundle / "slidecast.json").read_text(encoding="utf-8"))
            self.assertEqual(sc_json["schema_version"], 1)
            self.assertEqual(sc_json["mode"], "deck")
            self.assertEqual(sc_json["slide_format"], "webp")
            self.assertEqual(sc_json["master"], "sc-demo-en")
            self.assertEqual(sc_json["width"], 1600)
            self.assertEqual(sc_json["height"], 900)
            self.assertEqual(sc_json["themes"], ["light", "dark"])
            self.assertEqual([s["id"] for s in sc_json["slides"]], ["title", "intro.md#1", "deep.md#1"])
            self.assertEqual(sc_json["slides"][1]["notes"], "Intro note text.")
            self.assertEqual(sc_json["slides"][1]["chapter_index"], 1)
            self.assertEqual(sc_json["chapters"][0]["slide_id"], "intro.md#1")
            self.assertTrue((bundle / "slides" / "light" / "01.webp").is_file())
            self.assertTrue((bundle / "slides" / "dark" / "03.webp").is_file())

            # Repeat build skips both pdf and slidecast
            calls.clear()
            rc_again = runner.action_build(
                cfg,
                self.repo,
                self.cache,
                self.out_dir,
                variant=None,
                formats_override=None,
                force=False,
                slidecast_dir=self.sc_dir,
            )
            self.assertEqual(rc_again, 0)
            self.assertEqual(calls, [])

            # Editing dark theme CSS rebuilds ONLY slidecast, not pdf
            self.dark_css.write_text(
                "/* @theme custom-dark */\nsection { background: #222; color: #fff; }\n",
                encoding="utf-8",
            )
            rc_dark_edit = runner.action_build(
                cfg,
                self.repo,
                self.cache,
                self.out_dir,
                variant=None,
                formats_override=None,
                force=False,
                slidecast_dir=self.sc_dir,
            )
            self.assertEqual(rc_dark_edit, 0)
            self.assertEqual([c[0] for c in calls], ["png", "png"])

            # Variant output builds into sc-demo-short/
            rc_var = runner.action_build(
                cfg,
                self.repo,
                self.cache,
                self.out_dir,
                variant="short",
                formats_override=["slidecast"],
                force=False,
                slidecast_dir=self.sc_dir,
            )
            self.assertEqual(rc_var, 0)
            self.assertTrue((self.sc_dir / "sc-demo-short" / "slidecast.json").is_file())

        # Host cmd_list reports slidecast as built
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["list", "--project-root", str(self.repo)]), 0)
        self.assertIn("built=[pdf, slidecast]", out.getvalue())

    def test_slidecast_negative_path_traversal_and_cwebp_failure_preserves_existing(self) -> None:
        from unittest import mock

        cfg = runner.parse_manifest(self.src / "Presentation.toml")
        # Path traversal outside repo_root
        with self.assertRaises(ValueError):
            runner.action_build(
                cfg,
                self.repo,
                self.cache,
                self.out_dir,
                variant=None,
                formats_override=["slidecast"],
                force=True,
                slidecast_dir=Path("/tmp"),
            )

        # Pre-existing valid bundle must survive a failed rebuild
        existing = self.sc_dir / "sc-demo"
        existing.mkdir(parents=True)
        (existing / "slidecast.json").write_text('{"sentinel": true}\n', encoding="utf-8")

        def fake_run_marp(deck_md: Path, *, output: Path, fmt: str, theme_css: Path | None, allow_html: bool) -> None:
            for i in range(1, 4):
                (output.parent / f"slide.{i:03d}.png").write_bytes(_make_png_header(1600, 900))

        with (
            mock.patch.object(runner, "run_marp", side_effect=fake_run_marp),
            mock.patch.object(runner, "convert_png_to_webp", side_effect=RuntimeError("cwebp boom")),
        ):
            with self.assertRaises(RuntimeError):
                runner.action_build(
                    cfg,
                    self.repo,
                    self.cache,
                    self.out_dir,
                    variant=None,
                    formats_override=["slidecast"],
                    force=True,
                    slidecast_dir=self.sc_dir,
                )

        self.assertIn('"sentinel": true', (existing / "slidecast.json").read_text(encoding="utf-8"))
        # No leftover staging .tmp directory
        self.assertEqual(list(self.sc_dir.glob("*.tmp")), [])

    def test_build_image_uses_presentation_dir_as_docker_context(self) -> None:
        from unittest import mock

        captured: list[list[str]] = []

        def fake_run(cmd: list[str], **_kwargs):
            captured.append(cmd)
            return mock.Mock(returncode=0)

        with (
            mock.patch.object(cli, "ensure_docker"),
            mock.patch.object(cli.subprocess, "run", side_effect=fake_run),
        ):
            rc = cli.main(["build-image", "--engine", "marp"])
        self.assertEqual(rc, 0)
        self.assertEqual(len(captured), 1)
        self.assertEqual(Path(captured[0][-1]).resolve(), cli.SCRIPT_DIR.resolve())

    def test_convert_png_to_webp_timeout_raises_clear_error(self) -> None:
        import subprocess
        from unittest import mock

        src_png = self.repo / "in.png"
        dst_webp = self.repo / "out.webp"
        src_png.write_bytes(_make_png_header(1600, 900))
        with (
            mock.patch.object(runner.shutil, "which", return_value="/usr/bin/cwebp"),
            mock.patch.object(
                runner.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(["cwebp"], runner.CWEBP_TIMEOUT_SECS),
            ),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                runner.convert_png_to_webp(src_png, dst_webp)
        self.assertIn("timed out", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
