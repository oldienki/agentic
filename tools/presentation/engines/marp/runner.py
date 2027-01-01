#!/usr/bin/env python3
"""Marp presentation engine runner (executes inside Docker or directly for unit tests)."""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
for _candidate in (SCRIPT_DIR, SCRIPT_DIR.parent.parent):
    if (_candidate / "deck_structure.py").is_file():
        if str(_candidate) not in sys.path:
            sys.path.insert(0, str(_candidate))
        break
import deck_structure  # pylint: disable=wrong-import-position

from deck_structure import (  # pylint: disable=wrong-import-position
    FENCE_OPEN_RE,
    extract_speaker_notes,
    is_within_roots,
    slide_id_for_parts,
    split_slides,
    strip_yaml_frontmatter,
)

RUNNER_VERSION = "1.2.0"
SLIDECAST_SCHEMA_VERSION = 1
CWEBP_TIMEOUT_SECS = 60
BUILTIN_THEMES_DIR = SCRIPT_DIR / "themes"
CHECK_OVERFLOW_SCRIPT = SCRIPT_DIR / "check_overflow.mjs"

SUPPORTED_FORMATS = {"pdf", "html", "pptx", "slidecast"}
MARP_CORE_THEMES = {"default", "gaia", "uncover"}
DARK_THEMES = {"technical-dark", "dark"}
DEFAULT_LIGHT_THEME = "clean-light"
DEFAULT_DARK_THEME = "technical-dark"

MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_IMG_SRC_RE = re.compile(r"(<img\b[^>]*?\bsrc=)(['\"])([^'\"]+)\2", re.IGNORECASE)
CSS_URL_RE = re.compile(r"url\((['\"]?)([^)'\"]+)\1\)", re.IGNORECASE)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
HEADING_RE = re.compile(r"^\s*#{1,3}\s+(.+?)\s*$")


@dataclass
class SegmentSpec:
    file: str
    title: str = ""
    subtitle: str = ""
    enabled: bool = True


@dataclass
class LintConfig:
    max_words: int = 110
    max_bullets: int = 7
    max_code_lines: int = 18


@dataclass
class PresentationConfig:
    manifest_path: Path
    src_dir: Path
    doc_name: str
    title: str
    subtitle: str = ""
    author: str = ""
    date: str = ""
    lang: str = "en"
    master: str = ""
    engine: str = "marp"
    theme: str = "clean-light"
    themes: dict[str, str] = field(
        default_factory=lambda: {"light": DEFAULT_LIGHT_THEME, "dark": DEFAULT_DARK_THEME}
    )
    aspect_ratio: str = "16:9"
    formats: list[str] = field(default_factory=lambda: ["pdf"])
    paginate: bool = True
    footer: str = ""
    header: str = ""
    title_slide: bool = True
    section_slides: bool = False
    mermaid: dict[str, Any] = field(default_factory=dict)
    marp: dict[str, Any] = field(default_factory=dict)
    lint: LintConfig = field(default_factory=LintConfig)
    segments: list[SegmentSpec] = field(default_factory=list)
    variants: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class SlideEntry:
    global_index: int
    source_file: str
    local_slide: int
    markdown: str
    is_auto: bool = False


@dataclass
class StitchResult:
    markdown: str
    slides: list[SlideEntry]
    referenced_assets: set[Path]
    missing_assets: list[tuple[str, str]]  # (source_label, reason_or_path)
    warnings: list[str]
    mermaid_count: int = 0


def parse_manifest(manifest_path: Path) -> PresentationConfig:
    if not manifest_path.is_file():
        raise ValueError(f"Manifest not found: {manifest_path}")
    raw = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    pres = raw.get("presentation")
    if not isinstance(pres, dict):
        raise ValueError(f"Missing [presentation] table in {manifest_path}")

    title = str(pres.get("title") or "").strip()
    if not title:
        raise ValueError(f"Missing required presentation.title in {manifest_path}")

    raw_formats = pres.get("formats")
    if raw_formats is None:
        single_fmt = pres.get("format", "pdf")
        formats = [str(single_fmt).lower()]
    elif isinstance(raw_formats, list) and raw_formats:
        formats = [str(f).lower() for f in raw_formats]
    else:
        raise ValueError("presentation.formats must be a non-empty list of strings")

    for fmt in formats:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Unsupported format '{fmt}' in {manifest_path} "
                f"(supported: {', '.join(sorted(SUPPORTED_FORMATS))})"
            )

    raw_segments = raw.get("segments")
    if not isinstance(raw_segments, list) or not raw_segments:
        raise ValueError(f"Missing [[segments]] entries in {manifest_path}")

    segments: list[SegmentSpec] = []
    for idx, item in enumerate(raw_segments):
        if isinstance(item, str):
            segments.append(SegmentSpec(file=item))
        elif isinstance(item, dict):
            file_val = str(item.get("file") or "").strip()
            if not file_val:
                raise ValueError(f"segments[{idx}] is missing required 'file' field")
            segments.append(
                SegmentSpec(
                    file=file_val,
                    title=str(item.get("title") or ""),
                    subtitle=str(item.get("subtitle") or ""),
                    enabled=bool(item.get("enabled", True)),
                )
            )
        else:
            raise ValueError(f"Invalid segments[{idx}] entry in {manifest_path}")

    raw_lint = raw.get("lint") or {}
    lint_cfg = LintConfig(
        max_words=int(raw_lint.get("max_words", 110)),
        max_bullets=int(raw_lint.get("max_bullets", 7)),
        max_code_lines=int(raw_lint.get("max_code_lines", 18)),
    )

    engine_tbl = raw.get("engine") if isinstance(raw.get("engine"), dict) else {}
    marp_opts = dict(engine_tbl.get("marp") or raw.get("marp") or {})

    variants = raw.get("variants") or {}
    if not isinstance(variants, dict):
        raise ValueError("[variants] must be a table")

    raw_themes = raw.get("themes")
    if raw_themes is not None and not isinstance(raw_themes, dict):
        raise ValueError("[themes] must be a table")
    themes_map = {
        "light": str((raw_themes or {}).get("light") or DEFAULT_LIGHT_THEME).strip(),
        "dark": str((raw_themes or {}).get("dark") or DEFAULT_DARK_THEME).strip(),
    }

    src_dir = manifest_path.parent.resolve()
    return PresentationConfig(
        manifest_path=manifest_path.resolve(),
        src_dir=src_dir,
        doc_name=src_dir.name,
        title=title,
        subtitle=str(pres.get("subtitle") or ""),
        author=str(pres.get("author") or ""),
        date=str(pres.get("date") or ""),
        lang=str(pres.get("lang") or "en"),
        master=str(pres.get("master") or "").strip(),
        engine=str(pres.get("engine") or "marp").lower(),
        theme=str(pres.get("theme") or "clean-light"),
        themes=themes_map,
        aspect_ratio=str(pres.get("aspect_ratio") or "16:9"),
        formats=formats,
        paginate=bool(pres.get("paginate", True)),
        footer=str(pres.get("footer") or ""),
        header=str(pres.get("header") or ""),
        title_slide=bool(pres.get("title_slide", True)),
        section_slides=bool(pres.get("section_slides", False)),
        mermaid=dict(raw.get("mermaid") or {}),
        marp=marp_opts,
        lint=lint_cfg,
        segments=segments,
        variants=variants,
    )


