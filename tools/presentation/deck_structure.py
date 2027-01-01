#!/usr/bin/env python3
"""Pure-stdlib presentation deck structure, speaker notes, and localization parity helpers."""

from __future__ import annotations

import os
import re
import shutil
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

FENCE_OPEN_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})([^\n]*)$")
HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.DOTALL)
TYPST_LINE_NOTE_RE = re.compile(r"^\s*//\s*note\s*:\s*(.*)$", re.IGNORECASE)
TYPST_BLOCK_NOTE_RE = re.compile(r"/\*\s*note\s*:(.*?)\*/", re.DOTALL | re.IGNORECASE)
MARP_DIRECTIVE_RE = re.compile(
    r"^\s*_?(?:class|paginate|header|footer|style|theme|"
    r"backgroundColor|backgroundImage|backgroundPosition|"
    r"backgroundRepeat|backgroundSize|color|size|"
    r"headingDivider|math|marp|transition)\s*:",
    re.IGNORECASE,
)
IGNORED_COMMENT_MARKERS = {"mermaid-dry-run"}


@dataclass(frozen=True)
class DeckSlideRef:
    index: int
    slide_id: str
    segment_file: str
    chapter_index: int
    is_auto: bool = False


@dataclass(frozen=True)
class DeckStructure:
    doc_name: str
    manifest_path: Path
    lang: str
    master: str
    title_slide: bool
    section_slides: bool
    segments: tuple[str, ...]
    chapter_count: int
    slides: tuple[DeckSlideRef, ...]


def is_within_roots(path: Path, roots: list[Path]) -> bool:
    resolved = path.resolve()
    for root in roots:
        try:
            resolved.relative_to(root.resolve())
            return True
        except ValueError:
            continue
    return False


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


def strip_yaml_frontmatter(text: str) -> tuple[str, bool]:
    """Strip leading YAML frontmatter from a segment file if accidentally present."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return text, False
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            block = lines[1:idx]
            if any(":" in ln for ln in block) and not any(
                ln.strip().startswith("#") for ln in block
            ):
                return "\n".join(lines[idx + 1 :]).lstrip("\n"), True
            break
    return text, False


def split_slides(markdown: str) -> list[str]:
    """Split markdown into slides on standalone `---` lines outside fenced code blocks."""
    slides: list[str] = []
    buf: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in markdown.splitlines():
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m:
                in_fence = True
                fence_char = m.group(2)[0]
                fence_len = len(m.group(2))
                buf.append(line)
                continue
            if line.strip() == "---":
                slides.append("\n".join(buf).strip())
                buf = []
                continue
            buf.append(line)
        else:
            stripped = line.strip()
            if stripped and set(stripped) == {fence_char} and len(stripped) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            buf.append(line)

    slides.append("\n".join(buf).strip())
    return [s for s in slides if s] if len(slides) > 1 else slides


def split_typst_slides(text: str) -> list[str]:
    """Split a native .typ segment into slides on standalone `// ---` lines outside raw blocks."""
    slides: list[str] = []
    buf: list[str] = []
    in_fence = False
    fence_len = 0

    for line in text.splitlines():
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m and m.group(2).startswith("`"):
                in_fence = True
                fence_len = len(m.group(2))
                buf.append(line)
                continue
            if line.strip() == "// ---":
                slides.append("\n".join(buf).strip())
                buf = []
                continue
            buf.append(line)
        else:
            stripped = line.strip()
            if stripped and set(stripped) == {"`"} and len(stripped) >= fence_len:
                in_fence = False
                fence_len = 0
            buf.append(line)

    slides.append("\n".join(buf).strip())
    return [s for s in slides if s] if len(slides) > 1 else slides


def extract_typst_speaker_notes(slide_typ: str) -> str:
    """Extract speaker notes from `// note: ...` lines and `/* note: ... */` blocks outside raw code."""
    outside = strip_fenced_code_blocks(slide_typ)
    notes: list[str] = []
    for match in TYPST_BLOCK_NOTE_RE.finditer(outside):
        body = match.group(1).strip()
        if body:
            notes.append(body)
    cleaned = TYPST_BLOCK_NOTE_RE.sub("", outside)
    line_buf: list[str] = []
    for line in cleaned.splitlines():
        m = TYPST_LINE_NOTE_RE.match(line)
        if m:
            txt = m.group(1).strip()
            if txt:
                line_buf.append(txt)
        elif line_buf:
            notes.append("\n".join(line_buf))
            line_buf = []
    if line_buf:
        notes.append("\n".join(line_buf))
    return "\n\n".join(notes)


def slide_id_for_parts(source_file: str, local_slide: int) -> str:
    """Return canonical stable slide ID from a SlideEntry's source_file and local_slide."""
    if source_file == "Presentation.toml":
        return "title"
    if source_file.startswith("section:"):
        return source_file
    return f"{source_file}#{local_slide}"


