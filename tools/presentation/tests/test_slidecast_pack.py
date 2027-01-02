#!/usr/bin/env python3
"""Unit tests for multi-language slidecast packaging and standalone HTML viewer generation."""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PRES_DIR = TESTS_DIR.parent
DEEPDIVE_DIR = PRES_DIR.parent / "deepdive"

if str(PRES_DIR) not in sys.path:
    sys.path.insert(0, str(PRES_DIR))

import presentation  # noqa: E402
import slidecast_pack  # noqa: E402


def _load_deepdive_cli():
    spec = importlib.util.spec_from_file_location("deepdive_cli_for_pack_test", DEEPDIVE_DIR / "deepdive.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


deepdive_cli = _load_deepdive_cli()


def _make_bundle(
    bundle_dir: Path,
    *,
    bundle_id: str,
    lang: str,
    mode: str = "deck",
    slide_format: str = "svg",
    themes: list[str] | None = None,
    slide_ids: list[str] | None = None,
    title: str = "Demo Deck",
    svg_override: str | None = None,
    audio_bytes: bytes = b"FAKE-M4A-DATA",
    vtt_text: str = "WEBVTT\n\n00:00:00.000 --> 00:00:03.000\n<v Alex>Hello world.\n",
    width: int = 960,
    height: int = 540,
    speakers: list[dict[str, object]] | None = None,
) -> Path:
    bundle_dir.mkdir(parents=True, exist_ok=True)
    themes = themes or ["light", "dark"]
    slide_ids = slide_ids or ["title", "intro.md#1"]

    slides_payload = []
    for idx, sid in enumerate(slide_ids, start=1):
        files_map: dict[str, str] = {}
        for th in themes:
            ext = "svg" if slide_format == "svg" else ("html" if slide_format == "html" else "webp")
            rel = f"slides/{th}/{idx:02d}.{ext}"
            fpath = bundle_dir / rel
            fpath.parent.mkdir(parents=True, exist_ok=True)
            if slide_format == "svg":
                content = (
                    svg_override
                    if svg_override is not None
                    else f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 540"><text>{lang}-{th}-{sid}</text></svg>'
                )
                fpath.write_text(content, encoding="utf-8")
            elif slide_format == "html":
                content = (
                    svg_override
                    if svg_override is not None
                    else f'<section class="sc-slide sc-theme-{th}"><h2>{lang}-{th}-{sid}</h2></section>'
                )
                fpath.write_text(content, encoding="utf-8")
            else:
                fpath.write_bytes(f"RIFF-WEBP-{lang}-{th}-{sid}".encode("utf-8"))
            files_map[th] = rel

        slides_payload.append(
            {
                "id": sid,
                "index": idx,
                "heading": f"{title} ({sid})",
                "chapter_index": 0 if idx == 1 else 1,
                "notes": f"Notes for {lang} {sid}",
                "files": files_map,
            }
        )

    manifest: dict = {
        "schema_version": 1,
        "id": bundle_id,
        "lang": lang,
        "mode": mode,
        "engine": "typst" if slide_format == "svg" and mode == "deck" else ("kokoro" if mode == "deepdive" else "marp"),
        "slide_format": slide_format,
        "aspect_ratio": "16:9",
        "width": width,
        "height": height,
        "themes": themes,
        "title": title,
        "subtitle": "",
        "author": "Test",
        "date": "2027-01-01",
        "slides": slides_payload,
        "chapters": [
            {"index": 1, "id": "intro.md", "title": "Intro", "slide_id": slide_ids[0], "start_ms": 0, "end_ms": 3000}
        ],
    }

    if mode == "deepdive":
        (bundle_dir / "audio.m4a").write_bytes(audio_bytes)
        (bundle_dir / "subtitles.vtt").write_text(vtt_text, encoding="utf-8")
        manifest["audio"] = {
            "file": "audio.m4a",
            "codec": "aac",
            "sample_rate": 48000,
            "channels": 1,
            "duration_ms": 3000,
        }
        manifest["subtitles"] = {
            "file": "subtitles.vtt",
            "format": "webvtt",
            "lang": lang,
        }
        manifest["timeline"] = [
            {"start_ms": 0, "end_ms": 1500, "slide_id": slide_ids[0], "chapter_index": 1},
            {"start_ms": 1500, "end_ms": 3000, "slide_id": slide_ids[-1], "chapter_index": 1},
        ]
    if speakers is not None:
        manifest["speakers"] = speakers

    (bundle_dir / "slidecast.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return bundle_dir


class TestSlidecastPackHappyPath(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_pack_three_lang_svg_silent_deck_and_viewer(self) -> None:
        ru_dir = _make_bundle(self.repo / "output/slidecasts/demo-ru", bundle_id="demo-ru", lang="ru", title="Демо")
        en_dir = _make_bundle(self.repo / "output/slidecasts/demo-en", bundle_id="demo-en", lang="en", title="Demo")
        es_dir = _make_bundle(self.repo / "output/slidecasts/demo-es", bundle_id="demo-es", lang="es", title="Demostración")

        rc = presentation.main(
            ["pack", "demo-ru", "demo-en", "demo-es", "--project-root", str(self.repo)]
        )
        self.assertEqual(rc, 0)

        pack_path = self.repo / "output/slidecasts/demo.slidecast.json"
        viewer_path = self.repo / "output/slidecasts/demo.preview.html"
        self.assertTrue(pack_path.is_file())
        self.assertTrue(viewer_path.is_file())

        data = json.loads(pack_path.read_text(encoding="utf-8"))
        self.assertEqual(data["schema_version"], 1)
        self.assertEqual(data["pack_format"], "slidecast-pack")
        self.assertEqual(data["id"], "demo")
        self.assertEqual(data["default_lang"], "ru")
        self.assertEqual(data["slide_format"], "svg")
        self.assertEqual(list(data["langs"].keys()), ["ru", "en", "es"])
        self.assertIn("<svg", data["langs"]["ru"]["slides"][0]["light"])
        self.assertIn("es-dark-intro.md#1", data["langs"]["es"]["slides"][1]["dark"])
        self.assertNotIn("audio", data["langs"]["ru"])

        viewer_html = viewer_path.read_text(encoding="utf-8")
        self.assertIn('id="slidecast-data"', viewer_html)
        self.assertNotIn(slidecast_pack.VIEWER_PLACEHOLDER, viewer_html)
        self.assertEqual(ru_dir.name, "demo-ru")
        self.assertEqual(en_dir.name, "demo-en")
        self.assertEqual(es_dir.name, "demo-es")

    def test_pack_narrated_deepdive_svg_via_deepdive_cli(self) -> None:
        _make_bundle(
            self.repo / "output/deepdives/arch-ru.slidecast",
            bundle_id="arch-ru",
            lang="ru",
            mode="deepdive",
            title="Архитектура",
            audio_bytes=b"RU-AAC-PAYLOAD",
            vtt_text="WEBVTT\n\n00:00:00.000 --> 00:00:03.000\n<v Alex>Привет.\n",
        )
        _make_bundle(
            self.repo / "output/deepdives/arch-en.slidecast",
            bundle_id="arch-en",
            lang="en",
            mode="deepdive",
            title="Architecture",
            audio_bytes=b"EN-AAC-PAYLOAD",
            vtt_text="WEBVTT\n\n00:00:00.000 --> 00:00:03.000\n<v Alex>Hello.\n",
        )

        rc = deepdive_cli.main(
            [
                "pack",
                "arch-ru",
                "arch-en",
                "--default-lang",
                "en",
                "--project-root",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 0)

        pack_path = self.repo / "output/deepdives/arch.slidecast.json"
        viewer_path = self.repo / "output/deepdives/arch.preview.html"
        ru_m4a = self.repo / "output/deepdives/arch.ru.m4a"
        en_m4a = self.repo / "output/deepdives/arch.en.m4a"
        self.assertTrue(pack_path.is_file())
        self.assertTrue(viewer_path.is_file())
        self.assertEqual(ru_m4a.read_bytes(), b"RU-AAC-PAYLOAD")
        self.assertEqual(en_m4a.read_bytes(), b"EN-AAC-PAYLOAD")

        data = json.loads(pack_path.read_text(encoding="utf-8"))
        self.assertEqual(data["default_lang"], "en")
        self.assertEqual(data["langs"]["ru"]["audio"]["file"], "arch.ru.m4a")
        self.assertEqual(len(data["langs"]["ru"]["audio"]["sha256"]), 64)
        self.assertIn("Привет.", data["langs"]["ru"]["subtitles_vtt"])
        self.assertEqual(len(data["langs"]["en"]["timeline"]), 2)

    def test_pack_webp_deduplicates_assets_by_sha256(self) -> None:
        b1 = _make_bundle(
            self.repo / "bundles/b-en",
            bundle_id="marp-en",
            lang="en",
            slide_format="webp",
            width=1600,
            height=900,
        )
        b2 = _make_bundle(
            self.repo / "bundles/b-es",
            bundle_id="marp-es",
            lang="es",
            slide_format="webp",
            width=1600,
            height=900,
        )
        # Make one slide byte-identical across languages to verify deduplication
        identical = b"IDENTICAL-WEBP-BYTES"
        (b1 / "slides/light/01.webp").write_bytes(identical)
        (b2 / "slides/light/01.webp").write_bytes(identical)

        out = self.repo / "out/marp.slidecast.json"
        res = slidecast_pack.pack_slidecast([b1, b2], out_path=out, pack_id="marp")
        self.assertEqual(res.slide_format, "webp")
        # 2 langs * 2 slides * 2 themes = 8 slides, minus 1 duplicate = 7 unique asset files
        self.assertEqual(len(res.copied_assets), 7)
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(
            data["langs"]["en"]["slides"][0]["light"],
            data["langs"]["es"]["slides"][0]["light"],
        )
        self.assertTrue((out.parent / data["langs"]["en"]["slides"][0]["light"]).is_file())

    def test_pack_html_slide_format_inlines_fragments_and_generates_viewer(self) -> None:
        b_ru = _make_bundle(
            self.repo / "output/slidecasts/web-ru",
            bundle_id="web-ru",
            lang="ru",
            slide_format="html",
            title="Веб",
        )
        b_en = _make_bundle(
            self.repo / "output/slidecasts/web-en",
            bundle_id="web-en",
            lang="en",
            slide_format="html",
            title="Web",
        )
        out = self.repo / "output/slidecasts/web.slidecast.json"
        res = slidecast_pack.pack_slidecast([b_ru, b_en], out_path=out, pack_id="web")
        self.assertEqual(res.slide_format, "html")
        self.assertEqual(res.copied_assets, ())
        assert res.viewer_path is not None and res.viewer_path.is_file()
        data = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(data["slide_format"], "html")
        self.assertIn("sc-slide", data["langs"]["ru"]["slides"][0]["light"])
        self.assertIn("en-dark-intro.md#1", data["langs"]["en"]["slides"][1]["dark"])

    def test_pack_preserves_speakers_and_embeds_audio_only_in_viewer(self) -> None:
        import base64

        speakers = [
            {"name": "Alex", "role": "Host"},
            {"name": "Maya", "role": "Architect"},
            {"name": "Sam", "role": "Skeptic"},
        ]
        _make_bundle(
            self.repo / "output/deepdives/trio-en.slidecast",
            bundle_id="trio-en",
            lang="en",
            mode="deepdive",
            slide_format="html",
            audio_bytes=b"FAKE-M4A-EMBED",
            speakers=speakers,
        )
        _make_bundle(
            self.repo / "output/deepdives/trio-ru.slidecast",
            bundle_id="trio-ru",
            lang="ru",
            mode="deck",
            slide_format="html",
        )

        rc = deepdive_cli.main(
            [
                "pack",
                "trio-en",
                "trio-ru",
                "--name",
                "trio",
                "--embed-audio",
                "--project-root",
                str(self.repo),
            ]
        )
        self.assertEqual(rc, 0)

        pack_path = self.repo / "output/deepdives/trio.slidecast.json"
        viewer_path = self.repo / "output/deepdives/trio.preview.html"
        pack_data = json.loads(pack_path.read_text(encoding="utf-8"))
        self.assertEqual(pack_data["langs"]["en"]["speakers"], speakers)
        self.assertNotIn("data_uri", pack_data["langs"]["en"]["audio"])

        viewer_html = viewer_path.read_text(encoding="utf-8")
        marker = '<script type="application/json" id="slidecast-data">'
        start = viewer_html.index(marker) + len(marker)
        end = viewer_html.index("</script>", start)
        viewer_data = json.loads(viewer_html[start:end])
        expected_uri = "data:audio/mp4;base64," + base64.b64encode(b"FAKE-M4A-EMBED").decode("ascii")
        self.assertEqual(viewer_data["langs"]["en"]["audio"]["data_uri"], expected_uri)
        self.assertEqual(viewer_data["langs"]["ru"]["mode"], "deck")

        # Repacking with EN now silent removes the obsolete trio.en.m4a sidecar cleanly
        self.assertTrue((self.repo / "output/deepdives/trio.en.m4a").is_file())
        b_en_silent = _make_bundle(
            self.repo / "output/deepdives/trio-en-silent.slidecast",
            bundle_id="trio-en",
            lang="en",
            mode="deck",
            slide_format="html",
        )
        slidecast_pack.pack_slidecast(
            [b_en_silent, self.repo / "output/deepdives/trio-ru.slidecast"],
            out_path=pack_path,
            pack_id="trio",
        )
        self.assertFalse((self.repo / "output/deepdives/trio.en.m4a").exists())


class TestSlidecastPackEdgeCases(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_mixed_deepdive_and_silent_deck_plus_no_viewer_and_script_escape(self) -> None:
        dd = _make_bundle(
            self.repo / "output/deepdives/mix-ru.slidecast",
            bundle_id="mix-ru",
            lang="ru",
            mode="deepdive",
            title="Test </script><script>alert(1)</script>",
            svg_override='<svg viewBox="0 0 10 10"><image href="data:image/svg+xml;base64,PHN2Zz48L3N2Zz4="/></svg>',
        )
        deck = _make_bundle(
            self.repo / "output/slidecasts/mix-en",
            bundle_id="mix-en",
            lang="en",
            mode="deck",
            title="Silent English",
            svg_override='<svg viewBox="0 0 10 10"><text>OK</text></svg>',
        )

        out_no_viewer = self.repo / "out/mix-nv.slidecast.json"
        res_nv = slidecast_pack.pack_slidecast(
            [dd, deck],
            out_path=out_no_viewer,
            pack_id="mix-nv",
            write_viewer=False,
        )
        self.assertIsNone(res_nv.viewer_path)
        self.assertFalse(slidecast_pack.default_viewer_path(out_no_viewer).exists())

        # Now verify HTML escaping prevents raw </script> inside embedded JSON
        out_with_viewer = self.repo / "out/mix.slidecast.json"
        res = slidecast_pack.pack_slidecast([dd, deck], out_path=out_with_viewer, pack_id="mix")
        assert res.viewer_path is not None
        html = res.viewer_path.read_text(encoding="utf-8")
        marker = '<script type="application/json" id="slidecast-data">'
        start = html.index(marker) + len(marker)
        end = html.index("</script>", start)
        embedded_chunk = html[start:end]
        self.assertNotIn("</script", embedded_chunk.lower())
        parsed = json.loads(embedded_chunk)
        self.assertEqual(parsed["langs"]["ru"]["mode"], "deepdive")
        self.assertEqual(parsed["langs"]["en"]["mode"], "deck")
        self.assertIn("</script>", parsed["langs"]["ru"]["title"])

    def test_single_target_keeps_lang_suffix_in_pack_id(self) -> None:
        b = _make_bundle(self.repo / "output/slidecasts/solo-ru", bundle_id="solo-ru", lang="ru")
        pack_id = slidecast_pack.resolve_pack_id([b])
        self.assertEqual(pack_id, "solo-ru")


class TestSlidecastPackNegativeCases(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_rejects_embedded_raster_in_svg(self) -> None:
        b = _make_bundle(
            self.repo / "b-bad",
            bundle_id="bad",
            lang="en",
            svg_override='<svg><image href="data:image/png;base64,AAA"/></svg>',
        )
        with self.assertRaisesRegex(ValueError, "embedded raster"):
            slidecast_pack.pack_slidecast([b], out_path=self.repo / "out/bad.slidecast.json", pack_id="bad")

    def test_rejects_script_and_raster_in_html_slides(self) -> None:
        b_script = _make_bundle(
            self.repo / "b-html-xss",
            bundle_id="badhtml",
            lang="en",
            slide_format="html",
            svg_override='<section class="sc-slide"><script>alert(1)</script></section>',
        )
        with self.assertRaisesRegex(ValueError, "forbidden <script>"):
            slidecast_pack.pack_slidecast(
                [b_script], out_path=self.repo / "out/badhtml.slidecast.json", pack_id="badhtml"
            )

        b_raster = _make_bundle(
            self.repo / "b-html-raster",
            bundle_id="badhtml2",
            lang="en",
            slide_format="html",
            svg_override='<section class="sc-slide"><img src="data:image/png;base64,AAA"/></section>',
        )
        with self.assertRaisesRegex(ValueError, "embedded raster"):
            slidecast_pack.pack_slidecast(
                [b_raster], out_path=self.repo / "out/badhtml2.slidecast.json", pack_id="badhtml2"
            )

    def test_rejects_duplicate_language(self) -> None:
        b1 = _make_bundle(self.repo / "b1", bundle_id="d1", lang="en")
        b2 = _make_bundle(self.repo / "b2", bundle_id="d2", lang="EN")
        with self.assertRaisesRegex(ValueError, "Duplicate language"):
            slidecast_pack.pack_slidecast([b1, b2], out_path=self.repo / "out/d.slidecast.json", pack_id="d")

    def test_rejects_slide_id_mismatch_across_languages(self) -> None:
        b1 = _make_bundle(self.repo / "b1", bundle_id="d-ru", lang="ru", slide_ids=["title", "a.md#1"])
        b2 = _make_bundle(self.repo / "b2", bundle_id="d-en", lang="en", slide_ids=["title", "b.md#1"])
        with self.assertRaisesRegex(ValueError, "Slide ID parity mismatch"):
            slidecast_pack.pack_slidecast([b1, b2], out_path=self.repo / "out/d.slidecast.json", pack_id="d")

    def test_rejects_mixed_slide_format_and_theme_mismatch(self) -> None:
        b_svg = _make_bundle(self.repo / "b-svg", bundle_id="d-ru", lang="ru", slide_format="svg")
        b_webp = _make_bundle(self.repo / "b-webp", bundle_id="d-en", lang="en", slide_format="webp")
        with self.assertRaisesRegex(ValueError, "Mixed slide_format"):
            slidecast_pack.pack_slidecast([b_svg, b_webp], out_path=self.repo / "out/d.slidecast.json", pack_id="d")

        b_one_theme = _make_bundle(self.repo / "b-light", bundle_id="d-es", lang="es", themes=["light"])
        with self.assertRaisesRegex(ValueError, "Theme mismatch"):
            slidecast_pack.pack_slidecast([b_svg, b_one_theme], out_path=self.repo / "out/d.slidecast.json", pack_id="d")

    def test_rejects_invalid_default_lang_and_pack_name(self) -> None:
        b = _make_bundle(self.repo / "b-ru", bundle_id="d-ru", lang="ru")
        with self.assertRaisesRegex(ValueError, "--default-lang"):
            slidecast_pack.pack_slidecast(
                [b],
                out_path=self.repo / "out/d.slidecast.json",
                pack_id="d",
                default_lang="es",
            )
        with self.assertRaisesRegex(ValueError, "Invalid pack name"):
            slidecast_pack.pack_slidecast(
                [b],
                out_path=self.repo / "out/d.slidecast.json",
                pack_id="../escape",
            )

    def test_rejects_path_traversal_in_manifest(self) -> None:
        b = _make_bundle(self.repo / "b-esc", bundle_id="esc", lang="en")
        outside = self.repo / "secret.svg"
        outside.write_text("<svg/>", encoding="utf-8")
        mf_path = b / "slidecast.json"
        mf = json.loads(mf_path.read_text(encoding="utf-8"))
        mf["slides"][0]["files"]["light"] = "../secret.svg"
        mf_path.write_text(json.dumps(mf), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "escapes bundle directory"):
            slidecast_pack.pack_slidecast([b], out_path=self.repo / "out/esc.slidecast.json", pack_id="esc")

    def test_cli_returns_nonzero_for_missing_bundle(self) -> None:
        rc = presentation.main(["pack", "nonexistent", "--project-root", str(self.repo)])
        self.assertEqual(rc, 1)
        rc_dd = deepdive_cli.main(["pack", "nonexistent", "--project-root", str(self.repo)])
        self.assertEqual(rc_dd, 1)

    def test_rejects_unsafe_lang_and_duplicate_slide_ids(self) -> None:
        b_bad_lang = _make_bundle(self.repo / "b-lang", bundle_id="badlang", lang="../ru")
        with self.assertRaisesRegex(ValueError, "invalid 'lang' value"):
            slidecast_pack.pack_slidecast(
                [b_bad_lang],
                out_path=self.repo / "out/badlang.slidecast.json",
                pack_id="badlang",
            )

        b_dup_id = _make_bundle(
            self.repo / "b-dup",
            bundle_id="dup",
            lang="en",
            slide_ids=["title", "title"],
        )
        with self.assertRaisesRegex(ValueError, "duplicate slide IDs"):
            slidecast_pack.pack_slidecast(
                [b_dup_id],
                out_path=self.repo / "out/dup.slidecast.json",
                pack_id="dup",
            )

    def test_rejects_malformed_speakers_metadata(self) -> None:
        b_bad_spk = _make_bundle(
            self.repo / "b-bad-spk",
            bundle_id="badspk",
            lang="en",
            mode="deepdive",
            speakers=[{"name": "", "role": "Host"}],
        )
        with self.assertRaisesRegex(ValueError, "speakers\\[0\\]\\.name"):
            slidecast_pack.pack_slidecast(
                [b_bad_spk],
                out_path=self.repo / "out/badspk.slidecast.json",
                pack_id="badspk",
            )


if __name__ == "__main__":
    unittest.main()
