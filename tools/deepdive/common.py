#!/usr/bin/env python3
"""Shared Deep Dive dialogue parsing, linting, TTS caching, and ffmpeg audio/video assembly."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import tomllib
import wave
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

COMMON_VERSION = "1.2.0"
TTS_CACHE_VERSION = "1.0.0"
SLIDECAST_SCHEMA_VERSION = 1
SUPPORTED_FORMATS = {"mp3", "opus", "wav", "mp4", "slidecast"}
TARGET_SAMPLE_RATE = 24000
VIDEO_FPS = 24
VIDEO_TIMESCALE = 24000

SPEAKER_RE = re.compile(r"^\*\*([A-Za-zА-Яа-яЁё0-9 _.-]{1,40}):\*\*\s*(.*)$")
PAUSE_RE = re.compile(r"^<!--\s*pause\s*:\s*(\d+(?:\.\d+)?)\s*(ms|s)\s*-->$", re.IGNORECASE)
SLIDE_RE = re.compile(r"^<!--\s*slide\s*:\s*(.+?)\s*-->$", re.IGNORECASE)
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
MD_INLINE_CODE_RE = re.compile(r"`([^`]+)`")
MD_BOLD_RE = re.compile(r"\*\*([^*]+)\*\*|__([^_]+)__")
MD_ITALIC_RE = re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)")

# Unpronounceable pattern detectors for static TTS lint
URL_RE = re.compile(r"https?://\S+", re.IGNORECASE)
UNIX_PATH_RE = re.compile(r"(?:^|[\s(`'\"])/(?:[a-zA-Z0-9._-]+/){2,}[a-zA-Z0-9._-]*")
LONG_HEX_RE = re.compile(r"\b[0-9a-fA-F]{10,}\b")

ISO3_LANG = {
    "en": "eng",
    "ru": "rus",
    "de": "deu",
    "es": "spa",
    "fr": "fra",
    "it": "ita",
    "pt": "por",
    "ja": "jpn",
    "zh": "zho",
}


@dataclass
class VoiceSpec:
    speaker: str
    voice: str
    speed: float = 1.0
    lang: str = ""
    role: str = ""


@dataclass
class SegmentSpec:
    file: str
    title: str = ""
    enabled: bool = True


@dataclass
class LintConfig:
    max_turn_words: int = 85
    min_words: int = 120
    max_words: int = 3000
    max_slide_secs: int = 90


@dataclass
class DeepDiveConfig:
    manifest_path: Path
    src_dir: Path
    slug: str
    title: str
    subtitle: str = ""
    author: str = ""
    date: str = ""
    lang: str = "en"
    engine: str = "kokoro"
    formats: list[str] = field(default_factory=lambda: ["mp3"])
    output_dir_rel: str = "output/deepdives"
    presentation: str = ""
    slide_transition_ms: int = 300
    subtitles: bool = True
    turn_pause_ms: int = 150
    same_speaker_pause_ms: int = 80
    segment_pause_ms: int = 550
    normalize_loudness: bool = True
    voices: dict[str, VoiceSpec] = field(default_factory=dict)
    pronunciation: dict[str, str] = field(default_factory=dict)
    lint: LintConfig = field(default_factory=LintConfig)
    segments: list[SegmentSpec] = field(default_factory=list)


@dataclass
class ScriptItem:
    kind: str  # "turn" | "pause" | "segment_break" | "slide"
    segment_file: str
    line_no: int
    speaker: str = ""
    raw_text: str = ""
    speech_text: str = ""
    pause_ms: int = 0
    slide_ref: str = ""
    segment_title: str = ""


def is_within_roots(path: Path, roots: list[Path]) -> bool:
    resolved = path.resolve()
    for root in roots:
        try:
            resolved.relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


DEFAULT_PRONUNCIATION_FILE = Path(__file__).resolve().parent / "pronunciation.toml"
PROJECT_PRONUNCIATION_REL = Path("docs/deepdives/pronunciation.toml")


def _extract_pronunciation_layer(
    toml_path: Path,
    *,
    lang: str,
    engine: str,
) -> dict[str, str]:
    """Read [all], [<lang>], and [<lang>.<engine>] pronunciation mappings from a TOML file."""
    if not toml_path.is_file():
        return {}
    raw = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {}
    merged: dict[str, str] = {}

    def _apply_table(table: Any) -> None:
        if not isinstance(table, dict):
            return
        for k, v in table.items():
            if isinstance(v, str):
                merged[str(k)] = v

    _apply_table(raw.get("all"))
    lang_tbl = raw.get(lang.lower())
    if isinstance(lang_tbl, dict):
        _apply_table(lang_tbl)
        _apply_table(lang_tbl.get(engine.lower()))
    return merged


def load_pronunciation_dict(
    *,
    lang: str,
    engine: str,
    repo_root: Path | None = None,
    episode_pron: dict[str, str] | None = None,
    framework_path: Path = DEFAULT_PRONUNCIATION_FILE,
) -> dict[str, str]:
    """Merge 3-level pronunciation dictionaries: framework -> project -> episode.

    Setting an entry to "" in a higher-priority layer disables an inherited rule.
    """
    merged: dict[str, str] = {}
    merged.update(_extract_pronunciation_layer(framework_path, lang=lang, engine=engine))
    if repo_root is not None:
        proj_path = (repo_root / PROJECT_PRONUNCIATION_REL).resolve()
        if is_within_roots(proj_path, [repo_root]) and proj_path.is_file():
            merged.update(_extract_pronunciation_layer(proj_path, lang=lang, engine=engine))
    if episode_pron:
        for k, v in episode_pron.items():
            merged[str(k)] = str(v)
    return {k: v for k, v in merged.items() if k and v}


def parse_manifest(manifest_path: Path, *, repo_root: Path | None = None) -> DeepDiveConfig:
    if not manifest_path.is_file():
        raise ValueError(f"Manifest not found: {manifest_path}")
    raw = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    dd = raw.get("deepdive")
    if not isinstance(dd, dict):
        raise ValueError(f"Missing [deepdive] table in {manifest_path}")

    title = str(dd.get("title") or "").strip()
    if not title:
        raise ValueError(f"Missing required deepdive.title in {manifest_path}")

    raw_formats = dd.get("formats")
    if raw_formats is None:
        formats = [str(dd.get("format", "mp3")).lower()]
    elif isinstance(raw_formats, list) and raw_formats:
        formats = [str(f).lower() for f in raw_formats]
    else:
        raise ValueError("deepdive.formats must be a non-empty list of strings")

    for fmt in formats:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format '{fmt}' in {manifest_path} "
                f"(supported: {', '.join(sorted(SUPPORTED_FORMATS))})"
            )

    raw_voices = raw.get("voices")
    if not isinstance(raw_voices, dict) or not raw_voices:
        raise ValueError(f"Missing [voices] table in {manifest_path}")

    lang_default = str(dd.get("lang") or "en").lower()
    voices: dict[str, VoiceSpec] = {}
    for spk, spec in raw_voices.items():
        if isinstance(spec, str):
            voices[spk] = VoiceSpec(speaker=spk, voice=spec, speed=1.0, lang=lang_default)
        elif isinstance(spec, dict):
            voice_id = str(spec.get("voice") or "").strip()
            if not voice_id:
                raise ValueError(f"voices.{spk} is missing required 'voice' field")
            raw_role = spec.get("role", "")
            if raw_role is not None and not isinstance(raw_role, str):
                raise ValueError(f"voices.{spk}.role must be a string in {manifest_path}")
            voices[spk] = VoiceSpec(
                speaker=spk,
                voice=voice_id,
                speed=float(spec.get("speed", 1.0)),
                lang=str(spec.get("lang") or lang_default),
                role=(raw_role or "").strip(),
            )
        else:
            raise ValueError(f"Invalid voices.{spk} entry in {manifest_path}")

    raw_segments = raw.get("segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError(f"Missing [[segments]] entries in {manifest_path}")

    segments: list[SegmentSpec] = []
    for idx, item in enumerate(raw_segments):
        if isinstance(item, str):
            segments.append(SegmentSpec(file=item))
        elif isinstance(item, dict):
            fname = str(item.get("file") or "").strip()
            if not fname:
                raise ValueError(f"segments[{idx}] is missing required 'file' field")
            segments.append(
                SegmentSpec(
                    file=fname,
                    title=str(item.get("title") or ""),
                    enabled=bool(item.get("enabled", True)),
                )
            )
        else:
            raise ValueError(f"Invalid segments[{idx}] entry in {manifest_path}")

    raw_pron = raw.get("pronunciation") or {}
    if not isinstance(raw_pron, dict):
        raise ValueError("[pronunciation] must be a table")
    episode_pron = {str(k): str(v) for k, v in raw_pron.items()}
    engine_name = str(dd.get("engine") or "kokoro").lower()
    pronunciation = load_pronunciation_dict(
        lang=lang_default,
        engine=engine_name,
        repo_root=repo_root,
        episode_pron=episode_pron,
    )

    raw_lint = raw.get("lint") or {}
    lint_cfg = LintConfig(
        max_turn_words=int(raw_lint.get("max_turn_words", 85)),
        min_words=int(raw_lint.get("min_words", 120)),
        max_words=int(raw_lint.get("max_words", 3000)),
        max_slide_secs=int(raw_lint.get("max_slide_secs", 90)),
    )

    src_dir = manifest_path.parent.resolve()
    return DeepDiveConfig(
        manifest_path=manifest_path.resolve(),
        src_dir=src_dir,
        slug=src_dir.name,
        title=title,
        subtitle=str(dd.get("subtitle") or ""),
        author=str(dd.get("author") or ""),
        date=str(dd.get("date") or ""),
        lang=lang_default,
        engine=engine_name,
        formats=formats,
        output_dir_rel=str(dd.get("output_dir") or "output/deepdives"),
        presentation=str(dd.get("presentation") or "").strip(),
        slide_transition_ms=max(0, min(int(dd.get("slide_transition_ms", 300)), 1500)),
        subtitles=bool(dd.get("subtitles", True)),
        turn_pause_ms=int(dd.get("turn_pause_ms", 150)),
        same_speaker_pause_ms=int(dd.get("same_speaker_pause_ms", 80)),
        segment_pause_ms=int(dd.get("segment_pause_ms", 550)),
        normalize_loudness=bool(dd.get("normalize_loudness", True)),
        voices=voices,
        pronunciation=pronunciation,
        lint=lint_cfg,
        segments=segments,
    )


def resolve_active_segments(
    cfg: DeepDiveConfig,
    *,
    only_segment: str | None = None,
) -> list[SegmentSpec]:
    by_file = {s.file: s for s in cfg.segments}
    if only_segment:
        if only_segment in by_file:
            return [by_file[only_segment]]
        candidate = cfg.src_dir / only_segment
        if candidate.is_file():
            return [SegmentSpec(file=only_segment)]
        raise ValueError(f"Segment not found: {only_segment}")
    active = [s for s in cfg.segments if s.enabled]
    if not active:
        raise ValueError("No enabled segments found in DeepDive.toml")
    return active


def strip_markdown_syntax(raw_text: str) -> str:
    """Remove Markdown markup while keeping clean technical spelling (for subtitles & TTS base)."""
    text = COMMENT_RE.sub(" ", raw_text)
    text = MD_LINK_RE.sub(r"\1", text)
    text = MD_INLINE_CODE_RE.sub(r"\1", text)
    text = MD_BOLD_RE.sub(lambda m: m.group(1) or m.group(2) or "", text)
    text = MD_ITALIC_RE.sub(r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def _is_all_caps_acronym(term: str) -> bool:
    letters = [ch for ch in term if ch.isalpha()]
    return bool(letters) and all(ch.isupper() for ch in letters)


def prepare_speech_text(raw_text: str, pronunciation: dict[str, str]) -> str:
    """Clean Markdown syntax and apply pronunciation glossary for natural TTS speech.

    Supports:
    - Exact word/phrase rules: "SHA256" -> "shah two fifty six"
    - Stem wildcard rules: "слайдкэст*" -> "слайдкаст*" (preserves inflected suffix)
    - Case-sensitive matching for ALL-CAPS acronyms (AI, API, PR); case-insensitive otherwise.
    """
    text = strip_markdown_syntax(raw_text)

    for term in sorted(pronunciation, key=lambda k: (len(k.rstrip("*")), not k.endswith("*")), reverse=True):
        replacement = pronunciation[term]
        if not term or not replacement:
            continue
        is_stem = term.endswith("*") and len(term) > 1
        base_term = term[:-1] if is_stem else term
        flags = 0 if _is_all_caps_acronym(base_term) else re.IGNORECASE
        if is_stem:
            base_repl = replacement[:-1] if replacement.endswith("*") else replacement
            pattern = re.compile(
                r"(?<![A-Za-zА-Яа-яЁё0-9_])" + re.escape(base_term) + r"([A-Za-zА-Яа-яЁё0-9_]*)",
                flags,
            )
            text = pattern.sub(lambda m, r=base_repl: r + m.group(1), text)
        else:
            pattern = re.compile(
                r"(?<![A-Za-zА-Яа-яЁё0-9_])" + re.escape(base_term) + r"(?![A-Za-zА-Яа-яЁё0-9_])",
                flags,
            )
            text = pattern.sub(lambda _m, r=replacement: r, text)

    text = re.sub(r"\s*[—–]\s*", ", ", text)
    text = re.sub(r"\s+--\s+", ", ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_segment_markdown(
    segment_file: str,
    markdown: str,
    pronunciation: dict[str, str],
) -> tuple[list[ScriptItem], list[str]]:
    """Parse a dialogue segment file into ordered ScriptItems and structural errors."""
    items: list[ScriptItem] = []
    errors: list[str] = []
    lines = markdown.splitlines()

    cur_speaker: str | None = None
    cur_line_no = 0
    cur_buf: list[str] = []
    in_fence = False

    def flush_turn() -> None:
        nonlocal cur_speaker, cur_buf, cur_line_no
        if cur_speaker is None:
            return
        raw_text = " ".join(part.strip() for part in cur_buf if part.strip()).strip()
        if raw_text:
            items.append(
                ScriptItem(
                    kind="turn",
                    segment_file=segment_file,
                    line_no=cur_line_no,
                    speaker=cur_speaker,
                    raw_text=raw_text,
                    speech_text=prepare_speech_text(raw_text, pronunciation),
                )
            )
        cur_speaker = None
        cur_buf = []
        cur_line_no = 0

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()

        if FENCE_RE.match(line):
            if not in_fence:
                flush_turn()
                in_fence = True
                errors.append(
                    f"{segment_file}:{idx}: fenced code block found inside dialogue "
                    "(paraphrase code into spoken language instead)"
                )
            else:
                in_fence = False
            continue
        if in_fence:
            continue

        if not stripped:
            flush_turn()
            continue

        pm = PAUSE_RE.match(stripped)
        if pm:
            flush_turn()
            val = float(pm.group(1))
            unit = pm.group(2).lower()
            ms = int(round(val * 1000)) if unit == "s" else int(round(val))
            items.append(
                ScriptItem(
                    kind="pause",
                    segment_file=segment_file,
                    line_no=idx,
                    pause_ms=max(50, min(ms, 5000)),
                )
            )
            continue

        slm = SLIDE_RE.match(stripped)
        if slm:
            flush_turn()
            items.append(
                ScriptItem(
                    kind="slide",
                    segment_file=segment_file,
                    line_no=idx,
                    slide_ref=slm.group(1).strip(),
                )
            )
            continue

        if stripped.startswith("<!--") and stripped.endswith("-->"):
            flush_turn()
            continue

        if stripped.startswith("#"):
            flush_turn()
            continue

        sm = SPEAKER_RE.match(stripped)
        if sm:
            flush_turn()
            cur_speaker = sm.group(1).strip()
            cur_line_no = idx
            first_part = sm.group(2).strip()
            if first_part:
                cur_buf.append(first_part)
            continue

        if cur_speaker is not None:
            cur_buf.append(stripped)
        else:
            errors.append(
                f"{segment_file}:{idx}: text outside a '**Speaker:**' turn: '{stripped[:50]}'"
            )

    flush_turn()
    return items, errors


def load_script(
    cfg: DeepDiveConfig,
    *,
    only_segment: str | None = None,
) -> tuple[list[ScriptItem], list[str]]:
    selected = resolve_active_segments(cfg, only_segment=only_segment)
    all_items: list[ScriptItem] = []
    all_errors: list[str] = []

    for seg_idx, seg in enumerate(selected):
        seg_path = (cfg.src_dir / seg.file).resolve()
        if not is_within_roots(seg_path, [cfg.src_dir]):
            raise ValueError(f"Segment path escapes deepdive directory: {seg.file}")
        if not seg_path.is_file():
            raise FileNotFoundError(f"Segment file not found: {seg.file} ({seg_path})")

        all_items.append(
            ScriptItem(
                kind="segment_break",
                segment_file=seg.file,
                line_no=0,
                pause_ms=cfg.segment_pause_ms if seg_idx > 0 else 0,
                segment_title=seg.title or Path(seg.file).stem,
            )
        )

        seg_items, seg_errors = parse_segment_markdown(
            seg.file,
            seg_path.read_text(encoding="utf-8"),
            cfg.pronunciation,
        )
        all_items.extend(seg_items)
        all_errors.extend(seg_errors)

    return all_items, all_errors


def load_slides_manifest(
    repo_root: Path,
    presentation_name: str,
) -> tuple[Path, list[dict[str, Any]]] | None:
    slides_dir = (repo_root / ".cache" / "presentation" / presentation_name / "slides").resolve()
    manifest_file = slides_dir / "manifest.json"
    if not manifest_file.is_file():
        return None
    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        return None
    return slides_dir, slides


def resolve_slide_ref(
    ref: str,
    slides_dir: Path,
    slides: list[dict[str, Any]],
) -> Path:
    cleaned = ref.strip()
    low = cleaned.lower()

    if low in ("title", "cover"):
        for s in slides:
            if s.get("source") == "Presentation.toml":
                return _verified_slide_path(slides_dir, str(s["file"]))
        return _verified_slide_path(slides_dir, str(slides[0]["file"]))

    if cleaned.isdigit():
        num = int(cleaned)
        for s in slides:
            if int(s.get("slide", -1)) == num:
                return _verified_slide_path(slides_dir, str(s["file"]))
        raise ValueError(f"Slide number {num} out of range (1..{len(slides)})")

    for s in slides:
        if str(s.get("source") or "") == cleaned:
            return _verified_slide_path(slides_dir, str(s["file"]))

    sample = ", ".join(str(s.get("source")) for s in slides[:8])
    raise ValueError(
        f"Slide reference '{ref}' not found in presentation manifest (examples: {sample})"
    )


def _verified_slide_path(slides_dir: Path, filename: str) -> Path:
    p = (slides_dir / filename).resolve()
    if not is_within_roots(p, [slides_dir]):
        raise ValueError(f"Slide path escapes slides directory: {filename}")
    if not p.is_file():
        raise FileNotFoundError(f"Slide PNG not found: {p}")
    return p


def load_slidecast_manifest(
    repo_root: Path,
    presentation_name: str,
) -> tuple[Path, dict[str, Any]] | None:
    """Load and validate a presentation's silent slidecast.json v1 bundle."""
    bundle_dir = (repo_root / "output" / "slidecasts" / presentation_name).resolve()
    if not is_within_roots(bundle_dir, [repo_root]):
        raise ValueError(f"Presentation slidecast path escapes repo root: {presentation_name}")
    manifest_file = bundle_dir / "slidecast.json"
    if not manifest_file.is_file():
        return None
    data = json.loads(manifest_file.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != SLIDECAST_SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported or invalid slidecast.json schema in {manifest_file} "
            f"(expected schema_version={SLIDECAST_SCHEMA_VERSION})"
        )
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ValueError(f"slidecast.json contains no slides: {manifest_file}")
    for slide in slides:
        files_map = slide.get("files") if isinstance(slide, dict) else None
        if not isinstance(files_map, dict) or not files_map:
            raise ValueError(f"Slide entry missing files map in {manifest_file}")
        for theme_slot, rel_file in files_map.items():
            resolved = (bundle_dir / str(rel_file)).resolve()
            if not is_within_roots(resolved, [bundle_dir]):
                raise ValueError(
                    f"Slide file path escapes bundle directory ({theme_slot}): '{rel_file}'"
                )
            if not resolved.is_file():
                raise FileNotFoundError(f"Slide file missing in bundle ({theme_slot}): {resolved}")
    return bundle_dir, data


