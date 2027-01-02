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
        self.assertEqual(sorted(engines.keys()), ["cosyvoice", "kokoro"])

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


class TestSlidecastVttAndSpanishVoices(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.pres_src = self.repo / "docs" / "presentations" / "src" / "arch"
        self.pres_src.mkdir(parents=True)
        (self.pres_src / "Presentation.toml").write_text(
            '[presentation]\ntitle = "Arch"\nformats = ["slidecast"]\n[[segments]]\nfile = "intro.md"\n',
            encoding="utf-8",
        )
        self.src_bundle = self.repo / "output" / "slidecasts" / "arch"
        (self.src_bundle / "slides" / "light").mkdir(parents=True)
        (self.src_bundle / "slides" / "dark").mkdir(parents=True)
        (self.src_bundle / "slides" / "light" / "01.webp").write_bytes(b"WEBP-L1")
        (self.src_bundle / "slides" / "light" / "02.webp").write_bytes(b"WEBP-L2")
        (self.src_bundle / "slides" / "dark" / "01.webp").write_bytes(b"WEBP-D1")
        (self.src_bundle / "slides" / "dark" / "02.webp").write_bytes(b"WEBP-D2")

        import json

        (self.src_bundle / "slidecast.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "id": "arch",
                    "lang": "es",
                    "master": "arch-ru",
                    "mode": "deck",
                    "engine": "marp",
                    "slide_format": "webp",
                    "aspect_ratio": "16:9",
                    "width": 1600,
                    "height": 900,
                    "themes": ["light", "dark"],
                    "title": "Arch ES",
                    "slides": [
                        {
                            "id": "title",
                            "index": 1,
                            "heading": "Arch ES",
                            "chapter_index": 0,
                            "notes": "",
                            "files": {
                                "light": "slides/light/01.webp",
                                "dark": "slides/dark/01.webp",
                            },
                        },
                        {
                            "id": "intro.md#1",
                            "index": 2,
                            "heading": "Overview",
                            "chapter_index": 1,
                            "notes": "Notes",
                            "files": {
                                "light": "slides/light/02.webp",
                                "dark": "slides/dark/02.webp",
                            },
                        },
                    ],
                    "chapters": [
                        {"index": 1, "id": "intro.md", "title": "Intro", "slide_id": "intro.md#1"}
                    ],
                }
            ),
            encoding="utf-8",
        )

        self.dd_src = self.repo / "docs" / "deepdives" / "src" / "arch"
        self.dd_src.mkdir(parents=True)
        (self.dd_src / "DeepDive.toml").write_text(
            '[deepdive]\n'
            'title = "Arch Deep Dive"\n'
            'lang = "es"\n'
            'engine = "kokoro"\n'
            'formats = ["slidecast"]\n'
            'presentation = "arch"\n'
            'turn_pause_ms = 100\n'
            'same_speaker_pause_ms = 50\n'
            'segment_pause_ms = 200\n\n'
            '[voices]\n'
            'Alex = { voice = "em_alex", speed = 1.08 }\n'
            'Maya = { voice = "ef_dora", speed = 1.05 }\n\n'
            '[lint]\n'
            'min_words = 5\n\n'
            '[[segments]]\n'
            'file = "intro.md"\n'
            'title = "Apertura"\n',
            encoding="utf-8",
        )
        (self.dd_src / "intro.md").write_text(
            "<!-- slide: title -->\n"
            "**Alex:** Hola equipo, hoy revisamos la arquitectura.\n\n"
            "**Maya:** Vamos paso a paso sin perder detalles.\n\n"
            "<!-- slide: intro.md#1 -->\n"
            "**Alex:** Aquí vemos el flujo principal del sistema.\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_vtt_formatting_escaping_and_spanish_voice_defaults(self) -> None:
        vtt = common.build_vtt_content(
            [(0.0, 2.5, "Alex & Co", "Use `<tag>` & check **bold** text.")]
        )
        self.assertTrue(vtt.startswith("WEBVTT\n\n"))
        self.assertIn("00:00:00.000 --> 00:00:02.500", vtt)
        self.assertIn("<v Alex &amp; Co>Use &lt;tag&gt; &amp; check bold text.", vtt)

        es_voices = cli.default_voices_toml("kokoro", "es")
        self.assertIn("em_alex", es_voices)
        self.assertIn("ef_dora", es_voices)

        rc = cli.main(
            ["init", "ep-es", "--project-root", str(self.repo), "--lang", "es", "--formats", "slidecast"]
        )
        self.assertEqual(rc, 0)
        mf_text = (self.repo / "docs" / "deepdives" / "src" / "ep-es" / "DeepDive.toml").read_text(
            encoding="utf-8"
        )
        self.assertIn("em_alex", mf_text)
        self.assertIn('"slidecast"', mf_text)

    def test_slidecast_pipeline_build_preview_up_to_date_and_list(self) -> None:
        import contextlib, io, json
        from unittest import mock

        cache_dir = self.repo / ".cache" / "deepdive"
        out_dir = self.repo / "output" / "deepdives"
        ffmpeg_cmds: list[list[str]] = []

        def fake_synth(_text: str, _voice: common.VoiceSpec, out_wav: Path) -> None:
            common.write_silence_wav(out_wav, 500)

        def fake_norm(raw_wav: Path, dst_wav: Path, sample_rate: int = common.TARGET_SAMPLE_RATE) -> None:
            dst_wav.write_bytes(raw_wav.read_bytes())

        def fake_ffmpeg_run(cmd: list[str], **_kwargs):
            ffmpeg_cmds.append(cmd)
            Path(cmd[-1]).write_bytes(b"FTYPM4A")
            return mock.Mock(returncode=0, stderr="")

        with (
            mock.patch.object(common, "normalize_clip_wav", side_effect=fake_norm),
            mock.patch.object(common.shutil, "which", return_value="/usr/bin/ffmpeg"),
            mock.patch.object(common.subprocess, "run", side_effect=fake_ffmpeg_run),
        ):
            rc = common.run_engine_pipeline(
                engine_name="kokoro",
                engine_version="1.0.0",
                synthesize_fn=fake_synth,
                manifest_path=self.dd_src / "DeepDive.toml",
                repo_root=self.repo,
                cache_dir=cache_dir,
                output_dir=out_dir,
                action="build",
            )
            self.assertEqual(rc, 0)
            self.assertEqual(len(ffmpeg_cmds), 1)
            self.assertIn("-f", ffmpeg_cmds[0])
            self.assertIn("mp4", ffmpeg_cmds[0])
            self.assertIn("+faststart", ffmpeg_cmds[0])

            out_bundle = out_dir / "arch.slidecast"
            self.assertTrue((out_bundle / "audio.m4a").is_file())
            self.assertTrue((out_bundle / "subtitles.vtt").is_file())
            self.assertTrue((out_bundle / "slides" / "light" / "01.webp").is_file())
            self.assertTrue((out_bundle / "slides" / "dark" / "02.webp").is_file())

            data = json.loads((out_bundle / "slidecast.json").read_text(encoding="utf-8"))
            self.assertEqual(data["schema_version"], 1)
            self.assertEqual(data["mode"], "deepdive")
            self.assertEqual(data["master"], "arch-ru")
            self.assertEqual(data["audio"]["file"], "audio.m4a")
            self.assertEqual(data["subtitles"]["file"], "subtitles.vtt")
            # Two consecutive turns on 'title' merged + one turn on 'intro.md#1' -> 2 timeline entries
            self.assertEqual([t["slide_id"] for t in data["timeline"]], ["title", "intro.md#1"])
            self.assertEqual(data["timeline"][0]["start_ms"], 0)
            self.assertEqual(data["timeline"][-1]["end_ms"], data["audio"]["duration_ms"])
            self.assertEqual(len(data["chapters"]), 1)
            self.assertEqual(data["chapters"][0]["title"], "Apertura")

            # Repeat build skips as up-to-date
            ffmpeg_cmds.clear()
            rc_again = common.run_engine_pipeline(
                engine_name="kokoro",
                engine_version="1.0.0",
                synthesize_fn=fake_synth,
                manifest_path=self.dd_src / "DeepDive.toml",
                repo_root=self.repo,
                cache_dir=cache_dir,
                output_dir=out_dir,
                action="build",
            )
            self.assertEqual(rc_again, 0)
            self.assertEqual(ffmpeg_cmds, [])

            # Preview writes to .cache/deepdive/<slug>/preview.slidecast
            rc_prev = common.run_engine_pipeline(
                engine_name="kokoro",
                engine_version="1.0.0",
                synthesize_fn=fake_synth,
                manifest_path=self.dd_src / "DeepDive.toml",
                repo_root=self.repo,
                cache_dir=cache_dir,
                output_dir=out_dir,
                action="preview",
                formats_override=["slidecast"],
            )
            self.assertEqual(rc_prev, 0)
            self.assertTrue((cache_dir / "arch" / "preview.slidecast" / "slidecast.json").is_file())

        # Host cmd_list detects built slidecast
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(cli.main(["list", "--project-root", str(self.repo)]), 0)
        self.assertIn("built=[slidecast]", buf.getvalue())

    def test_slidecast_negative_cases_and_atomic_cleanup(self) -> None:
        import json
        from unittest import mock

        # Missing presentation rejected in lint_script
        no_pres = self.repo / "docs" / "deepdives" / "src" / "nopres"
        no_pres.mkdir(parents=True)
        (no_pres / "DeepDive.toml").write_text(
            '[deepdive]\ntitle = "No Pres"\nformats = ["slidecast"]\n'
            '[voices]\nAlex = { voice = "am_michael" }\n'
            '[[segments]]\nfile = "intro.md"\n',
            encoding="utf-8",
        )
        (no_pres / "intro.md").write_text("**Alex:** Hello there friends.\n", encoding="utf-8")
        cfg_np = common.parse_manifest(no_pres / "DeepDive.toml")
        items_np, perrs_np = common.load_script(cfg_np)
        errs_np, warns_np, _ = common.lint_script(cfg_np, items_np, perrs_np, repo_root=self.repo)
        self.assertTrue(any("format 'slidecast' requires deepdive.presentation" in e for e in errs_np))
        self.assertTrue(any("no initial '<!-- slide:" in w for w in warns_np))

        # Invalid slide ref fails before TTS synthesis
        (self.dd_src / "intro.md").write_text(
            "<!-- slide: missing.md#9 -->\n**Alex:** Hola amigos todos aqui.\n",
            encoding="utf-8",
        )
        synth_called = False

        def fail_if_called(_t, _v, _p):
            nonlocal synth_called
            synth_called = True

        rc_bad = common.run_engine_pipeline(
            engine_name="kokoro",
            engine_version="1.0.0",
            synthesize_fn=fail_if_called,
            manifest_path=self.dd_src / "DeepDive.toml",
            repo_root=self.repo,
            cache_dir=self.repo / ".cache" / "deepdive",
            output_dir=self.repo / "output" / "deepdives",
            action="build",
        )
        self.assertEqual(rc_bad, 1)
        self.assertFalse(synth_called)

        # Path traversal inside source slidecast.json rejected
        bad_sc = json.loads((self.src_bundle / "slidecast.json").read_text(encoding="utf-8"))
        bad_sc["slides"][0]["files"]["light"] = "../../etc/hosts"
        (self.src_bundle / "slidecast.json").write_text(json.dumps(bad_sc), encoding="utf-8")
        with self.assertRaises(ValueError):
            common.load_slidecast_manifest(self.repo, "arch")

        # Restore valid slidecast.json & test ffmpeg failure cleans staging dir without breaking existing bundle
        bad_sc["slides"][0]["files"]["light"] = "slides/light/01.webp"
        (self.src_bundle / "slidecast.json").write_text(json.dumps(bad_sc), encoding="utf-8")
        (self.dd_src / "intro.md").write_text(
            "<!-- slide: title -->\n**Alex:** Hola equipo, hoy revisamos la arquitectura.\n",
            encoding="utf-8",
        )
        existing = self.repo / "output" / "deepdives" / "arch.slidecast"
        existing.mkdir(parents=True)
        (existing / "slidecast.json").write_text('{"keep": true}\n', encoding="utf-8")

        def fake_synth(_t, _v, out_wav: Path) -> None:
            common.write_silence_wav(out_wav, 300)

        def fake_norm(raw_wav: Path, dst_wav: Path, sample_rate: int = common.TARGET_SAMPLE_RATE) -> None:
            dst_wav.write_bytes(raw_wav.read_bytes())

        with (
            mock.patch.object(common, "normalize_clip_wav", side_effect=fake_norm),
            mock.patch.object(common.shutil, "which", return_value="/usr/bin/ffmpeg"),
            mock.patch.object(common.subprocess, "run", return_value=mock.Mock(returncode=1, stderr="encode fail")),
        ):
            with self.assertRaises(RuntimeError):
                common.run_engine_pipeline(
                    engine_name="kokoro",
                    engine_version="1.0.0",
                    synthesize_fn=fake_synth,
                    manifest_path=self.dd_src / "DeepDive.toml",
                    repo_root=self.repo,
                    cache_dir=self.repo / ".cache" / "deepdive",
                    output_dir=self.repo / "output" / "deepdives",
                    action="build",
                    force=True,
                )
        self.assertIn('"keep": true', (existing / "slidecast.json").read_text(encoding="utf-8"))
        self.assertEqual(list((self.repo / "output" / "deepdives").glob("*.tmp")), [])

    def test_ensure_presentation_slidecast_skips_fresh_and_builds_missing(self) -> None:
        from unittest import mock

        with mock.patch.object(cli.subprocess, "run") as m_run:
            # Already fresh -> should not invoke presentation.py
            cli.ensure_presentation_slidecast(self.repo, "arch")
            m_run.assert_not_called()

            # Remove slidecast.json -> must invoke presentation.py build --formats slidecast
            (self.src_bundle / "slidecast.json").unlink()
            m_run.return_value = mock.Mock(returncode=0)
            cli.ensure_presentation_slidecast(self.repo, "arch")
            m_run.assert_called_once()
            cmd = m_run.call_args[0][0]
            self.assertIn("build", cmd)
            self.assertIn("slidecast", cmd)

        # Reject option-injection and path-traversal presentation names
        with self.assertRaises(SystemExit):
            cli.ensure_presentation_slidecast(self.repo, "--force")
        with self.assertRaises(SystemExit):
            cli.ensure_presentation_slidecast(self.repo, "../escape")
        with self.assertRaises(SystemExit):
            cli.ensure_presentation_slides(self.repo, "../escape")

    def test_assemble_slidecast_sub_millisecond_timeline_remains_monotonic(self) -> None:
        import json
        from unittest import mock

        cfg = common.parse_manifest(self.dd_src / "DeepDive.toml")
        _, src_manifest = common.load_slidecast_manifest(self.repo, "arch")
        out_bundle = self.repo / "output" / "deepdives" / "tiny.slidecast"
        wav = self.repo / "tiny.wav"
        common.write_silence_wav(wav, 1)

        def fake_audio(_clips, dst: Path, _fmt: str, **_kwargs) -> None:
            dst.write_bytes(b"M4A")

        with mock.patch.object(common, "assemble_audio", side_effect=fake_audio):
            common.assemble_slidecast(
                cfg=cfg,
                engine_name="kokoro",
                source_bundle_dir=self.src_bundle,
                source_manifest=src_manifest,
                clip_paths=[wav],
                slide_id_cues=[("title", 1, 0.0002), ("intro.md#1", 1, 0.0002), ("title", 1, 0.0002)],
                chapters=[("intro.md", "Apertura", 0, 1)],
                subtitles=[(0.0, 0.001, "Alex", "Hi")],
                total_duration_secs=0.0006,
                output_dir=out_bundle,
                normalize_loudness=False,
                metadata={},
            )
        data = json.loads((out_bundle / "slidecast.json").read_text(encoding="utf-8"))
        tl = data["timeline"]
        self.assertEqual(len(tl), 3)
        for entry in tl:
            self.assertLess(entry["start_ms"], entry["end_ms"])
        self.assertEqual(tl[-1]["end_ms"], data["audio"]["duration_ms"])

    def test_three_persona_roles_cache_invariance_and_init_speakers(self) -> None:
        import json
        from unittest import mock

        # Happy: init --speakers 3 across en/ru/es + --presentation
        for slug, lang, expected_engine, expected_names, expected_third_voice in (
            ("trio-en", "en", "kokoro", ["Hannah", "Michael", "Sam"], "am_adam"),
            ("trio-ru", "ru", "cosyvoice", ["Оксана", "Евгений", "Виктор"], "ru_ludvig"),
            ("trio-es", "es", "kokoro", ["Blanca", "Alejandro", "Mateo"], "em_santa"),
        ):
            rc = cli.main(
                [
                    "init",
                    slug,
                    "--project-root",
                    str(self.repo),
                    "--lang",
                    lang,
                    "--formats",
                    "slidecast",
                    "--speakers",
                    "3",
                    "--presentation",
                    "arch",
                ]
            )
            self.assertEqual(rc, 0)
            mf_path = self.repo / "docs" / "deepdives" / "src" / slug / "DeepDive.toml"
            cfg = common.parse_manifest(mf_path)
            self.assertEqual(cfg.engine, expected_engine)
            self.assertEqual(list(cfg.voices.keys()), expected_names)
            third = expected_names[2]
            self.assertEqual(cfg.voices[third].voice, expected_third_voice)
            self.assertEqual(cfg.presentation, "arch")
            intro_txt = (mf_path.parent / "intro.md").read_text(encoding="utf-8")
            self.assertIn(f"**{third}:**", intro_txt)

        # Edge: changing VoiceSpec.role does not alter TTS turn_cache_key
        v_a = common.VoiceSpec(speaker="Sam", voice="am_adam", speed=1.1, lang="en", role="Skeptic")
        v_b = common.VoiceSpec(speaker="Sam", voice="am_adam", speed=1.1, lang="en", role="Reviewer")
        self.assertEqual(
            common.turn_cache_key("kokoro", "1.0.0", v_a, "Check latency."),
            common.turn_cache_key("kokoro", "1.0.0", v_b, "Check latency."),
        )

        # Happy: assemble_slidecast emits speakers metadata with roles
        trio_cfg = common.parse_manifest(self.repo / "docs" / "deepdives" / "src" / "trio-en" / "DeepDive.toml")
        _, src_manifest = common.load_slidecast_manifest(self.repo, "arch")
        out_bundle = self.repo / "output" / "deepdives" / "trio.slidecast"
        wav = self.repo / "trio.wav"
        common.write_silence_wav(wav, 100)
        with mock.patch.object(common, "assemble_audio", side_effect=lambda _c, dst, _f, **_k: dst.write_bytes(b"M4A")):
            common.assemble_slidecast(
                cfg=trio_cfg,
                engine_name="kokoro",
                source_bundle_dir=self.src_bundle,
                source_manifest=src_manifest,
                clip_paths=[wav],
                slide_id_cues=[("title", 1, 0.5)],
                chapters=[("intro.md", "Opening", 0, 500)],
                subtitles=[(0.0, 0.5, "Sam", "Hi")],
                total_duration_secs=0.5,
                output_dir=out_bundle,
                normalize_loudness=False,
                metadata={},
            )
        sc_data = json.loads((out_bundle / "slidecast.json").read_text(encoding="utf-8"))
        self.assertEqual(
            sc_data["speakers"],
            [
                {"name": "Hannah", "role": "Host"},
                {"name": "Michael", "role": "Expert"},
                {"name": "Sam", "role": "Skeptic"},
            ],
        )

        # Negative: declared speaker with 0 spoken turns emits warning; non-string role rejected
        (self.repo / "docs" / "deepdives" / "src" / "trio-en" / "intro.md").write_text(
            "<!-- slide: title -->\n**Hannah:** Hello.\n**Michael:** Hi.\n",
            encoding="utf-8",
        )
        items, perrs = common.load_script(trio_cfg)
        _errs, warns, _stats = common.lint_script(trio_cfg, items, perrs, repo_root=self.repo)
        self.assertTrue(any("declared speaker 'Sam' has 0 spoken turns" in w for w in warns))

        bad_role_mf = self.repo / "bad_role.toml"
        bad_role_mf.write_text(
            '[deepdive]\ntitle = "Bad"\n[voices]\nAlex = { voice = "am_michael", role = 42 }\n'
            '[[segments]]\nfile = "intro.md"\n',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "role must be a string"):
            common.parse_manifest(bad_role_mf)

        with self.assertRaises(SystemExit):
            cli.main(["init", "quad", "--project-root", str(self.repo), "--speakers", "4"])

    def test_cosyvoice_engine_discovery_models_cache_and_voice_resolution(self) -> None:
        import importlib.util
        import os
        from unittest import mock

        # Happy: cosyvoice engine discovered and models cache resolves via env / XDG / HOME
        engines = cli.discover_engines()
        self.assertIn("cosyvoice", engines)
        self.assertEqual(engines["cosyvoice"].default_image, "ghcr.io/oldienki/deepdive-cosyvoice:latest")

        custom_models = self.repo / "ext_models"
        with mock.patch.dict(os.environ, {"DEEPDIVE_MODELS_DIR": str(custom_models)}, clear=False):
            self.assertEqual(cli.resolve_models_cache_dir(), custom_models.resolve())

        # Load cosyvoice runner on host (zero torch imports at import time)
        runner_path = Path(cli.ENGINES_DIR) / "cosyvoice" / "runner.py"
        spec = importlib.util.spec_from_file_location("cosyvoice_runner", runner_path)
        assert spec and spec.loader
        cv_runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cv_runner)

        # Happy: built-in ru_sofia and ru_filip resolve to bundled OGG files with Russian prompt text
        for vid in ("ru_sofia", "ru_filip", "ru_ludvig", "ru_tanja", "ru_lidiya"):
            spk_id, ref_path, prompt = cv_runner.resolve_voice_reference(vid, repo_root=self.repo)
            self.assertEqual(spk_id, vid)
            self.assertTrue(ref_path.is_file(), f"missing voice file for {vid}")
            self.assertGreater(len(prompt), 10)

        # Edge: custom repo-relative ref:<path> with and without prompt transcript
        custom_ref = self.repo / "docs" / "deepdives" / "custom.wav"
        custom_ref.parent.mkdir(parents=True, exist_ok=True)
        common.write_silence_wav(custom_ref, 100)
        spk_xl, path_xl, prompt_xl = cv_runner.resolve_voice_reference(
            "ref:docs/deepdives/custom.wav", repo_root=self.repo
        )
        self.assertEqual(spk_xl, "custom:docs/deepdives/custom.wav")
        self.assertEqual(path_xl, custom_ref.resolve())
        self.assertEqual(prompt_xl, "")

        _, _, prompt_zs = cv_runner.resolve_voice_reference(
            "ref:docs/deepdives/custom.wav|Привет мир", repo_root=self.repo
        )
        self.assertEqual(prompt_zs, "Привет мир")

        # Happy: audiocpp command and request entry builder produce valid zero-shot & cross-lingual payloads
        cmd = cv_runner._build_audiocpp_cmd(
            cli_bin=Path("/opt/audiocpp/audiocpp_cli"),
            model_path=Path("/opt/deepdive/models-cache/audio-cpp/cosyvoice3-q8_0.gguf"),
            req_file=Path("/tmp/reqs.json"),
            out_dir=Path("/tmp/out"),
            threads=8,
            backend_impl="optimized_v1",
        )
        self.assertIn("--request-sequence", cmd)
        self.assertIn("optimized_v1", cmd)
        self.assertIn("cosyvoice3.conv1d_direct=auto", cmd)

        req_zs = cv_runner._build_request_entry(
            req_id="k1",
            text="Привет",
            voice=common.VoiceSpec(speaker="Оксана", voice="ru_sofia", speed=1.1, lang="ru"),
            ref_wav=custom_ref,
            prompt_text="Эталонный текст",
        )
        self.assertEqual(req_zs["options"]["template_name"], "zero_shot")
        self.assertAlmostEqual(req_zs["options"]["speed"], 1.1)
        self.assertEqual(req_zs["reference_text"], "Эталонный текст")

        req_xl = cv_runner._build_request_entry(
            req_id="k2",
            text="Привет",
            voice=common.VoiceSpec(speaker="Оксана", voice="ref:x.wav", speed=1.0, lang="ru"),
            ref_wav=custom_ref,
            prompt_text="",
        )
        self.assertEqual(req_xl["options"]["template_name"], "cross_lingual")
        self.assertNotIn("reference_text", req_xl)

        # Negative: unknown voice ID and path-traversal ref rejected
        with self.assertRaisesRegex(ValueError, "not found"):
            cv_runner.resolve_voice_reference("ru_nonexistent", repo_root=self.repo)
        with self.assertRaisesRegex(ValueError, "escapes repository root"):
            cv_runner.resolve_voice_reference("ref:../../etc/passwd", repo_root=self.repo)

    def test_pronunciation_three_layer_cascade_wildcards_and_case(self) -> None:
        # Happy: framework defaults apply automatically for RU (пропозал -> proposal, слайдкэст* -> слайдкаст*)
        merged_ru = common.load_pronunciation_dict(lang="ru", engine="cosyvoice", repo_root=self.repo)
        self.assertEqual(merged_ru.get("пропозал"), "proposal")
        self.assertEqual(merged_ru.get("слайдкэст*"), "слайдкаст*")

        spoken = common.prepare_speech_text(
            "Пропозал и многоязычных слайдкэстов для AI и API.",
            merged_ru,
        )
        self.assertEqual(spoken, "proposal и многоязычных слайдкастов для эй ай и эй пи ай.")

        # Edge: ALL-CAPS acronyms stay case-sensitive (lowercase 'pr' does not trigger 'PR' -> 'пи ар')
        self.assertEqual(common.prepare_speech_text("pr and PR", {"PR": "P-R"}), "pr and P-R")

        # Happy: project docs/deepdives/pronunciation.toml overrides framework, episode overrides project,
        # and "" disables an inherited rule cleanly
        proj_pron = self.repo / "docs" / "deepdives" / "pronunciation.toml"
        proj_pron.parent.mkdir(parents=True, exist_ok=True)
        proj_pron.write_text(
            '[all]\n"SysNotes" = "Сис Ноутс"\n\n'
            '[ru]\n"пропозал" = "пропоузал"\n"Git" = "гит-проект"\n\n'
            '[ru.cosyvoice]\n"OpenWrt" = "Open W R T"\n',
            encoding="utf-8",
        )
        mf = self.repo / "docs" / "deepdives" / "src" / "pron-ep" / "DeepDive.toml"
        mf.parent.mkdir(parents=True, exist_ok=True)
        mf.write_text(
            '[deepdive]\ntitle = "Pron"\nlang = "ru"\nengine = "cosyvoice"\n'
            '[voices]\n"Оксана" = { voice = "ru_sofia" }\n'
            '[pronunciation]\n"Git" = ""\n"CustomTerm" = "кастом"\n'
            '[[segments]]\nfile = "intro.md"\n',
            encoding="utf-8",
        )
        (mf.parent / "intro.md").write_text(
            "**Оксана:** Пропозал для SysNotes, OpenWrt, Git и CustomTerm.\n",
            encoding="utf-8",
        )
        cfg = common.parse_manifest(mf, repo_root=self.repo)
        self.assertEqual(cfg.pronunciation["пропозал"], "пропоузал")
        self.assertEqual(cfg.pronunciation["SysNotes"], "Сис Ноутс")
        self.assertEqual(cfg.pronunciation["OpenWrt"], "Open W R T")
        self.assertEqual(cfg.pronunciation["CustomTerm"], "кастом")
        self.assertNotIn("Git", cfg.pronunciation)

        items, errs = common.load_script(cfg)
        self.assertEqual(errs, [])
        turn = next(it for it in items if it.kind == "turn")
        # Subtitles keep original raw_text; TTS receives substituted speech_text
        self.assertIn("Пропозал для SysNotes", turn.raw_text)
        self.assertEqual(turn.speech_text, "пропоузал для Сис Ноутс, Open W R T, Git и кастом.")


if __name__ == "__main__":
    unittest.main()