def strip_fenced_code_blocks(markdown: str) -> str:
    """Remove fenced code block contents so code comments are not parsed as Markdown notes."""
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in markdown.splitlines():
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m:
                in_fence = True
                fence_char = m.group(2)[0]
                fence_len = len(m.group(2))
                continue
            out.append(line)
        else:
            stripped = line.strip()
            if stripped and set(stripped) == {fence_char} and len(stripped) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0

    return "\n".join(out)


def extract_speaker_notes(slide_md: str) -> str:
    """Extract human speaker notes from HTML comments, ignoring fenced code and Marp directives."""
    outside_code = strip_fenced_code_blocks(slide_md)
    notes: list[str] = []
    for match in HTML_COMMENT_RE.finditer(outside_code):
        raw = match.group(1).strip()
        if not raw or raw.lower() in IGNORED_COMMENT_MARKERS:
            continue
        kept_lines = [
            ln.rstrip()
            for ln in raw.splitlines()
            if ln.strip() and not MARP_DIRECTIVE_RE.match(ln)
        ]
        if kept_lines:
            notes.append("\n".join(kept_lines).strip())
    return "\n\n".join(notes)


def _resolve_manifest_segments(
    raw: dict[str, Any],
    *,
    variant: str | None = None,
) -> tuple[list[tuple[str, str]], bool, bool]:
    """Return ([(file, title), ...], title_slide, section_slides) from parsed Presentation.toml."""
    pres = raw.get("presentation")
    if not isinstance(pres, dict):
        raise ValueError("Missing [presentation] table")

    raw_segments = raw.get("segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError("Missing [[segments]] entries")

    all_segs: list[tuple[str, str, bool]] = []
    for idx, item in enumerate(raw_segments):
        if isinstance(item, str):
            all_segs.append((item, "", True))
        elif isinstance(item, dict):
            fval = str(item.get("file") or "").strip()
            if not fval:
                raise ValueError(f"segments[{idx}] is missing required 'file' field")
            all_segs.append((fval, str(item.get("title") or ""), bool(item.get("enabled", True))))
        else:
            raise ValueError(f"Invalid segments[{idx}] entry")

    title_slide = bool(pres.get("title_slide", True))
    section_slides = bool(pres.get("section_slides", False))
    by_file = {f: (f, t) for f, t, _ in all_segs}

    if variant:
        variants = raw.get("variants") or {}
        if not isinstance(variants, dict) or variant not in variants:
            avail = ", ".join(sorted(variants)) if isinstance(variants, dict) and variants else "(none)"
            raise ValueError(f"Unknown variant '{variant}'. Available: {avail}")
        v_files = variants[variant].get("segments")
        if not isinstance(v_files, list) or not v_files:
            raise ValueError(f"Variant '{variant}' must declare a non-empty 'segments' list")
        selected = [by_file.get(str(f), (str(f), "")) for f in v_files]
    else:
        selected = [(f, t) for f, t, en in all_segs if en]
        if not selected:
            raise ValueError("No enabled segments found in Presentation.toml")

    return selected, title_slide, section_slides


def extract_deck_structure(
    manifest_path: Path,
    *,
    variant: str | None = None,
) -> DeckStructure:
    """Parse a presentation's manifest and segments on the host to extract structural slide IDs."""
    resolved_manifest = manifest_path.resolve()
    if not resolved_manifest.is_file():
        raise ValueError(f"Manifest not found: {resolved_manifest}")
    raw = tomllib.loads(resolved_manifest.read_text(encoding="utf-8"))
    pres = raw.get("presentation")
    if not isinstance(pres, dict):
        raise ValueError(f"Missing [presentation] table in {resolved_manifest}")

    src_dir = resolved_manifest.parent
    selected, title_slide, section_slides = _resolve_manifest_segments(raw, variant=variant)

    slides: list[DeckSlideRef] = []
    if title_slide:
        slides.append(
            DeckSlideRef(
                index=len(slides) + 1,
                slide_id="title",
                segment_file="Presentation.toml",
                chapter_index=0,
                is_auto=True,
            )
        )

    for chapter_idx, (seg_file, seg_title) in enumerate(selected, start=1):
        seg_path = (src_dir / seg_file).resolve()
        if not is_within_roots(seg_path, [src_dir]):
            raise ValueError(f"Segment path escapes presentation directory: {seg_file}")
        if not seg_path.is_file():
            raise FileNotFoundError(f"Segment file not found: {seg_file} ({seg_path})")

        if section_slides and seg_title:
            slides.append(
                DeckSlideRef(
                    index=len(slides) + 1,
                    slide_id=f"section:{seg_file}",
                    segment_file=seg_file,
                    chapter_index=chapter_idx,
                    is_auto=True,
                )
            )

        raw_text = seg_path.read_text(encoding="utf-8")
        if seg_path.suffix.lower() == ".typ":
            raw_slides = split_typst_slides(raw_text)
        else:
            cleaned_text, _ = strip_yaml_frontmatter(raw_text)
            raw_slides = split_slides(cleaned_text)
        for local_idx in range(1, len(raw_slides) + 1):
            slides.append(
                DeckSlideRef(
                    index=len(slides) + 1,
                    slide_id=slide_id_for_parts(seg_file, local_idx),
                    segment_file=seg_file,
                    chapter_index=chapter_idx,
                    is_auto=False,
                )
            )

    return DeckStructure(
        doc_name=src_dir.name,
        manifest_path=resolved_manifest,
        lang=str(pres.get("lang") or "en").strip(),
        master=str(pres.get("master") or "").strip(),
        title_slide=title_slide,
        section_slides=section_slides,
        segments=tuple(f for f, _ in selected),
        chapter_count=len(selected),
        slides=tuple(slides),
    )


def check_deck_parity(
    master_path: Path,
    localized_paths: list[Path],
    *,
    variant: str | None = None,
) -> tuple[list[str], list[str]]:
    """Verify structural 1:1 parity between a master deck and one or more localized decks."""
    master = extract_deck_structure(master_path, variant=variant)
    errors: list[str] = []
    warnings: list[str] = []

    master_ids = [s.slide_id for s in master.slides]

    for loc_path in localized_paths:
        loc = extract_deck_structure(loc_path, variant=variant)
        prefix = f"{loc.doc_name} (vs {master.doc_name})"

        if not loc.master:
            warnings.append(
                f"{prefix}: missing presentation.master (expected '{master.doc_name}')"
            )
        elif loc.master != master.doc_name:
            warnings.append(
                f"{prefix}: presentation.master is '{loc.master}', expected '{master.doc_name}'"
            )

        if loc.lang.lower() == master.lang.lower():
            warnings.append(
                f"{prefix}: presentation.lang '{loc.lang}' matches master lang '{master.lang}'"
            )

        if loc.title_slide != master.title_slide:
            errors.append(
                f"{prefix}: title_slide mismatch (master={master.title_slide}, localized={loc.title_slide})"
            )
        if loc.section_slides != master.section_slides:
            errors.append(
                f"{prefix}: section_slides mismatch (master={master.section_slides}, localized={loc.section_slides})"
            )
        if loc.segments != master.segments:
            errors.append(
                f"{prefix}: segment list mismatch (master={list(master.segments)}, localized={list(loc.segments)})"
            )
        if loc.chapter_count != master.chapter_count:
            errors.append(
                f"{prefix}: chapter count mismatch (master={master.chapter_count}, localized={loc.chapter_count})"
            )

        loc_ids = [s.slide_id for s in loc.slides]
        if len(loc_ids) != len(master_ids):
            errors.append(
                f"{prefix}: slide count mismatch (master={len(master_ids)}, localized={len(loc_ids)})"
            )

        mismatches = 0
        for idx, (m_id, l_id) in enumerate(zip(master_ids, loc_ids), start=1):
            if m_id != l_id:
                errors.append(
                    f"{prefix}: slide {idx} ID mismatch (master='{m_id}', localized='{l_id}')"
                )
                mismatches += 1
                if mismatches >= 5:
                    break

    return errors, warnings