def resolve_slidecast_ref(ref: str, slides: list[dict[str, Any]]) -> str:
    """Resolve a <!-- slide: ... --> cue against slidecast.json slides into a canonical slide ID."""
    cleaned = ref.strip()
    low = cleaned.lower()

    if low in ("title", "cover"):
        for s in slides:
            if str(s.get("id") or "") == "title":
                return "title"
        return str(slides[0]["id"])

    if cleaned.isdigit():
        num = int(cleaned)
        for s in slides:
            if int(s.get("index", -1)) == num:
                return str(s["id"])
        raise ValueError(f"Slide number {num} out of range (1..{len(slides)})")

    for s in slides:
        if str(s.get("id") or "") == cleaned:
            return cleaned

    sample = ", ".join(str(s.get("id")) for s in slides[:8])
    raise ValueError(
        f"Slide reference '{ref}' not found in slidecast manifest (examples: {sample})"
    )


def count_words(text: str) -> int:
    return len(re.findall(r"[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9'_-]*", text))


def lint_script(
    cfg: DeepDiveConfig,
    items: list[ScriptItem],
    parse_errors: list[str],
    *,
    repo_root: Path | None = None,
    only_segment: str | None = None,
) -> tuple[list[str], list[str], dict[str, Any]]:
    """Return (errors, warnings, stats)."""
    errors = list(parse_errors)
    warnings: list[str] = []
    turns = [it for it in items if it.kind == "turn"]
    slide_items = [it for it in items if it.kind == "slide"]

    if not turns:
        errors.append("no dialogue turns found")

    if "mp4" in cfg.formats and not cfg.presentation:
        errors.append("format 'mp4' requires deepdive.presentation to be set in DeepDive.toml")
    if "slidecast" in cfg.formats and not cfg.presentation:
        errors.append("format 'slidecast' requires deepdive.presentation to be set in DeepDive.toml")

    slides_loaded: tuple[Path, list[dict[str, Any]]] | None = None
    slidecast_loaded: tuple[Path, dict[str, Any]] | None = None
    if cfg.presentation and repo_root is not None:
        pres_manifest = (
            repo_root / "docs" / "presentations" / "src" / cfg.presentation / "Presentation.toml"
        )
        if not pres_manifest.is_file():
            errors.append(
                f"linked presentation '{cfg.presentation}' not found (expected {pres_manifest})"
            )
        try:
            slidecast_loaded = load_slidecast_manifest(repo_root, cfg.presentation)
        except (ValueError, FileNotFoundError, json.JSONDecodeError) as exc:
            errors.append(f"invalid presentation slidecast '{cfg.presentation}': {exc}")
        if slidecast_loaded is None:
            slides_loaded = load_slides_manifest(repo_root, cfg.presentation)
        if slide_items:
            if slidecast_loaded is not None:
                sc_slides = slidecast_loaded[1]["slides"]
                for si in slide_items:
                    try:
                        resolve_slidecast_ref(si.slide_ref, sc_slides)
                    except ValueError as exc:
                        errors.append(f"{si.segment_file}:{si.line_no}: {exc}")
            elif slides_loaded is not None:
                s_dir, s_list = slides_loaded
                for si in slide_items:
                    try:
                        resolve_slide_ref(si.slide_ref, s_dir, s_list)
                    except (ValueError, FileNotFoundError) as exc:
                        errors.append(f"{si.segment_file}:{si.line_no}: {exc}")

    words_by_speaker: dict[str, int] = {}
    total_words = 0
    seen_slide_marker = False
    cur_slide_label = "slide 1 (implicit)"
    cur_slide_words = 0
    expects_slides = bool(cfg.presentation) or ("mp4" in cfg.formats) or ("slidecast" in cfg.formats)

    def check_slide_pacing(label: str, words_on_slide: int) -> None:
        if not expects_slides:
            return
        est_secs = words_on_slide / 2.5  # ~150 wpm = 2.5 words/sec
        if est_secs > cfg.lint.max_slide_secs:
            warnings.append(
                f"slide '{label}' stays on screen ~{est_secs:.0f}s "
                f"(budget <= {cfg.lint.max_slide_secs}s; consider switching slides sooner)"
            )

    for it in items:
        if it.kind == "slide":
            if cur_slide_words > 0:
                check_slide_pacing(cur_slide_label, cur_slide_words)
            seen_slide_marker = True
            cur_slide_label = it.slide_ref
            cur_slide_words = 0
            continue

        if it.kind != "turn":
            continue

        loc = f"{it.segment_file}:{it.line_no}"
        if expects_slides and not seen_slide_marker and total_words == 0:
            warnings.append(
                f"{loc}: no initial '<!-- slide: ... -->' before first turn (will default to slide 1)"
            )

        if it.speaker not in cfg.voices:
            errors.append(
                f"{loc}: unknown speaker '{it.speaker}' "
                f"(declared voices: {', '.join(sorted(cfg.voices))})"
            )
        if not it.speech_text:
            warnings.append(f"{loc}: empty spoken text after cleanup")
            continue

        wc = count_words(it.speech_text)
        total_words += wc
        cur_slide_words += wc
        words_by_speaker[it.speaker] = words_by_speaker.get(it.speaker, 0) + wc

        if wc > cfg.lint.max_turn_words:
            warnings.append(
                f"{loc} ({it.speaker}): long monologue turn ({wc} words; target <= {cfg.lint.max_turn_words})"
            )
        if URL_RE.search(it.speech_text):
            warnings.append(f"{loc} ({it.speaker}): raw URL in spoken text (rephrase for audio)")
        if UNIX_PATH_RE.search(it.speech_text):
            warnings.append(
                f"{loc} ({it.speaker}): raw filesystem path in spoken text "
                "(rephrase or add [pronunciation] entry)"
            )
        if LONG_HEX_RE.search(it.speech_text):
            warnings.append(f"{loc} ({it.speaker}): long hex string in spoken text")

    if cur_slide_words > 0:
        check_slide_pacing(cur_slide_label, cur_slide_words)

    if not only_segment and turns:
        if total_words < cfg.lint.min_words:
            warnings.append(
                f"script is short: {total_words} words (target >= {cfg.lint.min_words})"
            )
        if total_words > cfg.lint.max_words:
            warnings.append(
                f"script is long: {total_words} words (target <= {cfg.lint.max_words})"
            )
        if len(cfg.voices) >= 2 and total_words > 0:
            for spk in cfg.voices:
                wc = words_by_speaker.get(spk, 0)
                if wc == 0:
                    warnings.append(
                        f"speaker balance: declared speaker '{spk}' has 0 spoken turns"
                    )
                    continue
                share = wc / total_words
                if share > 0.78:
                    warnings.append(
                        f"speaker balance: '{spk}' speaks {share * 100:.0f}% of the episode"
                    )

    est_minutes = round(total_words / 155.0, 1)
    stats = {
        "turns": len(turns),
        "slides": len(slide_items),
        "words": total_words,
        "estimated_minutes": est_minutes,
        "words_by_speaker": words_by_speaker,
    }
    return errors, warnings, stats