def resolve_active_segments(
    cfg: PresentationConfig,
    *,
    variant: str | None = None,
    only_segment: str | None = None,
) -> tuple[list[SegmentSpec], bool]:
    """Return (selected_segments, include_title_slide)."""
    by_file = {seg.file: seg for seg in cfg.segments}

    if only_segment:
        if only_segment in by_file:
            return [by_file[only_segment]], False
        candidate = cfg.src_dir / only_segment
        if candidate.is_file():
            return [SegmentSpec(file=only_segment)], False
        raise ValueError(f"Segment not found: {only_segment}")

    if variant:
        if variant not in cfg.variants:
            avail = ", ".join(sorted(cfg.variants)) or "(none)"
            raise ValueError(f"Unknown variant '{variant}'. Available: {avail}")
        v_spec = cfg.variants[variant]
        v_files = v_spec.get("segments")
        if not isinstance(v_files, list) or not v_files:
            raise ValueError(f"Variant '{variant}' must declare a non-empty 'segments' list")
        selected: list[SegmentSpec] = []
        for fname in v_files:
            if fname in by_file:
                selected.append(by_file[fname])
            else:
                selected.append(SegmentSpec(file=str(fname)))
        return selected, cfg.title_slide

    active = [seg for seg in cfg.segments if seg.enabled]
    if not active:
        raise ValueError("No enabled segments found in Presentation.toml")
    return active, cfg.title_slide


def resolve_theme_css(
    cfg: PresentationConfig,
    repo_root: Path,
    theme_spec: str | None = None,
) -> tuple[str, Path | None]:
    """Resolve theme name and optional CSS file path."""
    theme = (theme_spec if theme_spec is not None else cfg.theme).strip()
    if theme.endswith(".css") or "/" in theme:
        candidate = (cfg.src_dir / theme).resolve()
        if not candidate.is_file():
            candidate = (repo_root / theme).resolve()
        if not candidate.is_file():
            raise ValueError(f"Custom theme CSS not found: {cfg.theme}")
        if not is_within_roots(candidate, [repo_root]):
            raise ValueError(f"Custom theme CSS escapes repository root: {cfg.theme}")
        theme_name = extract_theme_name(candidate) or candidate.stem
        return theme_name, candidate

    # Project-level shared theme in docs/presentations/themes/<theme>.css
    project_theme = repo_root / "docs" / "presentations" / "themes" / f"{theme}.css"
    if project_theme.is_file():
        return extract_theme_name(project_theme) or theme, project_theme

    # Built-in engine theme
    builtin_theme = BUILTIN_THEMES_DIR / f"{theme}.css"
    if builtin_theme.is_file():
        return extract_theme_name(builtin_theme) or theme, builtin_theme

    if theme in MARP_CORE_THEMES:
        return theme, None

    raise ValueError(
        f"Theme '{theme}' not found in project themes, built-in themes, or Marp core themes"
    )


def resolve_theme_variants(
    cfg: PresentationConfig,
    repo_root: Path,
    selector: str = "default",
) -> list[tuple[str, str, Path | None, bool]]:
    """Return ordered list of (slot, theme_name, css_path, is_dark) variants."""
    sel = selector.strip().lower()
    if sel == "default":
        if "slidecast" in cfg.formats:
            sel = "all"
        else:
            t_name, t_css = resolve_theme_css(cfg, repo_root, cfg.theme)
            is_dark = t_name in DARK_THEMES or cfg.theme.strip() == cfg.themes.get("dark")
            slot = "dark" if is_dark else "light"
            return [(slot, t_name, t_css, is_dark)]

    if sel == "all":
        l_name, l_css = resolve_theme_css(cfg, repo_root, cfg.themes["light"])
        d_name, d_css = resolve_theme_css(cfg, repo_root, cfg.themes["dark"])
        return [
            ("light", l_name, l_css, False),
            ("dark", d_name, d_css, True),
        ]
    if sel == "light":
        l_name, l_css = resolve_theme_css(cfg, repo_root, cfg.themes["light"])
        return [("light", l_name, l_css, False)]
    if sel == "dark":
        d_name, d_css = resolve_theme_css(cfg, repo_root, cfg.themes["dark"])
        return [("dark", d_name, d_css, True)]

    raise ValueError(f"Unsupported theme selector '{selector}' (expected: default, light, dark, all)")


def extract_theme_name(css_path: Path) -> str | None:
    head = css_path.read_text(encoding="utf-8")[:1024]
    m = re.search(r"@theme\s+([A-Za-z0-9_.-]+)", head)
    return m.group(1) if m else None


def build_mermaid_config(
    cfg: PresentationConfig,
    theme_name: str,
    *,
    is_dark: bool | None = None,
) -> dict[str, Any]:
    """Build deterministic Mermaid config matching light or dark presentation theme."""
    req_theme = str(cfg.mermaid.get("theme") or "auto").lower()
    effective_dark = (
        is_dark
        if is_dark is not None
        else (theme_name in DARK_THEMES)
    ) or req_theme == "dark"
    m_theme = "base" if req_theme == "auto" else req_theme
    font_family = "Inter, Noto Sans, DejaVu Sans, sans-serif"

    if m_theme == "base" and effective_dark:
        theme_vars = {
            "background": "transparent",
            "primaryColor": "#1b2a44",
            "primaryTextColor": "#e5ebf5",
            "primaryBorderColor": "#58a6ff",
            "lineColor": "#8ba3c7",
            "secondaryColor": "#182030",
            "tertiaryColor": "#141b29",
            "edgeLabelBackground": "#0f141e",
            "clusterBkg": "#141b29",
            "clusterBorder": "#334766",
            "fontFamily": font_family,
            "fontSize": "15px",
        }
    elif m_theme == "base":
        theme_vars = {
            "background": "transparent",
            "primaryColor": "#eaf1ff",
            "primaryTextColor": "#18202c",
            "primaryBorderColor": "#1d5fd6",
            "lineColor": "#475569",
            "secondaryColor": "#f5f7fb",
            "tertiaryColor": "#ffffff",
            "edgeLabelBackground": "#ffffff",
            "clusterBkg": "#f8fafc",
            "clusterBorder": "#cbd5e1",
            "fontFamily": font_family,
            "fontSize": "15px",
        }
    else:
        theme_vars = {
            "fontFamily": font_family,
            "fontSize": "15px",
        }

    return {
        "theme": m_theme,
        "themeVariables": theme_vars,
        "flowchart": {
            "htmlLabels": False,
            "useMaxWidth": True,
            "curve": "basis",
        },
        "sequence": {
            "useMaxWidth": True,
        },
    }


