#!/usr/bin/env python3
"""Unit tests for Typst presentation engine, Markdown-to-Typst translator, and .typ parity (no Docker)."""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

PRESENTATION_DIR = Path(__file__).resolve().parent.parent
DECK_STRUCTURE_PATH = PRESENTATION_DIR / "deck_structure.py"
CLI_PATH = PRESENTATION_DIR / "presentation.py"
MD_TO_TYPST_PATH = PRESENTATION_DIR / "engines" / "typst" / "md_to_typst.py"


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


if __name__ == "__main__":
    unittest.main()