def turn_cache_key(
    engine_name: str,
    engine_version: str,
    voice: VoiceSpec,
    speech_text: str,
) -> str:
    payload = json.dumps(
        {
            "common": TTS_CACHE_VERSION,
            "engine": engine_name,
            "engine_version": engine_version,
            "voice": voice.voice,
            "speed": voice.speed,
            "lang": voice.lang,
            "text": speech_text,
        },
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:24]


def write_silence_wav(path: Path, duration_ms: int, sample_rate: int = TARGET_SAMPLE_RATE) -> None:
    if path.is_file() and path.stat().st_size > 44:
        return
    num_frames = max(1, int(sample_rate * duration_ms / 1000.0))
    tmp = path.with_suffix(".wav.tmp")
    with wave.open(str(tmp), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * num_frames)
    os.replace(tmp, path)


def normalize_clip_wav(raw_wav: Path, dst_wav: Path, sample_rate: int = TARGET_SAMPLE_RATE) -> None:
    """Convert any engine WAV to canonical mono 16-bit PCM WAV at TARGET_SAMPLE_RATE."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("'ffmpeg' not found in PATH")
    tmp = dst_wav.with_suffix(".norm.wav")
    cmd = [
        ffmpeg,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(raw_wav),
        "-ac",
        "1",
        "-ar",
        str(sample_rate),
        "-c:a",
        "pcm_s16le",
        str(tmp),
    ]
    res = subprocess.run(cmd, text=True, capture_output=True)
    if res.returncode != 0 or not tmp.is_file():
        if tmp.exists():
            tmp.unlink()
        raise RuntimeError(f"ffmpeg clip normalization failed:\n{res.stderr}")
    os.replace(tmp, dst_wav)


def wav_duration_secs(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate) if rate > 0 else 0.0


def format_srt_timestamp(secs: float) -> str:
    ms_total = max(0, int(round(secs * 1000)))
    hours, rem = divmod(ms_total, 3600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d},{ms:03d}"


def format_vtt_timestamp(secs: float) -> str:
    ms_total = max(0, int(round(secs * 1000)))
    hours, rem = divmod(ms_total, 3600_000)
    minutes, rem = divmod(rem, 60_000)
    seconds, ms = divmod(rem, 1000)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{ms:03d}"


def _escape_vtt(val: str) -> str:
    return val.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _iter_subtitle_cues(
    subtitles: list[tuple[float, float, str, str]],
    *,
    include_speaker_prefix: bool,
) -> list[tuple[float, float, str, str]]:
    """Split turns into proportional 2-line caption cues."""
    cues: list[tuple[float, float, str, str]] = []
    for start, end, speaker, raw_text in subtitles:
        clean = strip_markdown_syntax(raw_text)
        if not clean or end <= start:
            continue
        source_text = f"{speaker}: {clean}" if include_speaker_prefix else clean
        wrapped_lines = textwrap.wrap(source_text, width=78)
        pairs = [wrapped_lines[i : i + 2] for i in range(0, len(wrapped_lines), 2)]
        total_chars = max(1, sum(len(" ".join(p)) for p in pairs))
        cur_t = start
        dur = end - start
        for p_idx, pair in enumerate(pairs):
            chunk_text = "\n".join(pair)
            if p_idx == len(pairs) - 1:
                next_t = end
            else:
                frac = len(" ".join(pair)) / total_chars
                next_t = min(end, cur_t + dur * frac)
            cues.append((cur_t, next_t, speaker, chunk_text))
            cur_t = next_t
    return cues


def build_srt_content(subtitles: list[tuple[float, float, str, str]]) -> str:
    """Generate clean 2-line-wrapped SRT subtitles from (start, end, speaker, raw_text)."""
    blocks: list[str] = []
    for idx, (cur_t, next_t, _speaker, chunk_text) in enumerate(
        _iter_subtitle_cues(subtitles, include_speaker_prefix=True),
        start=1,
    ):
        blocks.append(
            f"{idx}\n"
            f"{format_srt_timestamp(cur_t)} --> {format_srt_timestamp(next_t)}\n"
            f"{chunk_text}\n"
        )
    return "\n".join(blocks)


def build_vtt_content(subtitles: list[tuple[float, float, str, str]]) -> str:
    """Generate UTF-8 WebVTT subtitles with <v Speaker> voice tags."""
    blocks = ["WEBVTT\n"]
    for cur_t, next_t, speaker, chunk_text in _iter_subtitle_cues(
        subtitles, include_speaker_prefix=False
    ):
        esc_speaker = _escape_vtt(speaker)
        esc_text = _escape_vtt(chunk_text)
        blocks.append(
            f"{format_vtt_timestamp(cur_t)} --> {format_vtt_timestamp(next_t)}\n"
            f"<v {esc_speaker}>{esc_text}\n"
        )
    return "\n".join(blocks)


def _escape_ffmeta(val: str) -> str:
    return (
        val.replace("\\", "\\\\")
        .replace("=", "\\=")
        .replace(";", "\\;")
        .replace("#", "\\#")
        .replace("\n", " ")
    )


def build_ffmetadata(
    metadata: dict[str, str],
    chapters: list[tuple[str, int, int]],
) -> str:
    lines = [";FFMETADATA1"]
    for key, val in metadata.items():
        if val:
            lines.append(f"{key}={_escape_ffmeta(val)}")
    for title, start_ms, end_ms in chapters:
        if end_ms <= start_ms:
            continue
        lines.extend(
            [
                "",
                "[CHAPTER]",
                "TIMEBASE=1/1000",
                f"START={start_ms}",
                f"END={end_ms}",
                f"title={_escape_ffmeta(title)}",
            ]
        )
    return "\n".join(lines) + "\n"


def assemble_audio(
    clip_paths: list[Path],
    output_path: Path,
    fmt: str,
    *,
    normalize_loudness: bool,
    metadata: dict[str, str],
) -> None:
    """Concatenate canonical WAV clips into an audio file atomically."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("'ffmpeg' not found in PATH")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = output_path.with_name(f".{output_path.name}.tmp")

    with tempfile.TemporaryDirectory(prefix="dd-concat-") as tmp_dir:
        concat_list = Path(tmp_dir) / "files.txt"
        lines = [f"file '{p.resolve().as_posix()}'" for p in clip_paths]
        concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

        cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
        ]

        if normalize_loudness:
            cmd.extend(["-af", "loudnorm=I=-16:TP=-1.5:LRA=11"])

        for key, val in metadata.items():
            if val:
                cmd.extend(["-metadata", f"{key}={val}"])

        if fmt == "mp3":
            cmd.extend(["-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", str(tmp_out)])
        elif fmt == "opus":
            cmd.extend(["-c:a", "libopus", "-b:a", "64k", "-f", "ogg", str(tmp_out)])
        elif fmt == "m4a":
            cmd.extend(
                [
                    "-c:a",
                    "aac",
                    "-ar",
                    "48000",
                    "-ac",
                    "1",
                    "-b:a",
                    "96k",
                    "-movflags",
                    "+faststart",
                    "-f",
                    "mp4",
                    str(tmp_out),
                ]
            )
        elif fmt == "wav":
            cmd.extend(["-c:a", "pcm_s16le", "-f", "wav", str(tmp_out)])
        else:
            raise ValueError(f"Unsupported audio format: {fmt}")

        try:
            res = subprocess.run(cmd, text=True, capture_output=True)
            if res.returncode != 0 or not tmp_out.is_file():
                raise RuntimeError(f"ffmpeg assembly failed ({fmt}):\n{res.stderr}")
            os.replace(tmp_out, output_path)
        finally:
            if tmp_out.exists():
                tmp_out.unlink()