def render_mermaid_svg(
    diagram_code: str,
    mermaid_cfg: dict[str, Any],
    cache_dir: Path,
    *,
    dry_run: bool = False,
) -> Path | None:
    """Render a Mermaid diagram to a content-addressed cached SVG.

    When dry_run=True, performs no disk writes so the real Mermaid cache is never poisoned.
    """
    if dry_run:
        return None

    mermaid_cache = cache_dir / "mermaid"
    mermaid_cache.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(
        {
            "version": RUNNER_VERSION,
            "code": diagram_code.strip(),
            "config": mermaid_cfg,
        },
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()[:20]
    svg_path = mermaid_cache / f"{digest}.svg"

    if svg_path.is_file() and svg_path.stat().st_size > 0:
        return svg_path

    mmdc = shutil.which("mmdc")
    if not mmdc:
        raise RuntimeError("'mmdc' (mermaid-cli) not found in PATH")

    with tempfile.TemporaryDirectory(prefix="mmdc-") as tmp:
        tmp_dir = Path(tmp)
        in_file = tmp_dir / "diagram.mmd"
        cfg_file = tmp_dir / "mermaid.json"
        pup_file = tmp_dir / "puppeteer.json"
        out_file = tmp_dir / "diagram.svg"

        in_file.write_text(diagram_code.strip() + "\n", encoding="utf-8")
        cfg_file.write_text(json.dumps(mermaid_cfg), encoding="utf-8")
        pup_file.write_text(
            json.dumps(
                {
                    "executablePath": os.environ.get("PUPPETEER_EXECUTABLE_PATH", "/usr/bin/chromium"),
                    "args": [
                        "--no-sandbox",
                        "--disable-setuid-sandbox",
                        "--disable-dev-shm-usage",
                        "--disable-gpu",
                    ],
                }
            ),
            encoding="utf-8",
        )

        cmd = [
            mmdc,
            "-i",
            str(in_file),
            "-o",
            str(out_file),
            "-c",
            str(cfg_file),
            "-p",
            str(pup_file),
            "-b",
            "transparent",
        ]
        res = subprocess.run(cmd, text=True, capture_output=True)
        if res.returncode != 0 or not out_file.is_file():
            raise RuntimeError(
                f"Mermaid rendering failed (exit {res.returncode}):\n{res.stderr or res.stdout}"
            )
        tmp_target = svg_path.with_suffix(".svg.tmp")
        shutil.copyfile(out_file, tmp_target)
        os.replace(tmp_target, svg_path)

    return svg_path


def preprocess_mermaid_blocks(
    slide_md: str,
    mermaid_cfg: dict[str, Any],
    cache_dir: Path,
    *,
    allow_html: bool = True,
    dry_run: bool = False,
) -> tuple[str, int]:
    """Replace fenced ```mermaid blocks with rendered SVG image references."""
    lines = slide_md.splitlines()
    out: list[str] = []
    i = 0
    rendered_count = 0

    while i < len(lines):
        line = lines[i]
        m = FENCE_OPEN_RE.match(line)
        if m:
            fence_str = m.group(2)
            fence_char = fence_str[0]
            fence_len = len(fence_str)
            lang = m.group(3).strip().split()[0].lower() if m.group(3).strip() else ""

            if lang == "mermaid":
                body: list[str] = []
                i += 1
                while i < len(lines):
                    stripped = lines[i].strip()
                    if stripped and set(stripped) == {fence_char} and len(stripped) >= fence_len:
                        i += 1
                        break
                    body.append(lines[i])
                    i += 1

                svg_path = render_mermaid_svg(
                    "\n".join(body),
                    mermaid_cfg,
                    cache_dir,
                    dry_run=dry_run,
                )
                rendered_count += 1

                if svg_path is None:
                    out.append("<!-- mermaid-dry-run -->")
                elif allow_html:
                    out.append(f'<div class="diagram"><img src="{svg_path}" alt="diagram" /></div>')
                else:
                    out.append(f"![diagram]({svg_path})")
                continue

            out.append(line)
            i += 1
            while i < len(lines):
                out.append(lines[i])
                stripped = lines[i].strip()
                i += 1
                if stripped and set(stripped) == {fence_char} and len(stripped) >= fence_len:
                    break
            continue

        out.append(line)
        i += 1

    return "\n".join(out), rendered_count


def is_external_url(raw: str) -> bool:
    low = raw.strip().lower()
    return low.startswith(("http://", "https://", "data:", "mailto:", "#"))


def resolve_asset_path(
    raw_path: str,
    src_dir: Path,
    repo_root: Path,
    cache_dir: Path,
) -> tuple[Path | None, str | None]:
    """Resolve an asset path and enforce containment within repo_root or cache_dir."""
    cleaned = unquote(raw_path.strip())
    if cleaned.startswith("file://"):
        resolved = Path(unquote(urlparse(cleaned).path)).resolve()
    else:
        p = Path(cleaned)
        if p.is_absolute():
            resolved = p.resolve()
        else:
            candidate = (src_dir / p).resolve()
            if candidate.exists():
                resolved = candidate
            else:
                repo_candidate = (repo_root / p).resolve()
                resolved = repo_candidate if repo_candidate.exists() else candidate

    allowed_roots = [repo_root.resolve(), cache_dir.resolve()]
    if not is_within_roots(resolved, allowed_roots):
        return None, f"asset path escapes repository root: '{raw_path}'"
    if not resolved.is_file():
        return None, f"missing asset '{raw_path}'"
    return resolved, None


def rewrite_slide_assets(
    slide_md: str,
    src_dir: Path,
    repo_root: Path,
    cache_dir: Path,
    source_label: str,
    referenced_assets: set[Path],
    missing_assets: list[tuple[str, str]],
) -> str:
    """Resolve and validate relative image paths in Markdown and HTML <img> tags."""

    def repl_md(match: re.Match[str]) -> str:
        alt = match.group(1)
        raw_target = match.group(2)
        if is_external_url(raw_target):
            return match.group(0)
        resolved, err = resolve_asset_path(raw_target, src_dir, repo_root, cache_dir)
        if err or resolved is None:
            missing_assets.append((source_label, err or raw_target))
            return match.group(0)
        referenced_assets.add(resolved)
        return f"![{alt}]({resolved})"

    def repl_html(match: re.Match[str]) -> str:
        prefix, quote, raw_target = match.group(1), match.group(2), match.group(3)
        if is_external_url(raw_target):
            return match.group(0)
        resolved, err = resolve_asset_path(raw_target, src_dir, repo_root, cache_dir)
        if err or resolved is None:
            missing_assets.append((source_label, err or raw_target))
            return match.group(0)
        referenced_assets.add(resolved)
        return f"{prefix}{quote}{resolved}{quote}"

    lines = slide_md.splitlines()
    out: list[str] = []
    in_fence = False
    fence_char = ""
    fence_len = 0

    for line in lines:
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m:
                in_fence = True
                fence_char = m.group(2)[0]
                fence_len = len(m.group(2))
                out.append(line)
                continue
            line = MD_IMG_RE.sub(repl_md, line)
            line = HTML_IMG_SRC_RE.sub(repl_html, line)
            out.append(line)
        else:
            stripped = line.strip()
            if stripped and set(stripped) == {fence_char} and len(stripped) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            out.append(line)

    return "\n".join(out)


def build_marp_frontmatter(cfg: PresentationConfig, theme_name: str) -> str:
    lines = [
        "---",
        "marp: true",
        f"theme: {theme_name}",
        f"size: {cfg.aspect_ratio}",
        f"paginate: {'true' if cfg.paginate else 'false'}",
        f"lang: {cfg.lang}",
        f"title: {json.dumps(cfg.title, ensure_ascii=False)}",
    ]
    if cfg.footer:
        lines.append(f"footer: {json.dumps(cfg.footer, ensure_ascii=False)}")
    if cfg.header:
        lines.append(f"header: {json.dumps(cfg.header, ensure_ascii=False)}")
    if cfg.marp.get("math"):
        lines.append(f"math: {cfg.marp['math']}")
    lines.append("---")
    return "\n".join(lines)


def build_title_slide(cfg: PresentationConfig, variant: str | None = None) -> str:
    v_spec = cfg.variants.get(variant, {}) if variant else {}
    title = str(v_spec.get("title") or cfg.title)
    subtitle = str(v_spec.get("subtitle") or cfg.subtitle)

    parts = [
        "<!-- _class: lead -->",
        "<!-- _paginate: false -->",
        "<!-- _footer: \"\" -->",
        f"# {title}",
    ]
    if subtitle:
        parts.append("")
        parts.append(subtitle)
    meta_items = [x for x in (cfg.author, cfg.date) if x]
    if meta_items:
        parts.append("")
        parts.append(f'<div class="meta">{" • ".join(meta_items)}</div>')
    return "\n".join(parts)


def build_section_slide(seg: SegmentSpec) -> str:
    parts = [
        "<!-- _class: section -->",
        "<!-- _paginate: false -->",
        f"# {seg.title}",
    ]
    if seg.subtitle:
        parts.append("")
        parts.append(seg.subtitle)
    return "\n".join(parts)


def stitch_deck(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    theme_name: str,
    *,
    variant: str | None = None,
    only_segment: str | None = None,
    dry_run_mermaid: bool = False,
    is_dark: bool | None = None,
) -> StitchResult:
    selected_segments, include_title = resolve_active_segments(
        cfg, variant=variant, only_segment=only_segment
    )
    allow_html = bool(cfg.marp.get("html", True))
    mermaid_cfg = build_mermaid_config(cfg, theme_name, is_dark=is_dark)

    slides: list[SlideEntry] = []
    referenced_assets: set[Path] = set()
    missing_assets: list[tuple[str, str]] = []
    warnings: list[str] = []
    total_mermaid = 0

    if include_title:
        slides.append(
            SlideEntry(
                global_index=len(slides) + 1,
                source_file="Presentation.toml",
                local_slide=0,
                markdown=build_title_slide(cfg, variant=variant),
                is_auto=True,
            )
        )

    for seg in selected_segments:
        seg_path = (cfg.src_dir / seg.file).resolve()
        if not is_within_roots(seg_path, [cfg.src_dir]):
            raise ValueError(f"Segment path escapes presentation directory: {seg.file}")
        if not seg_path.is_file():
            raise FileNotFoundError(f"Segment file not found: {seg.file} ({seg_path})")

        if cfg.section_slides and seg.title and not only_segment:
            slides.append(
                SlideEntry(
                    global_index=len(slides) + 1,
                    source_file=f"section:{seg.file}",
                    local_slide=0,
                    markdown=build_section_slide(seg),
                    is_auto=True,
                )
            )

        raw_text = seg_path.read_text(encoding="utf-8")
        cleaned_text, had_fm = strip_yaml_frontmatter(raw_text)
        if had_fm:
            warnings.append(
                f"{seg.file}: stripped leading YAML frontmatter (configure deck metadata in Presentation.toml)"
            )

        raw_slides = split_slides(cleaned_text)
        for local_idx, raw_slide in enumerate(raw_slides, start=1):
            label = f"{seg.file}#{local_idx}"
            with_mermaid, m_count = preprocess_mermaid_blocks(
                raw_slide,
                mermaid_cfg,
                cache_dir,
                allow_html=allow_html,
                dry_run=dry_run_mermaid,
            )
            total_mermaid += m_count
            with_assets = rewrite_slide_assets(
                with_mermaid,
                cfg.src_dir,
                repo_root,
                cache_dir,
                label,
                referenced_assets,
                missing_assets,
            )
            slides.append(
                SlideEntry(
                    global_index=len(slides) + 1,
                    source_file=seg.file,
                    local_slide=local_idx,
                    markdown=with_assets,
                    is_auto=False,
                )
            )

    frontmatter = build_marp_frontmatter(cfg, theme_name)
    body = "\n\n---\n\n".join(entry.markdown for entry in slides)
    full_markdown = f"{frontmatter}\n\n{body}\n"

    return StitchResult(
        markdown=full_markdown,
        slides=slides,
        referenced_assets=referenced_assets,
        missing_assets=missing_assets,
        warnings=warnings,
        mermaid_count=total_mermaid,
    )


def lint_slide_density(entry: SlideEntry, cfg: LintConfig) -> list[str]:
    """Check slide text density (words, bullets, code lines), ignoring speaker notes."""
    if entry.is_auto:
        return []

    visible = HTML_COMMENT_RE.sub("", entry.markdown)
    lines = visible.splitlines()

    bullet_count = 0
    max_code_block = 0
    in_fence = False
    fence_char = ""
    fence_len = 0
    cur_code_lines = 0
    prose_parts: list[str] = []

    for line in lines:
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m:
                in_fence = True
                fence_char = m.group(2)[0]
                fence_len = len(m.group(2))
                cur_code_lines = 0
                continue
            if BULLET_RE.match(line):
                bullet_count += 1
            text_only = re.sub(r"<[^>]+>", " ", line)
            text_only = MD_IMG_RE.sub(" ", text_only)
            prose_parts.append(text_only)
        else:
            stripped = line.strip()
            if stripped and set(stripped) == {fence_char} and len(stripped) >= fence_len:
                in_fence = False
                max_code_block = max(max_code_block, cur_code_lines)
                cur_code_lines = 0
            else:
                cur_code_lines += 1

    if in_fence:
        max_code_block = max(max_code_block, cur_code_lines)

    words = re.findall(r"[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9_-]*", " ".join(prose_parts))
    word_count = len(words)

    warnings: list[str] = []
    if word_count > cfg.max_words:
        warnings.append(f"dense text: {word_count} words (budget <= {cfg.max_words})")
    if bullet_count > cfg.max_bullets:
        warnings.append(f"too many bullets: {bullet_count} (budget <= {cfg.max_bullets})")
    if max_code_block > cfg.max_code_lines:
        warnings.append(f"long code block: {max_code_block} lines (budget <= {cfg.max_code_lines})")
    return warnings


def find_unused_assets(cfg: PresentationConfig, referenced_assets: set[Path]) -> list[Path]:
    assets_dir = cfg.src_dir / "assets"
    if not assets_dir.is_dir():
        return []
    unused: list[Path] = []
    for p in sorted(assets_dir.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        if p.resolve() not in referenced_assets:
            unused.append(p.resolve())
    return unused


def file_to_data_uri(path: Path) -> str:
    mime, _ = mimetypes.guess_type(str(path))
    if not mime:
        mime = "image/svg+xml" if path.suffix.lower() == ".svg" else "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def inline_html_assets(
    html_text: str,
    base_dir: Path,
    allowed_roots: list[Path] | None = None,
) -> tuple[str, int]:
    """Inline all local <img> and CSS url() file references within allowed_roots into data URIs."""
    roots = [r.resolve() for r in (allowed_roots or [base_dir])]
    inlined = 0

    def try_inline(raw_ref: str) -> str | None:
        nonlocal inlined
        if is_external_url(raw_ref):
            return None
        cleaned = unquote(raw_ref.strip())
        if cleaned.startswith("file://"):
            p = Path(unquote(urlparse(cleaned).path)).resolve()
        else:
            p = Path(cleaned)
            p = p.resolve() if p.is_absolute() else (base_dir / p).resolve()
        if p.is_file() and is_within_roots(p, roots):
            inlined += 1
            return file_to_data_uri(p)
        return None

    def repl_img(match: re.Match[str]) -> str:
        prefix, quote, ref = match.group(1), match.group(2), match.group(3)
        uri = try_inline(ref)
        if uri is None:
            return match.group(0)
        return f"{prefix}{quote}{uri}{quote}"

    def repl_css_url(match: re.Match[str]) -> str:
        quote, ref = match.group(1), match.group(2)
        uri = try_inline(ref)
        if uri is None:
            return match.group(0)
        q = quote or '"'
        return f"url({q}{uri}{q})"

    out = HTML_IMG_SRC_RE.sub(repl_img, html_text)
    out = CSS_URL_RE.sub(repl_css_url, out)
    return out, inlined


def stage_watch_assets(
    markdown: str,
    watch_dir: Path,
    referenced_assets: set[Path],
) -> str:
    """Copy referenced assets inside watch_dir/_assets so `marp -s` HTTP server can serve them."""
    assets_stage = watch_dir / "_assets"
    assets_stage.mkdir(parents=True, exist_ok=True)
    rewritten = markdown

    for asset in sorted(referenced_assets):
        if not asset.is_file():
            continue
        digest = hashlib.sha256(asset.read_bytes()).hexdigest()[:16]
        staged_name = f"{digest}{asset.suffix.lower()}"
        staged_path = assets_stage / staged_name
        if not staged_path.is_file():
            shutil.copyfile(asset, staged_path)
        rel_ref = f"_assets/{staged_name}"
        rewritten = rewritten.replace(str(asset), rel_ref)

    return rewritten


def compute_inputs_hash(
    cfg: PresentationConfig,
    selected_segments: list[SegmentSpec],
    referenced_assets: set[Path],
    theme_css: Path | None,
    *,
    repo_root: Path,
    variant: str | None,
    theme_css_list: list[Path | None] | None = None,
    extra_tag: str = "",
) -> str:
    h = hashlib.sha256()
    h.update(f"runner={RUNNER_VERSION}\n".encode("utf-8"))
    h.update(f"variant={variant or ''}\n".encode("utf-8"))
    if extra_tag:
        h.update(f"extra={extra_tag}\n".encode("utf-8"))

    files_to_hash: list[Path] = [cfg.manifest_path]
    for seg in selected_segments:
        files_to_hash.append((cfg.src_dir / seg.file).resolve())
    for asset in sorted(referenced_assets):
        if asset.is_file():
            files_to_hash.append(asset.resolve())

    css_candidates = theme_css_list if theme_css_list is not None else [theme_css]
    seen_css: set[Path] = set()
    for css in css_candidates:
        if css and css.is_file():
            resolved_css = css.resolve()
            if resolved_css not in seen_css:
                seen_css.add(resolved_css)
                files_to_hash.append(resolved_css)

    for fp in files_to_hash:
        try:
            label = fp.relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            label = fp.as_posix()
        h.update(f"FILE:{label}\n".encode("utf-8"))
        h.update(fp.read_bytes())
        h.update(b"\n")

    return h.hexdigest()


def png_dimensions(png_path: Path) -> tuple[int, int]:
    """Read (width, height) from a PNG file's IHDR chunk using stdlib struct."""
    header = png_path.read_bytes()[:24]
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        raise ValueError(f"Invalid PNG header in {png_path}")
    width, height = struct.unpack(">II", header[16:24])
    return int(width), int(height)


def convert_png_to_webp(src_png: Path, dst_webp: Path) -> None:
    """Convert a rendered slide PNG to crisp WebP via cwebp."""
    cwebp = shutil.which("cwebp")
    if not cwebp:
        raise RuntimeError("'cwebp' binary not found in PATH (install Debian package 'webp')")
    dst_webp.parent.mkdir(parents=True, exist_ok=True)
    try:
        res = subprocess.run(
            [cwebp, "-quiet", "-q", "90", "-sharp_yuv", str(src_png), "-o", str(dst_webp)],
            text=True,
            capture_output=True,
            timeout=CWEBP_TIMEOUT_SECS,
        )
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"cwebp timed out after {CWEBP_TIMEOUT_SECS}s for {src_png.name}"
        ) from exc
    if res.returncode != 0 or not dst_webp.is_file():
        raise RuntimeError(
            f"cwebp failed for {src_png.name} (exit {res.returncode}):\n{res.stderr or res.stdout}"
        )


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


