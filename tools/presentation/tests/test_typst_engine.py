#!/usr/bin/env python3
"""Unit tests for Typst presentation engine, Markdown-to-Typst translator, and .typ parity (no Docker)."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

PRESENTATION_DIR = Path(__file__).resolve().parent.parent
AGENTIC_ROOT = PRESENTATION_DIR.parent.parent
DECK_STRUCTURE_PATH = PRESENTATION_DIR / "deck_structure.py"
CLI_PATH = PRESENTATION_DIR / "presentation.py"
MD_TO_TYPST_PATH = PRESENTATION_DIR / "engines" / "typst" / "md_to_typst.py"
MD_TO_HTML_PATH = PRESENTATION_DIR / "engines" / "typst" / "md_to_html.py"
TYPST_RUNNER_PATH = PRESENTATION_DIR / "engines" / "typst" / "runner.py"
DEEPDIVE_COMMON_PATH = AGENTIC_ROOT / "tools" / "deepdive" / "common.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


deck_structure = load_module("presentation_deck_structure_test", DECK_STRUCTURE_PATH)
cli = load_module("presentation_cli_typst_test", CLI_PATH)
md_to_typst = load_module("typst_md_to_typst_test", MD_TO_TYPST_PATH)
md_to_html = load_module("typst_md_to_html_test", MD_TO_HTML_PATH)
typst_runner = load_module("typst_runner_test", TYPST_RUNNER_PATH)
deepdive_common = load_module("deepdive_common_typst_test", DEEPDIVE_COMMON_PATH)


class TestTypstDeckStructureAndParity(unittest.TestCase):
    def test_split_typst_slides_ignores_dividers_inside_raw_blocks(self) -> None:
        src = (
            "= Slide 1\n\n"
            "```typ\n"
            "// ---\n"
            "```\n\n"
            "// note: First slide narration.\n"
            "// ---\n\n"
            "= Slide 2\n\n"
            "/* note:\nSecond slide block note.\n*/\n"
        )
        slides = deck_structure.split_typst_slides(src)
        self.assertEqual(len(slides), 2)
        self.assertIn("First slide narration.", deck_structure.extract_typst_speaker_notes(slides[0]))
        self.assertIn("Second slide block note.", deck_structure.extract_typst_speaker_notes(slides[1]))

    def test_check_parity_supports_native_typ_decks(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, lang, master, s2_text in (
                ("vec-ru", "ru", "", "= Слайд 1\n// ---\n= Слайд 2\n"),
                ("vec-en", "en", "vec-ru", "= Slide 1\n// ---\n= Slide 2\n"),
            ):
                d = root / "docs" / "presentations" / "src" / name
                d.mkdir(parents=True)
                master_line = f'master = "{master}"\n' if master else ""
                (d / "Presentation.toml").write_text(
                    f'[presentation]\ntitle = "{name}"\nlang = "{lang}"\n{master_line}'
                    'engine = "typst"\nformats = ["slidecast"]\n'
                    '[[segments]]\nfile = "intro.typ"\ntitle = "Intro"\n',
                    encoding="utf-8",
                )
                (d / "intro.typ").write_text(s2_text, encoding="utf-8")

            errs, warns = deck_structure.check_deck_parity(
                root / "docs" / "presentations" / "src" / "vec-ru" / "Presentation.toml",
                [root / "docs" / "presentations" / "src" / "vec-en" / "Presentation.toml"],
            )
            self.assertEqual(errs, [])
            self.assertEqual(warns, [])

            # Negative: drift in .typ slide count fails parity
            (root / "docs" / "presentations" / "src" / "vec-en" / "intro.typ").write_text(
                "= Only One\n", encoding="utf-8"
            )
            errs2, _ = deck_structure.check_deck_parity(
                root / "docs" / "presentations" / "src" / "vec-ru" / "Presentation.toml",
                [root / "docs" / "presentations" / "src" / "vec-en" / "Presentation.toml"],
            )
            self.assertTrue(any("slide count mismatch" in e for e in errs2))


class TestMarkdownToTypstTranslator(unittest.TestCase):
    def test_translates_all_presentation_constructs(self) -> None:
        md = (
            "<!-- _class: compact -->\n"
            '<span class="badge">Step 1 / 2</span>\n\n'
            "# Heading with $100 & #hash\n\n"
            "- Bullet **bold** and `code` and [link](https://example.com)\n"
            "- Second *italic* item\n\n"
            "1. Ordered one\n"
            "2. Ordered two\n\n"
            "> Quoted takeaway\n\n"
            "| Col A | Col B |\n"
            "| :--- | :--- |\n"
            "| val_1 | val_2 |\n\n"
            "```python\n"
            "def f(x): # not escaped\n"
            "    return x * 2\n"
            "```\n\n"
            '<div class="callout warn">\n'
            "<strong>Warning:</strong> Keep slides clean.\n"
            "</div>\n\n"
            '<div class="two-cols-wide-left">\n'
            "<div>\n\n- Left item\n\n</div>\n"
            "<div>\n\n![Diagram](/assets/diag.svg)\n\n</div>\n"
            "</div>\n\n"
            '<div class="caption">Figure 1</div>\n'
        )
        typ, cls = md_to_typst.translate_slide_markdown(md)
        self.assertEqual(cls, "compact")
        self.assertIn("#badge[Step 1 / 2]", typ)
        self.assertIn("= Heading with \\$100 & \\#hash", typ)
        self.assertIn('#strong[bold]', typ)
        self.assertIn('#raw("code")', typ)
        self.assertIn('#link("https://example.com")[link]', typ)
        self.assertIn("+ Ordered one", typ)
        self.assertIn("#quote_box[", typ)
        self.assertIn("#slide_table(columns: 2,", typ)
        self.assertIn("def f(x): # not escaped", typ)
        self.assertIn('#callout(kind: "warn")[', typ)
        self.assertIn("#two_cols(ratio: (3fr, 2fr))[", typ)
        self.assertIn('#image("/assets/diag.svg"', typ)
        self.assertIn("#caption[Figure 1]", typ)

    def test_escapes_typst_metachars_and_bumps_code_fence_ticks(self) -> None:
        md = "Use <tag> @user [idx] ~tilde\n\n```md\n```inner```\n```\n"
        typ, cls = md_to_typst.translate_slide_markdown(md)
        self.assertEqual(cls, "")
        self.assertIn("\\<tag\\>", typ)
        self.assertIn("\\@user", typ)
        self.assertIn("\\[idx\\]", typ)
        self.assertIn("````md\n```inner```\n````", typ)

    def test_nested_code_fences_and_callouts_inside_two_cols(self) -> None:
        md = (
            '<div class="two-cols">\n<div>\n\n'
            "```bash\necho hello\n```\n\n"
            "</div>\n<div>\n\n"
            '<div class="callout warn">First warning</div>\n\n'
            '<div class="callout ok">Second ok</div>\n\n'
            "</div>\n</div>\n"
        )
        typ, _ = md_to_typst.translate_slide_markdown(md)
        self.assertNotIn("TYPSTBLOCK", typ)
        self.assertIn("#two_cols(ratio: (1fr, 1fr))[", typ)
        self.assertIn("```bash\necho hello\n```", typ)
        self.assertIn('#callout(kind: "warn")[', typ)
        self.assertIn('#callout(kind: "ok")[', typ)


class TestMarkdownToHtmlTranslator(unittest.TestCase):
    def test_renders_all_constructs_and_inlines_svg(self) -> None:
        md = (
            "<!-- _class: compact -->\n"
            '<span class="badge">Step 1 / 2</span>\n\n'
            "# Overview <A&B>\n\n"
            "![Flow](/assets/flow.svg)\n\n"
            "- Item **bold (`code`)** and `code` and [safe](https://example.com)\n"
            "- Unsafe [bad](javascript:alert(1))\n\n"
            "| K | V |\n| :--- | :--- |\n| a | `b` |\n\n"
            '<div class="two-cols">\n<div>\n\n'
            "```bash\necho '<hi>'\n```\n\n"
            "</div>\n<div>\n\n"
            '<div class="callout warn"><strong>Warn:</strong> Check</div>\n\n'
            '<div class="callout ok"><strong>OK:</strong> Done</div>\n\n'
            "</div>\n</div>\n"
        )
        html_out = md_to_html.render_html_slide(
            md,
            theme_slot="dark",
            slide_index=3,
            footer_text="Demo Deck",
            svg_resolver=lambda src: f'<svg data-src="{src}" viewBox="0 0 100 50"><rect/></svg>',
        )
        self.assertIn('class="sc-slide sc-theme-dark sc-compact"', html_out)
        self.assertIn('<span class="sc-badge">Step 1 / 2</span>', html_out)
        self.assertIn("<h1>Overview &lt;A&amp;B&gt;</h1>", html_out)
        self.assertIn('<div class="sc-diagram" role="img" aria-label="Flow"><svg data-src="/assets/flow.svg"', html_out)
        self.assertIn("<strong>bold (<code>code</code>)</strong>", html_out)
        self.assertIn('<a href="https://example.com"', html_out)
        self.assertNotIn("javascript:", html_out)
        self.assertIn("Unsafe bad", html_out)
        self.assertIn("<code>b</code>", html_out)
        self.assertIn("echo &#x27;&lt;hi&gt;&#x27;", html_out)
        self.assertIn('sc-callout-warn', html_out)
        self.assertIn('sc-callout-ok', html_out)
        self.assertIn('<span class="sc-page">3</span>', html_out)

    def test_title_and_section_html_slides(self) -> None:
        title_html = md_to_html.render_title_html_slide(
            title="Agentic",
            subtitle="Repeatable Engineering",
            author="Team",
            date="2027-01",
            theme_slot="light",
            slide_index=1,
        )
        self.assertIn('sc-theme-light sc-lead', title_html)
        self.assertIn("Agentic", title_html)
        self.assertIn("Team  •  2027-01", title_html)
        sec_html = md_to_html.render_section_html_slide(
            title="Part 2",
            theme_slot="dark",
            slide_index=5,
        )
        self.assertIn("sc-section-box", sec_html)


class TestTypstRunnerSlidecastAndInvariants(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.src = self.repo / "docs" / "presentations" / "src" / "vec-demo"
        self.cache = self.repo / ".cache" / "presentation"
        self.sc_dir = self.repo / "output" / "slidecasts"
        (self.src / "assets").mkdir(parents=True)
        (self.src / "assets" / "logo.svg").write_text(
            '<svg viewBox="0 0 100 50"><rect width="100" height="50"/></svg>',
            encoding="utf-8",
        )
        (self.src / "assets" / "photo.png").write_bytes(b"\x89PNG\r\n\x1a\n")

        themes_dir = self.repo / "docs" / "presentations" / "themes"
        themes_dir.mkdir(parents=True)
        self.custom_dark = themes_dir / "custom-dark.typ"
        self.custom_dark.write_text(
            (PRESENTATION_DIR / "engines" / "typst" / "themes" / "technical-dark.typ").read_text(
                encoding="utf-8"
            ),
            encoding="utf-8",
        )

        (self.src / "Presentation.toml").write_text(
            '[presentation]\n'
            'title = "Vector Demo"\n'
            'subtitle = "Pure SVG"\n'
            'author = "Team"\n'
            'date = "2027-01"\n'
            'lang = "ru"\n'
            'master = "vec-demo-en"\n'
            'engine = "typst"\n'
            'theme = "clean-light"\n'
            'aspect_ratio = "16:9"\n'
            'formats = ["slidecast"]\n'
            'title_slide = true\n'
            'section_slides = false\n\n'
            '[themes]\n'
            'light = "clean-light"\n'
            'dark = "custom-dark"\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Intro"\n\n'
            '[[segments]]\n'
            'file = "native.typ"\n'
            'title = "Native"\n\n'
            '[variants.short]\n'
            'segments = ["intro.md"]\n',
            encoding="utf-8",
        )
        (self.src / "intro.md").write_text(
            "# Overview\n\n![Logo](assets/logo.svg)\n\n<!-- Intro speaker note. -->\n",
            encoding="utf-8",
        )
        (self.src / "native.typ").write_text(
            '= Native Slide\n#image("assets/logo.svg")\n// note: Native Typst note.\n',
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_overflow_detection_via_typst_query_and_custom_dark_mermaid(self) -> None:
        from unittest import mock

        cfg = typst_runner.parse_manifest(self.src / "Presentation.toml")
        variants = typst_runner.resolve_theme_variants(cfg, self.repo, "default")
        self.assertEqual([v[0] for v in variants], ["light", "dark"])
        self.assertTrue(variants[1][3])
        dark_m = typst_runner.build_mermaid_config(cfg, "custom-dark", is_dark=True)
        self.assertEqual(dark_m["themeVariables"]["primaryTextColor"], "#e5ebf5")
        self.assertFalse(dark_m["htmlLabels"])

        # Clean 3 slides -> 3 pages -> 0 errors
        ok_markers = [
            {"id": "title", "page": 1},
            {"id": "intro.md#1", "page": 2},
            {"id": "native.typ#1", "page": 3},
            {"id": "__end__", "page": 3},
        ]
        with mock.patch.object(typst_runner, "run_typst_overflow_query", return_value=ok_markers):
            rc_ok = typst_runner.action_check(
                cfg, self.repo, self.cache, variant=None, only_segment=None, static_only=False, strict=False
            )
        self.assertEqual(rc_ok, 0)

        # Slide 2 spills onto page 3 -> overflow error
        bad_markers = [
            {"id": "title", "page": 1},
            {"id": "intro.md#1", "page": 2},
            {"id": "native.typ#1", "page": 4},
            {"id": "__end__", "page": 4},
        ]
        with mock.patch.object(typst_runner, "run_typst_overflow_query", return_value=bad_markers):
            rc_bad = typst_runner.action_check(
                cfg, self.repo, self.cache, variant=None, only_segment=None, static_only=False, strict=False
            )
        self.assertEqual(rc_bad, 1)

        # Missing slide marker count mismatch must fail check
        missing_markers = [
            {"id": "title", "page": 1},
            {"id": "__end__", "page": 1},
        ]
        with mock.patch.object(typst_runner, "run_typst_overflow_query", return_value=missing_markers):
            rc_miss = typst_runner.action_check(
                cfg, self.repo, self.cache, variant=None, only_segment=None, static_only=False, strict=False
            )
        self.assertEqual(rc_miss, 1)

    def test_slidecast_svg_build_cross_loads_in_deepdive_and_handles_caching(self) -> None:
        import json
        from unittest import mock

        cfg = typst_runner.parse_manifest(self.src / "Presentation.toml")
        compile_calls: list[str] = []
        svgo_prefixes: list[str] = []

        def fake_compile(deck_typ: Path, *, repo_root: Path, output_template: Path, fmt: str, ppi: int | None = None) -> None:
            compile_calls.append(fmt)
            src = deck_typ.read_text(encoding="utf-8")
            n = 3 if "Native Slide" in src else 2
            for i in range(1, n + 1):
                if fmt == "svg":
                    (output_template.parent / f"slide-{i}.svg").write_text(
                        f'<svg viewBox="0 0 960.0 540.0"><defs><path id="g0" d="M0 0L{i} {i}"/></defs></svg>',
                        encoding="utf-8",
                    )
                elif fmt == "png":
                    (output_template.parent / f"slide.{i}.png").write_bytes(b"PNG" + str(i).encode())

        def fake_svgo(src_svg: Path, dst_svg: Path, *, id_prefix: str) -> None:
            svgo_prefixes.append(id_prefix)
            dst_svg.parent.mkdir(parents=True, exist_ok=True)
            txt = src_svg.read_text(encoding="utf-8").replace('id="g0"', f'id="{id_prefix}-g0"')
            dst_svg.write_text(txt, encoding="utf-8")

        with (
            mock.patch.object(typst_runner, "run_typst_compile", side_effect=fake_compile),
            mock.patch.object(typst_runner, "optimize_svg_with_svgo", side_effect=fake_svgo),
        ):
            rc = typst_runner.action_build(
                cfg, self.repo, self.cache, variant=None, formats_override=None, force=False, slidecast_dir=self.sc_dir
            )
            self.assertEqual(rc, 0)
            self.assertEqual(compile_calls, ["svg", "svg"])
            self.assertEqual(svgo_prefixes, ["s01", "s02", "s03", "s01", "s02", "s03"])

            bundle = self.sc_dir / "vec-demo"
            sc = json.loads((bundle / "slidecast.json").read_text(encoding="utf-8"))
            self.assertEqual(sc["schema_version"], 1)
            self.assertEqual(sc["engine"], "typst")
            self.assertEqual(sc["slide_format"], "svg")
            self.assertEqual(sc["width"], 960)
            self.assertEqual(sc["height"], 540)
            self.assertEqual([s["id"] for s in sc["slides"]], ["title", "intro.md#1", "native.typ#1"])
            self.assertEqual(sc["slides"][1]["notes"], "Intro speaker note.")
            self.assertEqual(sc["slides"][2]["notes"], "Native Typst note.")
            self.assertIn('id="s01-g0"', (bundle / "slides" / "light" / "01.svg").read_text(encoding="utf-8"))

            # Cross-tool verification: deepdive/common.py loads Typst SVG slidecast cleanly!
            loaded = deepdive_common.load_slidecast_manifest(self.repo, "vec-demo")
            self.assertIsNotNone(loaded)
            assert loaded is not None
            self.assertEqual(loaded[1]["slide_format"], "svg")

            # Repeat build skips as up-to-date
            compile_calls.clear()
            self.assertEqual(
                typst_runner.action_build(
                    cfg, self.repo, self.cache, variant=None, formats_override=None, force=False, slidecast_dir=self.sc_dir
                ),
                0,
            )
            self.assertEqual(compile_calls, [])

            # Dark theme edit triggers rebuild
            self.custom_dark.write_text(self.custom_dark.read_text(encoding="utf-8") + "\n// tweak\n", encoding="utf-8")
            self.assertEqual(
                typst_runner.action_build(
                    cfg, self.repo, self.cache, variant=None, formats_override=None, force=False, slidecast_dir=self.sc_dir
                ),
                0,
            )
            self.assertEqual(compile_calls, ["svg", "svg"])

            # Preview --theme all renders light+dark and syncs canonical slides/
            self.assertEqual(
                typst_runner.action_preview(
                    cfg, self.repo, self.cache, variant=None, only_segment=None, theme_selector="all"
                ),
                0,
            )
            doc_cache = self.cache / "vec-demo"
            self.assertTrue((doc_cache / "slides-light" / "manifest.json").is_file())
            self.assertTrue((doc_cache / "slides-dark" / "manifest.json").is_file())
            self.assertTrue((doc_cache / "slides" / "manifest.json").is_file())

    def test_markdown_only_deck_defaults_to_html_slidecast_without_suffix(self) -> None:
        import json
        from unittest import mock

        cfg = typst_runner.parse_manifest(self.src / "Presentation.toml")

        def fake_svgo(src_svg: Path, dst_svg: Path, *, id_prefix: str) -> None:
            dst_svg.parent.mkdir(parents=True, exist_ok=True)
            dst_svg.write_text(
                f'<svg id="{id_prefix}-logo" viewBox="0 0 100 50"><rect width="100" height="50"/></svg>',
                encoding="utf-8",
            )

        with mock.patch.object(typst_runner, "optimize_svg_with_svgo", side_effect=fake_svgo):
            # Variant 'short' contains only intro.md -> auto format selects html
            rc = typst_runner.action_build(
                cfg,
                self.repo,
                self.cache,
                variant="short",
                formats_override=None,
                force=True,
                slidecast_dir=self.sc_dir,
            )
        self.assertEqual(rc, 0)
        bundle = self.sc_dir / "vec-demo-short"
        sc = json.loads((bundle / "slidecast.json").read_text(encoding="utf-8"))
        self.assertEqual(sc["slide_format"], "html")
        self.assertEqual(sc["id"], "vec-demo-short")
        self.assertEqual(sc["slides"][0]["files"]["light"], "slides/light/01.html")
        s2_html = (bundle / "slides" / "light" / "02.html").read_text(encoding="utf-8")
        self.assertIn('id="s02-l-d1-logo"', s2_html)

    def test_numeric_page_sort_and_decimal_viewbox(self) -> None:
        paths = [Path("slide-10.svg"), Path("slide-2.svg"), Path("slide-1.svg")]
        self.assertEqual([p.name for p in typst_runner.sort_by_page_num(paths)], ["slide-1.svg", "slide-2.svg", "slide-10.svg"])
        self.assertEqual(typst_runner.svg_dimensions('<svg viewBox="0 0 960.4 540.0"></svg>'), (960, 540))
        with self.assertRaises(ValueError):
            typst_runner.svg_dimensions("<svg></svg>")

    def test_negative_rasters_formats_base64_and_timeouts(self) -> None:
        import subprocess
        from unittest import mock

        # Unsupported format pdf/html/pptx rejected at manifest parse
        bad_mf = self.repo / "bad.toml"
        bad_mf.write_text(
            '[presentation]\ntitle = "Bad"\nengine = "typst"\nformats = ["pdf"]\n[[segments]]\nfile = "a.md"\n',
            encoding="utf-8",
        )
        with self.assertRaises(ValueError):
            typst_runner.parse_manifest(bad_mf)

        # watch action rejected cleanly
        self.assertEqual(typst_runner.main(["--manifest", str(self.src / "Presentation.toml"), "--action", "watch"]), 1)

        # Raster image in .md rejected
        (self.src / "intro.md").write_text("# Raster\n\n![Photo](assets/photo.png)\n", encoding="utf-8")
        cfg = typst_runner.parse_manifest(self.src / "Presentation.toml")
        self.assertEqual(
            typst_runner.action_check(
                cfg, self.repo, self.cache, variant=None, only_segment=None, static_only=True, strict=False
            ),
            1,
        )

        # Raster image in native .typ rejected
        (self.src / "intro.md").write_text("# Clean\n", encoding="utf-8")
        (self.src / "native.typ").write_text('= Bad\n#image("assets/photo.png")\n', encoding="utf-8")
        self.assertEqual(
            typst_runner.action_check(
                cfg, self.repo, self.cache, variant=None, only_segment=None, static_only=True, strict=False
            ),
            1,
        )
        (self.src / "native.typ").write_text('= Good\n#image("assets/logo.svg")\n', encoding="utf-8")

        # Embedded data:image/svg+xml (Typst vector SVG embed) is allowed, while data:image/png is rejected
        vec_svg = self.repo / "vec_in.svg"
        vec_dst = self.repo / "vec_out.svg"
        vec_svg.write_text('<svg viewBox="0 0 10 10"><image href="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4="/></svg>', encoding="utf-8")

        def fake_svgo_vec(cmd: list[str], **_kwargs):
            Path(cmd[-1]).write_text(vec_svg.read_text(encoding="utf-8"), encoding="utf-8")
            return mock.Mock(returncode=0, stderr="", stdout="")

        with (
            mock.patch.object(typst_runner.shutil, "which", return_value="/usr/bin/svgo"),
            mock.patch.object(typst_runner.subprocess, "run", side_effect=fake_svgo_vec),
        ):
            typst_runner.optimize_svg_with_svgo(vec_svg, vec_dst, id_prefix="s01")
        self.assertTrue(vec_dst.is_file())

        # Embedded data:image/png in SVGO output raises RuntimeError
        raw_svg = self.repo / "in.svg"
        dst_svg = self.repo / "out.svg"
        raw_svg.write_text('<svg viewBox="0 0 10 10"><image href="data:image/png;base64,AAA"/></svg>', encoding="utf-8")

        def fake_svgo_run(cmd: list[str], **_kwargs):
            Path(cmd[-1]).write_text(raw_svg.read_text(encoding="utf-8"), encoding="utf-8")
            return mock.Mock(returncode=0, stderr="", stdout="")

        with (
            mock.patch.object(typst_runner.shutil, "which", return_value="/usr/bin/svgo"),
            mock.patch.object(typst_runner.subprocess, "run", side_effect=fake_svgo_run),
        ):
            with self.assertRaises(RuntimeError) as ctx:
                typst_runner.optimize_svg_with_svgo(raw_svg, dst_svg, id_prefix="s01")
        self.assertIn("data:image/", str(ctx.exception))

        # svgo timeout raises clear RuntimeError
        with (
            mock.patch.object(typst_runner.shutil, "which", return_value="/usr/bin/svgo"),
            mock.patch.object(
                typst_runner.subprocess,
                "run",
                side_effect=subprocess.TimeoutExpired(["svgo"], typst_runner.SVGO_TIMEOUT_SECS),
            ),
        ):
            with self.assertRaises(RuntimeError) as ctx2:
                typst_runner.optimize_svg_with_svgo(raw_svg, dst_svg, id_prefix="s01")
        self.assertIn("timed out", str(ctx2.exception))

        # Path traversal in --slidecast-dir rejected
        with self.assertRaises(ValueError):
            typst_runner.action_build(
                cfg, self.repo, self.cache, variant=None, formats_override=["slidecast"], force=True, slidecast_dir=Path("/tmp")
            )


class TestTypstHostCLIIntegration(unittest.TestCase):
    def test_discover_init_static_check_build_image_and_guards(self) -> None:
        from unittest import mock

        engines = cli.discover_engines()
        self.assertIn("marp", engines)
        self.assertIn("typst", engines)
        self.assertTrue((engines["typst"].dockerfile_dir / "Dockerfile").is_file())

        captured: list[list[str]] = []

        def fake_run(cmd: list[str], **_kwargs):
            captured.append(cmd)
            return mock.Mock(returncode=0)

        with (
            mock.patch.object(cli, "ensure_docker"),
            mock.patch.object(cli.subprocess, "run", side_effect=fake_run),
        ):
            self.assertEqual(cli.main(["build-image", "--engine", "typst"]), 0)
        self.assertEqual(len(captured), 1)
        self.assertIn("engines/typst/Dockerfile", captured[0][5])
        self.assertEqual(Path(captured[0][-1]).resolve(), cli.SCRIPT_DIR.resolve())

        with tempfile.TemporaryDirectory() as tmp:
            # init --engine typst defaults to slidecast and passes --static-only check on host
            self.assertEqual(
                cli.main(["init", "my-vec", "--project-root", tmp, "--engine", "typst", "--title", "My Vec"]),
                0,
            )
            mf_text = (Path(tmp) / "docs" / "presentations" / "src" / "my-vec" / "Presentation.toml").read_text(
                encoding="utf-8"
            )
            self.assertIn('formats = ["slidecast"]', mf_text)
            self.assertIn("[themes]", mf_text)
            self.assertIn("[engine.typst]", mf_text)

            self.assertEqual(
                cli.main(["check", "my-vec", "--project-root", tmp, "--static-only"]),
                0,
            )

            # Negative: pdf format rejected at init for typst
            with self.assertRaises(SystemExit):
                cli.main(["init", "bad-vec", "--project-root", tmp, "--engine", "typst", "--formats", "pdf"])

            # Negative: watch rejected for typst
            with self.assertRaises(SystemExit):
                cli.main(["watch", "my-vec", "--project-root", tmp])


if __name__ == "__main__":
    unittest.main()