def merge_consecutive_slide_cues(cues: list[tuple[Path, float]]) -> list[tuple[Path, float]]:
    merged: list[tuple[Path, float]] = []
    for png, dur in cues:
        if dur <= 0:
            continue
        if merged and merged[-1][0] == png:
            merged[-1] = (png, merged[-1][1] + dur)
        else:
            merged.append((png, dur))
    return merged


def merge_consecutive_slide_id_cues(
    cues: list[tuple[str, int, float]],
) -> list[tuple[str, int, float]]:
    """Merge consecutive (slide_id, chapter_index, duration_secs) cues with identical slide+chapter."""
    merged: list[tuple[str, int, float]] = []
    for slide_id, chapter_idx, dur in cues:
        if dur <= 0:
            continue
        if merged and merged[-1][0] == slide_id and merged[-1][1] == chapter_idx:
            merged[-1] = (slide_id, chapter_idx, merged[-1][2] + dur)
        else:
            merged.append((slide_id, chapter_idx, dur))
    return merged


def atomic_replace_dir(staged_dir: Path, target_dir: Path) -> None:
    """Atomically swap a staged directory into target_dir with backup rollback on failure."""
    target_dir.parent.mkdir(parents=True, exist_ok=True)
    backup_dir: Path | None = None
    if target_dir.exists():
        backup_dir = target_dir.with_name(f".{target_dir.name}.{os.getpid()}.bak")
        if backup_dir.exists():
            shutil.rmtree(backup_dir)
        os.rename(target_dir, backup_dir)
    try:
        os.rename(staged_dir, target_dir)
    except Exception:
        if backup_dir is not None and backup_dir.exists() and not target_dir.exists():
            os.rename(backup_dir, target_dir)
        raise
    else:
        if backup_dir is not None and backup_dir.exists():
            shutil.rmtree(backup_dir)