def build_slidecast_chapters(
    selected_segments: list[SegmentSpec],
    slides: list[SlideEntry],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Build ordered chapter entries and segment-file -> 1-based chapter index map."""
    seg_to_chapter: dict[str, int] = {
        seg.file: idx for idx, seg in enumerate(selected_segments, start=1)
    }
    first_slide_by_seg: dict[str, str] = {}
    for entry in slides:
        if entry.source_file == "Presentation.toml":
            continue
        seg_key = (
            entry.source_file[len("section:") :]
            if entry.source_file.startswith("section:")
            else entry.source_file
        )
        if seg_key not in first_slide_by_seg:
            first_slide_by_seg[seg_key] = slide_id_for_parts(entry.source_file, entry.local_slide)

    chapters: list[dict[str, Any]] = []
    for idx, seg in enumerate(selected_segments, start=1):
        chapters.append(
            {
                "index": idx,
                "id": seg.file,
                "title": seg.title or Path(seg.file).stem,
                "slide_id": first_slide_by_seg.get(seg.file, f"{seg.file}#1"),
            }
        )
    return chapters, seg_to_chapter


def run_marp(
    deck_md: Path,
    *,
    output: Path,
    fmt: str,
    theme_css: Path | None,
    allow_html: bool,
) -> None:
    marp_bin = shutil.which("marp")
    if not marp_bin:
        raise RuntimeError("'marp' CLI not found in PATH")

    cmd = [marp_bin, str(deck_md), "--allow-local-files", "--no-stdin"]
    if allow_html:
        cmd.append("--html")
    if theme_css:
        cmd.extend(["--theme-set", str(theme_css)])

    if fmt == "pdf":
        cmd.extend(["--pdf", "-o", str(output)])
    elif fmt == "pptx":
        cmd.extend(["--pptx", "-o", str(output)])
    elif fmt == "html":
        cmd.extend(["-o", str(output)])
    elif fmt == "png":
        cmd.extend(["--images", "png", "--image-scale", "1.25", "-o", str(output)])
    else:
        raise ValueError(f"Unsupported Marp export format: {fmt}")

    env = dict(os.environ)
    env.setdefault("CHROME_PATH", "/usr/bin/chromium")
    env.setdefault("PUPPETEER_EXECUTABLE_PATH", "/usr/bin/chromium")

    res = subprocess.run(cmd, text=True, capture_output=True, env=env)
    if res.returncode != 0:
        raise RuntimeError(
            f"marp failed ({fmt}, exit {res.returncode}):\n{res.stderr or res.stdout}"
        )


def run_overflow_check(html_path: Path) -> dict[str, Any]:
    node_bin = shutil.which("node")
    if not node_bin:
        raise RuntimeError("'node' binary not found in PATH")
    res = subprocess.run(
        [node_bin, str(CHECK_OVERFLOW_SCRIPT), str(html_path)],
        text=True,
        capture_output=True,
    )
    if res.returncode != 0:
        raise RuntimeError(
            f"check_overflow.mjs failed (exit {res.returncode}):\n{res.stderr or res.stdout}"
        )
    return json.loads(res.stdout)


def slide_heading(md: str) -> str:
    for line in HTML_COMMENT_RE.sub("", md).splitlines():
        m = HEADING_RE.match(line)
        if m:
            return m.group(1).strip()[:70]
    return ""


def action_check(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    *,
    variant: str | None,
    only_segment: str | None,
    static_only: bool,
    strict: bool,
    theme_selector: str = "default",
) -> int:
    theme_variants = resolve_theme_variants(cfg, repo_root, theme_selector)
    multi_theme = len(theme_variants) > 1
    doc_cache = cache_dir / cfg.doc_name
    doc_cache.mkdir(parents=True, exist_ok=True)

    errors: list[str] = []
    warnings: list[str] = []
    slide_count = 0
    mermaid_count = 0

    for idx_t, (slot, theme_name, theme_css, is_dark) in enumerate(theme_variants):
        prefix = f"[{slot}] " if multi_theme else ""
        stitch = stitch_deck(
            cfg,
            repo_root,
            cache_dir,
            theme_name,
            variant=variant,
            only_segment=only_segment,
            dry_run_mermaid=static_only,
            is_dark=is_dark,
        )
        slide_count = len(stitch.slides)
        mermaid_count = stitch.mermaid_count

        if idx_t == 0:
            warnings.extend(stitch.warnings)
            for src_label, reason in stitch.missing_assets:
                errors.append(f"{src_label}: {reason}")
            if not only_segment and not variant:
                for unused in find_unused_assets(cfg, stitch.referenced_assets):
                    rel = unused.relative_to(cfg.src_dir)
                    warnings.append(f"unused asset: {rel}")
            for entry in stitch.slides:
                for msg in lint_slide_density(entry, cfg.lint):
                    loc = f"slide {entry.global_index} ({entry.source_file}#{entry.local_slide})"
                    warnings.append(f"{loc}: {msg}")

        if not static_only and not errors:
            deck_md = doc_cache / f"check-deck-{slot}.md"
            deck_html = doc_cache / f"check-deck-{slot}.html"
            deck_md.write_text(stitch.markdown, encoding="utf-8")

            run_marp(
                deck_md,
                output=deck_html,
                fmt="html",
                theme_css=theme_css,
                allow_html=bool(cfg.marp.get("html", True)),
            )
            ov_report = run_overflow_check(deck_html)

            for item in ov_report.get("slides", []):
                idx = int(item["slide"])
                entry = stitch.slides[idx - 1] if 1 <= idx <= len(stitch.slides) else None
                src = (
                    f"{entry.source_file}#{entry.local_slide}"
                    if entry and not entry.is_auto
                    else (entry.source_file if entry else "?")
                )
                heading = item.get("heading") or (slide_heading(entry.markdown) if entry else "")
                label = f"{prefix}slide {idx} ({src}{f' — {heading}' if heading else ''})"

                if item.get("overflow_y_px", 0) > 0:
                    errors.append(
                        f"{label}: vertical overflow (+{item['overflow_y_px']}px) "
                        f"[{', '.join(item.get('clipped', []))}]"
                    )
                if item.get("overflow_x_px", 0) > 0:
                    errors.append(
                        f"{label}: horizontal overflow (+{item['overflow_x_px']}px) "
                        f"[{', '.join(item.get('clipped', []))}]"
                    )
                for bimg in item.get("broken_images", []):
                    errors.append(f"{label}: broken image '{bimg}'")
                if item.get("empty"):
                    warnings.append(f"{label}: empty slide")
                for clip in item.get("clipped", []):
                    if "overlaps footer" in clip and item.get("overflow_y_px", 0) == 0:
                        warnings.append(f"{label}: {clip}")

    theme_info = f", themes={'+'.join(slot for slot, _, _, _ in theme_variants)}" if multi_theme else ""
    print(
        f"[check] {cfg.doc_name}: {slide_count} slide(s), "
        f"{mermaid_count} mermaid diagram(s){theme_info}, "
        f"{len(errors)} error(s), {len(warnings)} warning(s)"
    )
    for w in warnings:
        print(f"  [warn] {w}")
    for e in errors:
        print(f"  [error] {e}")

    if errors or (strict and warnings):
        return 1
    return 0


def _render_preview_dir(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    slides_dir: Path,
    deck_md: Path,
    *,
    theme_name: str,
    theme_css: Path | None,
    is_dark: bool,
    variant: str | None,
    only_segment: str | None,
) -> int:
    stitch = stitch_deck(
        cfg,
        repo_root,
        cache_dir,
        theme_name,
        variant=variant,
        only_segment=only_segment,
        is_dark=is_dark,
    )
    if stitch.missing_assets:
        for src_label, reason in stitch.missing_assets:
            print(f"[error] {src_label}: {reason}", file=sys.stderr)
        return 1

    if slides_dir.exists():
        shutil.rmtree(slides_dir)
    slides_dir.mkdir(parents=True, exist_ok=True)

    deck_md.write_text(stitch.markdown, encoding="utf-8")

    out_base = slides_dir / "slide.png"
    run_marp(
        deck_md,
        output=out_base,
        fmt="png",
        theme_css=theme_css,
        allow_html=bool(cfg.marp.get("html", True)),
    )

    pngs = sorted(slides_dir.glob("slide*.png"))
    manifest_slides: list[dict[str, Any]] = []
    print(f"[preview] Rendered {len(pngs)} slide image(s) to {slides_dir}:")
    for idx, png in enumerate(pngs, start=1):
        entry = stitch.slides[idx - 1] if idx <= len(stitch.slides) else None
        src = (
            f"{entry.source_file}#{entry.local_slide}"
            if entry and not entry.is_auto
            else (entry.source_file if entry else "?")
        )
        heading = slide_heading(entry.markdown) if entry else ""
        manifest_slides.append(
            {
                "slide": idx,
                "file": png.name,
                "source": src,
                "heading": heading,
            }
        )
        try:
            disp = png.relative_to(repo_root)
        except ValueError:
            disp = png
        print(f"  {idx:02d}. {disp}  <- {src}{f' ({heading})' if heading else ''}")

    manifest_out = slides_dir / "manifest.json"
    manifest_out.write_text(
        json.dumps(
            {
                "doc_name": cfg.doc_name,
                "variant": variant,
                "segment": only_segment,
                "slide_count": len(manifest_slides),
                "slides": manifest_slides,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return 0


def action_preview(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    *,
    variant: str | None,
    only_segment: str | None,
    theme_selector: str = "default",
) -> int:
    theme_variants = resolve_theme_variants(cfg, repo_root, theme_selector)
    multi_theme = len(theme_variants) > 1
    doc_cache = cache_dir / cfg.doc_name
    doc_cache.mkdir(parents=True, exist_ok=True)
    suffix = f"-{Path(only_segment).stem}" if only_segment else (f"-{variant}" if variant else "")

    if not multi_theme:
        slot, theme_name, theme_css, is_dark = theme_variants[0]
        slides_dir = doc_cache / f"slides{suffix}"
        deck_md = doc_cache / f"preview{suffix}.md"
        return _render_preview_dir(
            cfg,
            repo_root,
            cache_dir,
            slides_dir,
            deck_md,
            theme_name=theme_name,
            theme_css=theme_css,
            is_dark=is_dark,
            variant=variant,
            only_segment=only_segment,
        )

    rendered_dirs: dict[str, Path] = {}
    for slot, theme_name, theme_css, is_dark in theme_variants:
        slides_dir = doc_cache / f"slides-{slot}{suffix}"
        deck_md = doc_cache / f"preview-{slot}{suffix}.md"
        rc = _render_preview_dir(
            cfg,
            repo_root,
            cache_dir,
            slides_dir,
            deck_md,
            theme_name=theme_name,
            theme_css=theme_css,
            is_dark=is_dark,
            variant=variant,
            only_segment=only_segment,
        )
        if rc != 0:
            return rc
        rendered_dirs[slot] = slides_dir

    # Keep canonical slides/ synced to primary theme so mp4 callers remain backwards-compatible
    primary_name, _ = resolve_theme_css(cfg, repo_root, cfg.theme)
    primary_is_dark = primary_name in DARK_THEMES or cfg.theme.strip() == cfg.themes.get("dark")
    primary_slot = "dark" if primary_is_dark else "light"
    primary_src = rendered_dirs.get(primary_slot) or next(iter(rendered_dirs.values()))
    canonical_dir = doc_cache / f"slides{suffix}"
    staged_canonical = canonical_dir.with_name(f".{canonical_dir.name}.{os.getpid()}.tmp")
    if staged_canonical.exists():
        shutil.rmtree(staged_canonical)
    try:
        shutil.copytree(primary_src, staged_canonical)
        atomic_replace_dir(staged_canonical, canonical_dir)
    finally:
        if staged_canonical.exists():
            shutil.rmtree(staged_canonical)
    return 0


def action_build(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    output_dir: Path,
    *,
    variant: str | None,
    formats_override: list[str] | None,
    force: bool,
    slidecast_dir: Path | None = None,
) -> int:
    theme_name, theme_css = resolve_theme_css(cfg, repo_root)
    doc_cache = cache_dir / cfg.doc_name
    doc_cache.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    v_spec = cfg.variants.get(variant, {}) if variant else {}
    if formats_override:
        formats = [f.lower() for f in formats_override]
    elif isinstance(v_spec.get("formats"), list) and v_spec["formats"]:
        formats = [str(f).lower() for f in v_spec["formats"]]
    else:
        formats = list(cfg.formats)

    for fmt in formats:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(f"Unsupported format '{fmt}'")

    effective_slidecast_dir: Path | None = None
    dual_variants: list[tuple[str, str, Path | None, bool]] = []
    if "slidecast" in formats:
        effective_slidecast_dir = (slidecast_dir or (repo_root / "output" / "slidecasts")).resolve()
        if not is_within_roots(effective_slidecast_dir, [repo_root]):
            raise ValueError(
                f"Slidecast output directory escapes repository root: {effective_slidecast_dir}"
            )
        effective_slidecast_dir.mkdir(parents=True, exist_ok=True)
        dual_variants = resolve_theme_variants(cfg, repo_root, "all")

    selected_segments, _ = resolve_active_segments(cfg, variant=variant)
    needs_primary = any(fmt != "slidecast" for fmt in formats)

    stitch: StitchResult | None = None
    if needs_primary:
        primary_is_dark = theme_name in DARK_THEMES or cfg.theme.strip() == cfg.themes.get("dark")
        stitch = stitch_deck(
            cfg,
            repo_root,
            cache_dir,
            theme_name,
            variant=variant,
            is_dark=primary_is_dark,
        )
        if stitch.missing_assets:
            for src_label, reason in stitch.missing_assets:
                print(f"[error] {src_label}: {reason}", file=sys.stderr)
            return 1

    # For slidecast hash calculation, inspect referenced assets without rendering Mermaid twice
    slidecast_ref_assets: set[Path] = set(stitch.referenced_assets) if stitch else set()
    if "slidecast" in formats and stitch is None:
        dry_st = stitch_deck(
            cfg,
            repo_root,
            cache_dir,
            dual_variants[0][1],
            variant=variant,
            dry_run_mermaid=True,
            is_dark=dual_variants[0][3],
        )
        if dry_st.missing_assets:
            for src_label, reason in dry_st.missing_assets:
                print(f"[error] {src_label}: {reason}", file=sys.stderr)
            return 1
        slidecast_ref_assets = set(dry_st.referenced_assets)

    out_stem = f"{cfg.doc_name}-{variant}" if variant else cfg.doc_name
    expected_outputs: dict[str, Path] = {}
    format_hashes: dict[str, str] = {}

    if needs_primary and stitch is not None:
        primary_hash = compute_inputs_hash(
            cfg,
            selected_segments,
            stitch.referenced_assets,
            theme_css,
            repo_root=repo_root,
            variant=variant,
        )
        for fmt in formats:
            if fmt != "slidecast":
                expected_outputs[fmt] = output_dir / f"{out_stem}.{fmt}"
                format_hashes[fmt] = primary_hash

    if "slidecast" in formats and effective_slidecast_dir is not None:
        slidecast_hash = compute_inputs_hash(
            cfg,
            selected_segments,
            slidecast_ref_assets,
            None,
            repo_root=repo_root,
            variant=variant,
            theme_css_list=[v[2] for v in dual_variants],
            extra_tag=f"slidecast-v{SLIDECAST_SCHEMA_VERSION}",
        )
        expected_outputs["slidecast"] = effective_slidecast_dir / out_stem
        format_hashes["slidecast"] = slidecast_hash

    state_file = doc_cache / f"build-state-{variant or 'default'}.json"
    state_data: dict[str, Any] = {"runner_version": RUNNER_VERSION, "formats": {}}
    if state_file.is_file():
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
        prev_entry = formats_state.get(fmt) or {}
        exists = (out_path / "slidecast.json").is_file() if fmt == "slidecast" else out_path.is_file()
        if not force and prev_entry.get("inputs_hash") == format_hashes[fmt] and exists:
            up_to_date.append(str(out_path.relative_to(repo_root)))
        else:
            to_build[fmt] = out_path

    if not to_build:
        print(f"[up-to-date] {cfg.doc_name}: inputs unchanged ({', '.join(up_to_date)})")
        return 0
    if up_to_date:
        print(f"[up-to-date] {cfg.doc_name}: skipped unchanged ({', '.join(up_to_date)})")

    allow_html = bool(cfg.marp.get("html", True))
    allowed_roots = [repo_root.resolve(), cache_dir.resolve()]
    deck_md = doc_cache / f"build-{variant or 'default'}.md"
    if stitch is not None and any(fmt != "slidecast" for fmt in to_build):
        deck_md.write_text(stitch.markdown, encoding="utf-8")

    for fmt, out_path in to_build.items():
        if fmt == "slidecast":
            staging_dir = out_path.with_name(f".{out_path.name}.{os.getpid()}.tmp")
            if staging_dir.exists():
                shutil.rmtree(staging_dir)
            staging_dir.mkdir(parents=True, exist_ok=True)
            try:
                ref_slides: list[SlideEntry] = []
                width = 0
                height = 0
                theme_files: dict[str, list[str]] = {}
                for slot, t_name, t_css, is_dark in dual_variants:
                    t_stitch = stitch_deck(
                        cfg,
                        repo_root,
                        cache_dir,
                        t_name,
                        variant=variant,
                        is_dark=is_dark,
                    )
                    if t_stitch.missing_assets:
                        for src_label, reason in t_stitch.missing_assets:
                            print(f"[error] {src_label}: {reason}", file=sys.stderr)
                        return 1
                    if not ref_slides:
                        ref_slides = t_stitch.slides

                    with tempfile.TemporaryDirectory(prefix=f"sc-{slot}-") as tmp_str:
                        tmp_dir = Path(tmp_str)
                        t_md = tmp_dir / "deck.md"
                        t_md.write_text(t_stitch.markdown, encoding="utf-8")
                        run_marp(
                            t_md,
                            output=tmp_dir / "slide.png",
                            fmt="png",
                            theme_css=t_css,
                            allow_html=allow_html,
                        )
                        pngs = sorted(tmp_dir.glob("slide*.png"))
                        if len(pngs) != len(t_stitch.slides):
                            raise RuntimeError(
                                f"Slidecast '{slot}' PNG count ({len(pngs)}) does not match "
                                f"stitched slide count ({len(t_stitch.slides)})"
                            )
                        rel_list: list[str] = []
                        for idx, png in enumerate(pngs, start=1):
                            if width == 0 and height == 0:
                                width, height = png_dimensions(png)
                            rel_webp = f"slides/{slot}/{idx:02d}.webp"
                            convert_png_to_webp(png, staging_dir / rel_webp)
                            rel_list.append(rel_webp)
                        theme_files[slot] = rel_list

                chapters, seg_to_chapter = build_slidecast_chapters(selected_segments, ref_slides)
                slides_payload: list[dict[str, Any]] = []
                for idx, entry in enumerate(ref_slides, start=1):
                    s_id = slide_id_for_parts(entry.source_file, entry.local_slide)
                    if entry.source_file == "Presentation.toml":
                        ch_idx = 0
                    elif entry.source_file.startswith("section:"):
                        ch_idx = seg_to_chapter.get(entry.source_file[len("section:") :], 0)
                    else:
                        ch_idx = seg_to_chapter.get(entry.source_file, 0)
                    slides_payload.append(
                        {
                            "id": s_id,
                            "index": idx,
                            "heading": slide_heading(entry.markdown),
                            "chapter_index": ch_idx,
                            "notes": extract_speaker_notes(entry.markdown),
                            "files": {
                                slot: theme_files[slot][idx - 1]
                                for slot, _, _, _ in dual_variants
                            },
                        }
                    )

                manifest_payload: dict[str, Any] = {
                    "schema_version": SLIDECAST_SCHEMA_VERSION,
                    "id": out_stem,
                    "lang": cfg.lang,
                    "mode": "deck",
                    "engine": cfg.engine,
                    "slide_format": "webp",
                    "aspect_ratio": cfg.aspect_ratio,
                    "width": width,
                    "height": height,
                    "themes": [slot for slot, _, _, _ in dual_variants],
                    "title": cfg.title,
                    "subtitle": cfg.subtitle,
                    "author": cfg.author,
                    "date": cfg.date,
                    "slides": slides_payload,
                    "chapters": chapters,
                }
                if cfg.master:
                    manifest_payload["master"] = cfg.master

                (staging_dir / "slidecast.json").write_text(
                    json.dumps(manifest_payload, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
                atomic_replace_dir(staging_dir, out_path)
                print(
                    f"[ok] Built SLIDECAST ({len(slides_payload)} slide(s), "
                    f"{width}x{height}): {out_path.relative_to(repo_root)}"
                )
            finally:
                if staging_dir.exists():
                    shutil.rmtree(staging_dir)

            formats_state[fmt] = {
                "inputs_hash": format_hashes[fmt],
                "path": str(out_path.relative_to(repo_root)),
            }
            continue

        tmp_out = out_path.with_name(f".{out_path.name}.tmp")
        try:
            if fmt == "html":
                raw_html = doc_cache / f"build-{variant or 'default'}.raw.html"
                run_marp(
                    deck_md,
                    output=raw_html,
                    fmt="html",
                    theme_css=theme_css,
                    allow_html=allow_html,
                )
                inlined_html, count = inline_html_assets(
                    raw_html.read_text(encoding="utf-8"),
                    raw_html.parent,
                    allowed_roots=allowed_roots,
                )
                tmp_out.write_text(inlined_html, encoding="utf-8")
                os.replace(tmp_out, out_path)
                print(
                    f"[ok] Built standalone HTML ({count} inlined asset(s)): "
                    f"{out_path.relative_to(repo_root)}"
                )
            else:
                run_marp(
                    deck_md,
                    output=tmp_out,
                    fmt=fmt,
                    theme_css=theme_css,
                    allow_html=allow_html,
                )
                os.replace(tmp_out, out_path)
                print(f"[ok] Built {fmt.upper()}: {out_path.relative_to(repo_root)}")
        finally:
            if tmp_out.exists():
                tmp_out.unlink()

        formats_state[fmt] = {
            "inputs_hash": format_hashes[fmt],
            "path": str(out_path.relative_to(repo_root)),
        }

    state_data["runner_version"] = RUNNER_VERSION
    state_file.write_text(json.dumps(state_data, indent=2) + "\n", encoding="utf-8")
    return 0


def action_watch(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    *,
    variant: str | None,
    port: int,
) -> int:
    theme_name, theme_css = resolve_theme_css(cfg, repo_root)
    doc_cache = cache_dir / cfg.doc_name
    watch_dir = doc_cache / "watch"
    watch_dir.mkdir(parents=True, exist_ok=True)
    deck_md = watch_dir / "index.md"

    def restitch() -> None:
        fresh_cfg = parse_manifest(cfg.manifest_path)
        t_name, _ = resolve_theme_css(fresh_cfg, repo_root)
        st = stitch_deck(fresh_cfg, repo_root, cache_dir, t_name, variant=variant)
        staged_md = stage_watch_assets(st.markdown, watch_dir, st.referenced_assets)
        deck_md.write_text(staged_md, encoding="utf-8")

    restitch()

    marp_bin = shutil.which("marp")
    if not marp_bin:
        raise RuntimeError("'marp' CLI not found in PATH")

    cmd = [
        marp_bin,
        "-s",
        "-w",
        str(watch_dir),
        "--allow-local-files",
    ]
    if cfg.marp.get("html", True):
        cmd.append("--html")
    if theme_css:
        cmd.extend(["--theme-set", str(theme_css)])

    env = dict(os.environ)
    env["PORT"] = str(port)
    print(f"[watch] Serving {cfg.doc_name} at http://127.0.0.1:{port}/ (Ctrl+C to stop)")

    proc = subprocess.Popen(cmd, env=env)

    def snapshot_mtimes() -> dict[Path, float]:
        snap: dict[Path, float] = {}
        for p in cfg.src_dir.rglob("*"):
            if p.is_file():
                snap[p] = p.stat().st_mtime
        if theme_css and theme_css.is_file():
            snap[theme_css] = theme_css.stat().st_mtime
        return snap

    last_mtimes = snapshot_mtimes()
    try:
        while proc.poll() is None:
            time.sleep(0.8)
            cur = snapshot_mtimes()
            if cur != last_mtimes:
                last_mtimes = cur
                try:
                    restitch()
                    print("[watch] Re-stitched deck after source change.")
                except (OSError, ValueError, RuntimeError, tomllib.TOMLDecodeError) as exc:
                    print(f"[watch] Re-stitch error: {exc}", file=sys.stderr)
    except KeyboardInterrupt:
        proc.terminate()
        proc.wait(timeout=5)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Marp presentation engine runner.")
    parser.add_argument("--manifest", required=True, help="Path to Presentation.toml")
    parser.add_argument("--repo-root", default="/workspace/repo", help="Repository root path")
    parser.add_argument("--cache-dir", default="/workspace/repo/.cache/presentation", help="Cache dir")
    parser.add_argument("--output-dir", default="/workspace/repo/docs/presentations", help="Output dir")
    parser.add_argument("--slidecast-dir", default=None, help="Slidecast bundle output dir (default: <repo-root>/output/slidecasts)")
    parser.add_argument("--action", required=True, choices=["check", "preview", "build", "watch"])
    parser.add_argument("--variant", default=None, help="Optional variant name")
    parser.add_argument("--segment", default=None, help="Optional single segment filename")
    parser.add_argument("--formats", default=None, help="Comma-separated formats override (pdf,html,pptx,slidecast)")
    parser.add_argument("--theme", default="default", choices=["default", "light", "dark", "all"], help="Theme selection for check/preview")
    parser.add_argument("--force", action="store_true", help="Force rebuild even when inputs hash matches")
    parser.add_argument("--static-only", action="store_true", help="Skip headless browser checks")
    parser.add_argument("--strict", action="store_true", help="Fail check on warnings as well")
    parser.add_argument("--port", type=int, default=8080, help="Port for watch server")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve()
    cache_dir = Path(args.cache_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    manifest_path = Path(args.manifest).resolve()

    try:
        cfg = parse_manifest(manifest_path)
        if args.action == "check":
            return action_check(
                cfg,
                repo_root,
                cache_dir,
                variant=args.variant,
                only_segment=args.segment,
                static_only=args.static_only,
                strict=args.strict,
                theme_selector=args.theme,
            )
        if args.action == "preview":
            return action_preview(
                cfg,
                repo_root,
                cache_dir,
                variant=args.variant,
                only_segment=args.segment,
                theme_selector=args.theme,
            )
        if args.action == "build":
            fmts = [f.strip() for f in args.formats.split(",") if f.strip()] if args.formats else None
            sc_dir = Path(args.slidecast_dir).resolve() if args.slidecast_dir else None
            return action_build(
                cfg,
                repo_root,
                cache_dir,
                output_dir,
                variant=args.variant,
                formats_override=fmts,
                force=args.force,
                slidecast_dir=sc_dir,
            )
        if args.action == "watch":
            return action_watch(
                cfg,
                repo_root,
                cache_dir,
                variant=args.variant,
                port=args.port,
            )
    except (OSError, ValueError, RuntimeError, tomllib.TOMLDecodeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