def assemble_slidecast(
    *,
    cfg: DeepDiveConfig,
    engine_name: str,
    source_bundle_dir: Path,
    source_manifest: dict[str, Any],
    clip_paths: list[Path],
    slide_id_cues: list[tuple[str, int, float]],
    chapters: list[tuple[str, str, int, int]],
    subtitles: list[tuple[float, float, str, str]],
    total_duration_secs: float,
    output_dir: Path,
    normalize_loudness: bool,
    metadata: dict[str, str],
) -> tuple[int, int]:
    """Assemble a narrated Slidecast bundle directory atomically; return (timeline_count, chapter_count)."""
    merged = merge_consecutive_slide_id_cues(slide_id_cues)
    if not merged:
        raise RuntimeError("No slide cues available for slidecast assembly")

    total_duration_ms = max(len(merged), int(round(total_duration_secs * 1000)))

    # Build monotonic integer-ms timeline whose final end_ms matches total_duration_ms
    timeline: list[dict[str, Any]] = []
    cum_secs = 0.0
    prev_end_ms = 0
    for idx, (slide_id, chapter_idx, dur) in enumerate(merged):
        cum_secs += dur
        remaining_after = len(merged) - 1 - idx
        if remaining_after == 0:
            end_ms = max(prev_end_ms + 1, total_duration_ms)
        else:
            max_allowed = total_duration_ms - remaining_after
            end_ms = max(prev_end_ms + 1, min(max_allowed, int(round(cum_secs * 1000))))
        timeline.append(
            {
                "start_ms": prev_end_ms,
                "end_ms": end_ms,
                "slide_id": slide_id,
                "chapter_index": chapter_idx,
            }
        )
        prev_end_ms = end_ms
    total_duration_ms = timeline[-1]["end_ms"]

    # Map each chapter index to its first active slide_id
    first_slide_by_chapter: dict[int, str] = {}
    for entry in timeline:
        ch_i = int(entry["chapter_index"])
        if ch_i not in first_slide_by_chapter:
            first_slide_by_chapter[ch_i] = str(entry["slide_id"])

    chapter_entries: list[dict[str, Any]] = []
    for idx, (seg_file, ch_title, start_ms, end_ms) in enumerate(chapters, start=1):
        if end_ms <= start_ms:
            continue
        chapter_entries.append(
            {
                "index": idx,
                "id": seg_file,
                "title": ch_title,
                "slide_id": first_slide_by_chapter.get(idx, str(timeline[0]["slide_id"])),
                "start_ms": start_ms,
                "end_ms": min(end_ms, total_duration_ms),
            }
        )

    output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = output_dir.with_name(f".{output_dir.name}.{os.getpid()}.tmp")
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    try:
        # 1. Copy dual-theme slide assets from source presentation bundle
        for slide in source_manifest["slides"]:
            for rel_file in slide["files"].values():
                src_file = (source_bundle_dir / str(rel_file)).resolve()
                dst_file = (staging_dir / str(rel_file)).resolve()
                if not is_within_roots(src_file, [source_bundle_dir]):
                    raise ValueError(f"Source slide path escapes bundle: {rel_file}")
                if not is_within_roots(dst_file, [staging_dir]):
                    raise ValueError(f"Target slide path escapes staging bundle: {rel_file}")
                dst_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src_file, dst_file)

        # 2. Encode mono AAC audio track
        assemble_audio(
            clip_paths,
            staging_dir / "audio.m4a",
            "m4a",
            normalize_loudness=normalize_loudness,
            metadata=metadata,
        )

        # 3. Write WebVTT subtitles
        (staging_dir / "subtitles.vtt").write_text(
            build_vtt_content(subtitles),
            encoding="utf-8",
        )

        speakers_payload = [
            {"name": spk, "role": spec.role}
            for spk, spec in cfg.voices.items()
        ]
        # 4. Write narrated slidecast.json v1
        narrated_manifest: dict[str, Any] = {
            "schema_version": SLIDECAST_SCHEMA_VERSION,
            "id": cfg.slug,
            "lang": cfg.lang,
            "mode": "deepdive",
            "engine": engine_name,
            "presentation": cfg.presentation,
            "slide_format": source_manifest.get("slide_format", "webp"),
            "aspect_ratio": source_manifest.get("aspect_ratio", "16:9"),
            "width": source_manifest.get("width", 0),
            "height": source_manifest.get("height", 0),
            "themes": list(source_manifest.get("themes") or ["light", "dark"]),
            "title": cfg.title,
            "subtitle": cfg.subtitle,
            "author": cfg.author,
            "date": cfg.date,
            "speakers": speakers_payload,
            "audio": {
                "file": "audio.m4a",
                "codec": "aac",
                "sample_rate": 48000,
                "channels": 1,
                "duration_ms": total_duration_ms,
            },
            "subtitles": {
                "file": "subtitles.vtt",
                "format": "webvtt",
                "lang": cfg.lang,
            },
            "slides": source_manifest["slides"],
            "chapters": chapter_entries,
            "timeline": timeline,
        }
        if source_manifest.get("master"):
            narrated_manifest["master"] = source_manifest["master"]

        (staging_dir / "slidecast.json").write_text(
            json.dumps(narrated_manifest, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        atomic_replace_dir(staging_dir, output_dir)
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)

    return len(timeline), len(chapter_entries)


def _run_ffmpeg(cmd: list[str], label: str) -> None:
    res = subprocess.run(cmd, text=True, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg {label} failed:\n{res.stderr}")


def assemble_video(
    *,
    clip_paths: list[Path],
    slide_cues: list[tuple[Path, float]],
    chapters: list[tuple[str, int, int]],
    subtitles: list[tuple[float, float, str, str]],
    output_path: Path,
    lang: str,
    transition_ms: int,
    embed_subtitles: bool,
    normalize_loudness: bool,
    metadata: dict[str, str],
) -> None:
    """Build synchronized H.264 MP4 video with slides, transitions, chapters, and soft subtitles."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("'ffmpeg' not found in PATH")

    merged_cues = merge_consecutive_slide_cues(slide_cues)
    if not merged_cues:
        raise RuntimeError("No slide cues available for MP4 assembly")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = output_path.with_name(f".{output_path.name}.tmp")

    with tempfile.TemporaryDirectory(prefix="dd-video-") as tmp_str:
        tmp = Path(tmp_str)

        # 1. Normalized full audio track
        audio_wav = tmp / "audio.wav"
        assemble_audio(
            clip_paths,
            audio_wav,
            "wav",
            normalize_loudness=normalize_loudness,
            metadata={},
        )

        # 2. Build video track (O(1) memory per slide/transition segment, then stream-copy concat)
        video_only = tmp / "video.mp4"
        scale_vf = "scale=1600:900:force_original_aspect_ratio=decrease,pad=1600:900:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
        common_v_enc = [
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-tune",
            "stillimage",
            "-crf",
            "20",
            "-pix_fmt",
            "yuv420p",
            "-r",
            str(VIDEO_FPS),
            "-g",
            str(VIDEO_FPS * 10),
            "-bf",
            "0",
            "-video_track_timescale",
            str(VIDEO_TIMESCALE),
        ]

        t_req = transition_ms / 1000.0
        if t_req > 0.0 and len(merged_cues) > 1:
            # Compute transition durations clamped safely to <= 25% of adjacent cues
            trans_durs: list[float] = []
            for idx in range(len(merged_cues) - 1):
                d_cur = merged_cues[idx][1]
                d_nxt = merged_cues[idx + 1][1]
                t_eff = min(t_req, d_cur * 0.25, d_nxt * 0.25)
                # Snap to whole video frames so PTS stays frame-exact
                frames = max(0, int(round(t_eff * VIDEO_FPS)))
                trans_durs.append(frames / float(VIDEO_FPS))

            seg_files: list[Path] = []
            for idx, (png, dur) in enumerate(merged_cues):
                lead_trim = (trans_durs[idx - 1] / 2.0) if idx > 0 else 0.0
                tail_trim = (trans_durs[idx] / 2.0) if idx < len(merged_cues) - 1 else 0.0
                body_dur = max(1.0 / VIDEO_FPS, dur - lead_trim - tail_trim)

                body_mp4 = tmp / f"seg-{idx:03d}-body.mp4"
                _run_ffmpeg(
                    [
                        ffmpeg,
                        "-y",
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-loop",
                        "1",
                        "-framerate",
                        str(VIDEO_FPS),
                        "-t",
                        f"{body_dur:.6f}",
                        "-i",
                        str(png),
                        "-vf",
                        scale_vf,
                        *common_v_enc,
                        "-an",
                        str(body_mp4),
                    ],
                    f"slide {idx + 1} body",
                )
                seg_files.append(body_mp4)

                if idx < len(merged_cues) - 1 and trans_durs[idx] > 0:
                    t_dur = trans_durs[idx]
                    next_png = merged_cues[idx + 1][0]
                    xfade_mp4 = tmp / f"seg-{idx:03d}-xfade.mp4"
                    # Two short 1-transition-length clips crossfading over the entire t_dur
                    clip_len = t_dur + (1.0 / VIDEO_FPS)
                    fc = (
                        f"[0:v]{scale_vf}[v0];"
                        f"[1:v]{scale_vf}[v1];"
                        f"[v0][v1]xfade=transition=fade:duration={t_dur:.6f}:offset=0,trim=duration={t_dur:.6f}[out]"
                    )
                    _run_ffmpeg(
                        [
                            ffmpeg,
                            "-y",
                            "-hide_banner",
                            "-loglevel",
                            "error",
                            "-loop",
                            "1",
                            "-framerate",
                            str(VIDEO_FPS),
                            "-t",
                            f"{clip_len:.6f}",
                            "-i",
                            str(png),
                            "-loop",
                            "1",
                            "-framerate",
                            str(VIDEO_FPS),
                            "-t",
                            f"{clip_len:.6f}",
                            "-i",
                            str(next_png),
                            "-filter_complex",
                            fc,
                            "-map",
                            "[out]",
                            *common_v_enc,
                            "-an",
                            str(xfade_mp4),
                        ],
                        f"slide {idx + 1}->{idx + 2} transition",
                    )
                    seg_files.append(xfade_mp4)

            v_list = tmp / "video_segs.txt"
            v_list.write_text(
                "\n".join(f"file '{p.as_posix()}'" for p in seg_files) + "\n",
                encoding="utf-8",
            )
            _run_ffmpeg(
                [
                    ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(v_list),
                    "-c",
                    "copy",
                    str(video_only),
                ],
                "video concat",
            )
        else:
            # Hard cuts: direct ffmpeg concat demuxer
            img_list = tmp / "slides.txt"
            lines: list[str] = []
            for png, dur in merged_cues:
                lines.append(f"file '{png.resolve().as_posix()}'")
                lines.append(f"duration {dur:.6f}")
            # ffmpeg concat demuxer requires repeating the final file entry
            lines.append(f"file '{merged_cues[-1][0].resolve().as_posix()}'")
            img_list.write_text("\n".join(lines) + "\n", encoding="utf-8")
            _run_ffmpeg(
                [
                    ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-f",
                    "concat",
                    "-safe",
                    "0",
                    "-i",
                    str(img_list),
                    "-vf",
                    scale_vf,
                    *common_v_enc,
                    "-an",
                    str(video_only),
                ],
                "still slides video",
            )

        # 3. Mux video + audio + chapters + optional soft subtitles
        meta_file = tmp / "ffmetadata.txt"
        meta_file.write_text(build_ffmetadata(metadata, chapters), encoding="utf-8")

        mux_cmd = [
            ffmpeg,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(video_only),
            "-i",
            str(audio_wav),
            "-i",
            str(meta_file),
        ]

        srt_file = tmp / "subtitles.srt"
        has_subs = False
        if embed_subtitles and subtitles:
            srt_text = build_srt_content(subtitles)
            if srt_text.strip():
                srt_file.write_text(srt_text, encoding="utf-8")
                mux_cmd.extend(["-i", str(srt_file)])
                has_subs = True

        mux_cmd.extend(["-map_metadata", "2", "-map_chapters", "2", "-map", "0:v:0", "-map", "1:a:0"])
        if has_subs:
            mux_cmd.extend(["-map", "3:s:0"])

        mux_cmd.extend(["-c:v", "copy", "-c:a", "aac", "-ar", "48000", "-b:a", "128k"])
        if has_subs:
            iso3 = ISO3_LANG.get(lang.lower(), "eng")
            mux_cmd.extend(
                [
                    "-c:s",
                    "mov_text",
                    f"-metadata:s:s:0",
                    f"language={iso3}",
                ]
            )
        mux_cmd.extend(["-shortest", "-movflags", "+faststart", "-f", "mp4", str(tmp_out)])

        try:
            _run_ffmpeg(mux_cmd, "final mp4 mux")
            os.replace(tmp_out, output_path)
        finally:
            if tmp_out.exists():
                tmp_out.unlink()


def compute_inputs_hash(
    cfg: DeepDiveConfig,
    engine_name: str,
    engine_version: str,
    items: list[ScriptItem],
    slide_paths: list[Path] | None = None,
) -> str:
    h = hashlib.sha256()
    h.update(f"common={COMMON_VERSION}\nengine={engine_name}\nver={engine_version}\n".encode())
    h.update(cfg.manifest_path.read_bytes())
    h.update(b"\n")
    for it in items:
        h.update(
            f"{it.kind}|{it.speaker}|{it.pause_ms}|{it.slide_ref}|{it.speech_text}\n".encode("utf-8")
        )
    if slide_paths:
        for sp in sorted(set(slide_paths)):
            if sp.is_file():
                h.update(f"SLIDE:{sp.parent.name}/{sp.name}\n".encode("utf-8"))
                h.update(sp.read_bytes())
                h.update(b"\n")
    return h.hexdigest()


def run_engine_pipeline(
    *,
    engine_name: str,
    engine_version: str,
    synthesize_fn: Callable[[str, VoiceSpec, Path], None],
    manifest_path: Path,
    repo_root: Path,
    cache_dir: Path,
    output_dir: Path,
    action: str,
    only_segment: str | None = None,
    formats_override: list[str] | None = None,
    force: bool = False,
    strict: bool = False,
) -> int:
    cfg = parse_manifest(manifest_path, repo_root=repo_root)
    items, parse_errors = load_script(cfg, only_segment=only_segment)
    errors, warnings, stats = lint_script(
        cfg,
        items,
        parse_errors,
        repo_root=repo_root,
        only_segment=only_segment,
    )

    if action == "check":
        slides_info = f", {stats['slides']} slide cue(s)" if stats["slides"] else ""
        print(
            f"[check] {cfg.slug}: {stats['turns']} turn(s){slides_info}, {stats['words']} word(s) "
            f"(~{stats['estimated_minutes']} min), "
            f"{len(errors)} error(s), {len(warnings)} warning(s)"
        )
        if stats["words_by_speaker"]:
            parts = [f"{k}={v}" for k, v in sorted(stats["words_by_speaker"].items())]
            print(f"  [info] words by speaker: {', '.join(parts)}")
        for w in warnings:
            print(f"  [warn] {w}")
        for e in errors:
            print(f"  [error] {e}")
        return 1 if (errors or (strict and warnings)) else 0

    if errors:
        for e in errors:
            print(f"[error] {e}", file=sys.stderr)
        return 1

    formats = [f.lower() for f in formats_override] if formats_override else list(cfg.formats)
    if action == "preview" and not formats_override:
        formats = ["mp3"]
    for fmt in formats:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format: {fmt}")

    needs_video = "mp4" in formats
    needs_slidecast = "slidecast" in formats
    slides_dir: Path | None = None
    slides_list: list[dict[str, Any]] = []
    if needs_video:
        if not cfg.presentation:
            raise ValueError("Format 'mp4' requires deepdive.presentation in DeepDive.toml")
        loaded_slides = load_slides_manifest(repo_root, cfg.presentation)
        if not loaded_slides:
            raise FileNotFoundError(
                f"Slide preview manifest not found for presentation '{cfg.presentation}'. "
                f"Run: python3 agentic/tools/presentation/presentation.py preview {cfg.presentation}"
            )
        slides_dir, slides_list = loaded_slides

    source_bundle_dir: Path | None = None
    source_sc_manifest: dict[str, Any] | None = None
    if needs_slidecast:
        if not cfg.presentation:
            raise ValueError("Format 'slidecast' requires deepdive.presentation in DeepDive.toml")
        loaded_sc = load_slidecast_manifest(repo_root, cfg.presentation)
        if not loaded_sc:
            raise FileNotFoundError(
                f"Slidecast bundle not found for presentation '{cfg.presentation}'. "
                f"Run: python3 agentic/tools/presentation/presentation.py build {cfg.presentation} --formats slidecast"
            )
        source_bundle_dir, source_sc_manifest = loaded_sc

    # Pre-resolve all slide references before spending time on TTS
    resolved_slide_refs: dict[tuple[str, int], Path] = {}
    default_slide_path: Path | None = None
    if needs_video and slides_dir is not None:
        default_slide_path = resolve_slide_ref("1", slides_dir, slides_list)
        for it in items:
            if it.kind == "slide":
                resolved_slide_refs[(it.segment_file, it.line_no)] = resolve_slide_ref(
                    it.slide_ref, slides_dir, slides_list
                )

    resolved_slidecast_refs: dict[tuple[str, int], str] = {}
    default_slide_id: str | None = None
    if needs_slidecast and source_sc_manifest is not None:
        sc_slides = source_sc_manifest["slides"]
        default_slide_id = resolve_slidecast_ref("1", sc_slides)
        for it in items:
            if it.kind == "slide":
                resolved_slidecast_refs[(it.segment_file, it.line_no)] = resolve_slidecast_ref(
                    it.slide_ref, sc_slides
                )

    doc_cache = cache_dir / cfg.slug
    tts_cache = cache_dir / "tts" / engine_name
    sil_cache = cache_dir / "silence"
    doc_cache.mkdir(parents=True, exist_ok=True)
    tts_cache.mkdir(parents=True, exist_ok=True)
    sil_cache.mkdir(parents=True, exist_ok=True)

    used_slide_paths = list(resolved_slide_refs.values())
    if default_slide_path:
        used_slide_paths.append(default_slide_path)

    slidecast_input_paths: list[Path] = []
    if needs_slidecast and source_bundle_dir is not None and source_sc_manifest is not None:
        slidecast_input_paths.append(source_bundle_dir / "slidecast.json")
        for slide in source_sc_manifest["slides"]:
            for rel_file in slide["files"].values():
                slidecast_input_paths.append((source_bundle_dir / str(rel_file)).resolve())

    audio_hash = compute_inputs_hash(cfg, engine_name, engine_version, items)
    video_hash = compute_inputs_hash(
        cfg, engine_name, engine_version, items, slide_paths=used_slide_paths
    )
    slidecast_hash = compute_inputs_hash(
        cfg, engine_name, engine_version, items, slide_paths=slidecast_input_paths
    )

    if action == "preview":
        suffix = f"-{Path(only_segment).stem}" if only_segment else ""
        expected_outputs = {
            fmt: (doc_cache / f"preview{suffix}.slidecast" if fmt == "slidecast" else doc_cache / f"preview{suffix}.{fmt}")
            for fmt in formats
        }
        state_file: Path | None = None
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
        expected_outputs = {
            fmt: (output_dir / f"{cfg.slug}.slidecast" if fmt == "slidecast" else output_dir / f"{cfg.slug}.{fmt}")
            for fmt in formats
        }
        state_file = doc_cache / "build-state.json"

    state_data: dict[str, Any] = {"engine": engine_name, "version": engine_version, "formats": {}}
    if state_file and state_file.is_file():
        try:
            loaded = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("formats"), dict):
                state_data = loaded
        except (OSError, json.JSONDecodeError):
            pass

    formats_state: dict[str, Any] = state_data.setdefault("formats", {})
    to_build: dict[str, Path] = {}
    up_to_date: list[str] = []
    for fmt, out_path in expected_outputs.items():
        if fmt == "mp4":
            target_hash = video_hash
        elif fmt == "slidecast":
            target_hash = slidecast_hash
        else:
            target_hash = audio_hash
        prev_entry = formats_state.get(fmt) or {}
        exists = (out_path / "slidecast.json").is_file() if fmt == "slidecast" else out_path.is_file()
        if state_file and not force and prev_entry.get("inputs_hash") == target_hash and exists:
            try:
                up_to_date.append(str(out_path.relative_to(repo_root)))
            except ValueError:
                up_to_date.append(str(out_path))
        else:
            to_build[fmt] = out_path

    if not to_build:
        print(f"[up-to-date] {cfg.slug}: inputs unchanged ({', '.join(up_to_date)})")
        return 0
    if up_to_date:
        print(f"[up-to-date] {cfg.slug}: skipped unchanged ({', '.join(up_to_date)})")

    # Synthesize (or reuse cached) clips and build exact audio/video/slidecast timeline
    clip_paths: list[Path] = []
    slide_cues: list[tuple[Path, float]] = []
    slide_id_cues: list[tuple[str, int, float]] = []
    subtitles: list[tuple[float, float, str, str]] = []
    chapters: list[tuple[str, int, int]] = []
    chapter_details: list[tuple[str, str, int, int]] = []

    prev_speaker: str | None = None
    synthesized = 0
    cache_hits = 0
    cur_time = 0.0
    cur_slide: Path | None = default_slide_path
    cur_slide_id: str | None = default_slide_id
    cur_chapter_title: str | None = None
    cur_chapter_file: str = ""
    cur_chapter_index = 0
    cur_chapter_start_ms = 0

    def append_clip(path: Path) -> float:
        nonlocal cur_time
        dur = wav_duration_secs(path)
        clip_paths.append(path)
        if needs_video and cur_slide is not None:
            slide_cues.append((cur_slide, dur))
        if needs_slidecast and cur_slide_id is not None:
            slide_id_cues.append((cur_slide_id, max(1, cur_chapter_index), dur))
        cur_time += dur
        return dur

    for it in items:
        if it.kind == "slide":
            if needs_video:
                cur_slide = resolved_slide_refs[(it.segment_file, it.line_no)]
            if needs_slidecast:
                cur_slide_id = resolved_slidecast_refs[(it.segment_file, it.line_no)]
            continue

        if it.kind == "segment_break":
            if it.pause_ms > 0:
                sil = sil_cache / f"sil-{it.pause_ms}ms.wav"
                write_silence_wav(sil, it.pause_ms)
                append_clip(sil)
            if cur_chapter_title is not None:
                end_ms = int(round(cur_time * 1000))
                chapters.append((cur_chapter_title, cur_chapter_start_ms, end_ms))
                chapter_details.append((cur_chapter_file, cur_chapter_title, cur_chapter_start_ms, end_ms))
            cur_chapter_index += 1
            cur_chapter_file = it.segment_file
            cur_chapter_title = it.segment_title
            cur_chapter_start_ms = int(round(cur_time * 1000))
            prev_speaker = None
            continue

        if it.kind == "pause":
            sil = sil_cache / f"sil-{it.pause_ms}ms.wav"
            write_silence_wav(sil, it.pause_ms)
            append_clip(sil)
            continue

        # Turn
        if prev_speaker is not None:
            gap_ms = cfg.same_speaker_pause_ms if it.speaker == prev_speaker else cfg.turn_pause_ms
            if gap_ms > 0:
                sil = sil_cache / f"sil-{gap_ms}ms.wav"
                write_silence_wav(sil, gap_ms)
                append_clip(sil)

        voice_spec = cfg.voices[it.speaker]
        key = turn_cache_key(engine_name, engine_version, voice_spec, it.speech_text)
        wav_path = tts_cache / f"{key}.wav"

        if wav_path.is_file() and wav_path.stat().st_size > 44:
            cache_hits += 1
        else:
            with tempfile.TemporaryDirectory(prefix="dd-tts-") as tmp_dir:
                raw_wav = Path(tmp_dir) / "raw.wav"
                synthesize_fn(it.speech_text, voice_spec, raw_wav)
                if not raw_wav.is_file() or raw_wav.stat().st_size <= 44:
                    raise RuntimeError(
                        f"TTS engine '{engine_name}' produced empty audio for {it.segment_file}:{it.line_no}"
                    )
                normalize_clip_wav(raw_wav, wav_path)
            synthesized += 1

        turn_start = cur_time
        append_clip(wav_path)
        subtitles.append((turn_start, cur_time, it.speaker, it.raw_text))
        prev_speaker = it.speaker

    if cur_chapter_title is not None:
        end_ms = int(round(cur_time * 1000))
        chapters.append((cur_chapter_title, cur_chapter_start_ms, end_ms))
        chapter_details.append((cur_chapter_file, cur_chapter_title, cur_chapter_start_ms, end_ms))

    meta = {
        "title": cfg.title,
        "artist": cfg.author or "Deep Dive",
        "comment": cfg.subtitle,
        "date": cfg.date,
    }

    for fmt, out_path in to_build.items():
        if fmt == "mp4":
            assemble_video(
                clip_paths=clip_paths,
                slide_cues=slide_cues,
                chapters=chapters,
                subtitles=subtitles,
                output_path=out_path,
                lang=cfg.lang,
                transition_ms=cfg.slide_transition_ms,
                embed_subtitles=cfg.subtitles,
                normalize_loudness=cfg.normalize_loudness,
                metadata=meta,
            )
            merged_count = len(merge_consecutive_slide_cues(slide_cues))
            extra = f", {merged_count} slides, {len(chapters)} chapters"
        elif fmt == "slidecast":
            assert source_bundle_dir is not None and source_sc_manifest is not None
            tl_count, ch_count = assemble_slidecast(
                cfg=cfg,
                engine_name=engine_name,
                source_bundle_dir=source_bundle_dir,
                source_manifest=source_sc_manifest,
                clip_paths=clip_paths,
                slide_id_cues=slide_id_cues,
                chapters=chapter_details,
                subtitles=subtitles,
                total_duration_secs=cur_time,
                output_dir=out_path,
                normalize_loudness=cfg.normalize_loudness,
                metadata=meta,
            )
            extra = f", {tl_count} timeline cue(s), {ch_count} chapters"
        else:
            assemble_audio(
                clip_paths,
                out_path,
                fmt,
                normalize_loudness=cfg.normalize_loudness,
                metadata=meta,
            )
            extra = ""

        try:
            disp = str(out_path.relative_to(repo_root))
        except ValueError:
            disp = str(out_path)
        print(
            f"[ok] Built {fmt.upper()}: {disp} "
            f"({cur_time / 60.0:.1f} min{extra}, {synthesized} synthesized, {cache_hits} cached)"
        )
        if state_file:
            if fmt == "mp4":
                target_hash = video_hash
            elif fmt == "slidecast":
                target_hash = slidecast_hash
            else:
                target_hash = audio_hash
            formats_state[fmt] = {"inputs_hash": target_hash, "path": disp}

    if state_file:
        state_data["engine"] = engine_name
        state_data["version"] = engine_version
        state_file.write_text(json.dumps(state_data, indent=2) + "\n", encoding="utf-8")

    return 0
