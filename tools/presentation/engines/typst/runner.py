#!/usr/bin/env python3
"""Typst pure-vector SVG presentation engine runner (executes inside Docker or on host for --static-only/tests)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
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
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from deck_structure import (  # pylint: disable=wrong-import-position
    FENCE_OPEN_RE,
    atomic_replace_dir,
    extract_speaker_notes,
    extract_typst_speaker_notes,
    is_within_roots,
    slide_id_for_parts,
    split_slides,
    split_typst_slides,
    strip_yaml_frontmatter,
)
from md_to_typst import (  # pylint: disable=wrong-import-position
    escape_typst_string,
    translate_slide_markdown,
)
from md_to_html import (  # pylint: disable=wrong-import-position
    render_html_slide,
    render_section_html_slide,
    render_title_html_slide,
)

RUNNER_VERSION = "1.0.0"
SLIDECAST_SCHEMA_VERSION = 1
TYPST_TIMEOUT_SECS = 120
MMDC_TIMEOUT_SECS = 120
SVGO_TIMEOUT_SECS = 60
BUILTIN_THEMES_DIR = SCRIPT_DIR / "themes"

SUPPORTED_FORMATS = {"slidecast"}
DARK_THEMES = {"technical-dark", "dark"}
DEFAULT_LIGHT_THEME = "clean-light"
DEFAULT_DARK_THEME = "technical-dark"
ALLOWED_VECTOR_EXTS = {".svg"}

MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_IMG_SRC_RE = re.compile(r"(<img\b[^>]*?\bsrc=)(['\"])([^'\"]+)\2", re.IGNORECASE)
TYPST_IMAGE_RE = re.compile(r"(#?image\(\s*)(['\"])([^'\"]+)\2")
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
BULLET_RE = re.compile(r"^\s*(?:[-*+]|\d+\.)\s+")
HEADING_MD_RE = re.compile(r"^\s*#{1,3}\s+(.+?)\s*$")
HEADING_TYP_RE = re.compile(r"^\s*={1,3}\s+(.+?)\s*$")
SVG_VIEWBOX_RE = re.compile(
    r'\bviewBox\s*=\s*["\']\s*[-+]?\d+(?:\.\d+)?[\s,]+[-+]?\d+(?:\.\d+)?[\s,]+'
    r'([-+]?\d+(?:\.\d+)?)[\s,]+([-+]?\d+(?:\.\d+)?)\s*["\']',
    re.IGNORECASE,
)
PAGE_NUM_RE = re.compile(r"(\d+)$")
EMBEDDED_RASTER_RE = re.compile(r"data:image/(?!svg\+xml\b)", re.IGNORECASE)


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
    engine: str = "typst"
    theme: str = DEFAULT_LIGHT_THEME
    themes: dict[str, str] = field(
        default_factory=lambda: {"light": DEFAULT_LIGHT_THEME, "dark": DEFAULT_DARK_THEME}
    )
    aspect_ratio: str = "16:9"
    formats: list[str] = field(default_factory=lambda: ["slidecast"])
    paginate: bool = True
    footer: str = ""
    header: str = ""
    title_slide: bool = True
    section_slides: bool = False
    mermaid: dict[str, Any] = field(default_factory=dict)
    typst: dict[str, Any] = field(default_factory=dict)
    lint: LintConfig = field(default_factory=LintConfig)
    segments: list[SegmentSpec] = field(default_factory=list)
    variants: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass
class SlideEntry:
    global_index: int
    source_file: str
    local_slide: int
    raw_source: str
    typst_body: str
    slide_class: str = ""
    is_auto: bool = False
    is_native_typst: bool = False


@dataclass
class StitchResult:
    typst_source: str
    slides: list[SlideEntry]
    referenced_assets: set[Path]
    asset_errors: list[tuple[str, str]]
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
        formats = [str(pres.get("format", "slidecast")).lower()]
    elif isinstance(raw_formats, list) and raw_formats:
        formats = [str(f).lower() for f in raw_formats]
    else:
        raise ValueError("presentation.formats must be a non-empty list of strings")

    for fmt in formats:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Typst engine supports pure-vector SVG slidecast only; unsupported format '{fmt}' "
                f"in {manifest_path}. Use engine = 'marp' for pdf/html/pptx."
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
    typst_opts = dict(engine_tbl.get("typst") or raw.get("typst") or {})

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
        engine=str(pres.get("engine") or "typst").lower(),
        theme=str(pres.get("theme") or DEFAULT_LIGHT_THEME),
        themes=themes_map,
        aspect_ratio=str(pres.get("aspect_ratio") or "16:9"),
        formats=formats,
        paginate=bool(pres.get("paginate", True)),
        footer=str(pres.get("footer") or ""),
        header=str(pres.get("header") or ""),
        title_slide=bool(pres.get("title_slide", True)),
        section_slides=bool(pres.get("section_slides", False)),
        mermaid=dict(raw.get("mermaid") or {}),
        typst=typst_opts,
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
        selected = [by_file.get(str(f), SegmentSpec(file=str(f))) for f in v_files]
        return selected, cfg.title_slide

    active = [seg for seg in cfg.segments if seg.enabled]
    if not active:
        raise ValueError("No enabled segments found in Presentation.toml")
    return active, cfg.title_slide


def resolve_theme_typ(
    cfg: PresentationConfig,
    repo_root: Path,
    theme_spec: str | None = None,
) -> tuple[str, Path]:
    """Resolve Typst theme name and .typ file path with strict containment inside repo_root or built-in themes."""
    theme = (theme_spec if theme_spec is not None else cfg.theme).strip()
    if theme.endswith(".typ") or "/" in theme:
        candidate = (cfg.src_dir / theme).resolve()
        if not candidate.is_file():
            candidate = (repo_root / theme).resolve()
        if not candidate.is_file():
            raise ValueError(f"Custom Typst theme not found: {theme}")
        if not is_within_roots(candidate, [repo_root]):
            raise ValueError(f"Custom Typst theme escapes repository root: {theme}")
        return candidate.stem, candidate

    project_theme = (repo_root / "docs" / "presentations" / "themes" / f"{theme}.typ").resolve()
    if project_theme.is_file() and is_within_roots(project_theme, [repo_root]):
        return theme, project_theme

    builtin_theme = (BUILTIN_THEMES_DIR / f"{theme}.typ").resolve()
    if builtin_theme.is_file():
        return theme, builtin_theme

    raise ValueError(
        f"Typst theme '{theme}' not found in project themes or built-in themes "
        f"(available built-ins: clean-light, technical-dark)"
    )


def resolve_theme_variants(
    cfg: PresentationConfig,
    repo_root: Path,
    selector: str = "default",
) -> list[tuple[str, str, Path, bool]]:
    """Return ordered list of (slot, theme_name, theme_typ_path, is_dark) variants."""
    sel = selector.strip().lower()
    if sel == "default":
        sel = "all"

    if sel == "all":
        l_name, l_typ = resolve_theme_typ(cfg, repo_root, cfg.themes["light"])
        d_name, d_typ = resolve_theme_typ(cfg, repo_root, cfg.themes["dark"])
        return [
            ("light", l_name, l_typ, False),
            ("dark", d_name, d_typ, True),
        ]
    if sel == "light":
        l_name, l_typ = resolve_theme_typ(cfg, repo_root, cfg.themes["light"])
        return [("light", l_name, l_typ, False)]
    if sel == "dark":
        d_name, d_typ = resolve_theme_typ(cfg, repo_root, cfg.themes["dark"])
        return [("dark", d_name, d_typ, True)]

    raise ValueError(
        f"Unsupported theme selector '{selector}' (expected: default, light, dark, all)"
    )


def build_mermaid_config(
    cfg: PresentationConfig,
    theme_name: str,
    *,
    is_dark: bool | None = None,
) -> dict[str, Any]:
    """Build deterministic Mermaid config matching light or dark presentation theme."""
    req_theme = str(cfg.mermaid.get("theme") or "auto").lower()
    effective_dark = (
        is_dark if is_dark is not None else (theme_name in DARK_THEMES)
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
        "htmlLabels": False,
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
    """Render a Mermaid diagram to a content-addressed cached SVG with bounded timeout."""
    if dry_run:
        return None

    mermaid_cache = cache_dir / "mermaid"
    mermaid_cache.mkdir(parents=True, exist_ok=True)

    payload = json.dumps(
        {
            "version": "1.1.0",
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
        try:
            res = subprocess.run(
                cmd, text=True, capture_output=True, timeout=MMDC_TIMEOUT_SECS
            )
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"Mermaid rendering timed out after {MMDC_TIMEOUT_SECS}s"
            ) from exc
        if res.returncode != 0 or not out_file.is_file():
            raise RuntimeError(
                f"Mermaid rendering failed (exit {res.returncode}):\n{res.stderr or res.stdout}"
            )
        tmp_target = svg_path.with_suffix(".svg.tmp")
        shutil.copyfile(out_file, tmp_target)
        os.replace(tmp_target, svg_path)

    return svg_path


def _typst_root_rel(path: Path, repo_root: Path) -> str:
    """Return a Typst root-relative `/path/to/file` string strictly inside repo_root."""
    rel = path.resolve().relative_to(repo_root.resolve())
    return "/" + rel.as_posix()


def resolve_vector_asset(
    raw_path: str,
    src_dir: Path,
    repo_root: Path,
    cache_dir: Path,
) -> tuple[Path | None, str | None]:
    """Resolve an image asset path and enforce repo containment and strict .svg-only invariant."""
    cleaned = unquote(raw_path.strip())
    low = cleaned.lower()
    if low.startswith("data:image/"):
        return None, (
            "Typst engine supports pure vector presentations only (no embedded data:image/ rasters); "
            "use engine = 'marp' for raster images"
        )
    if low.startswith(("http://", "https://")):
        return None, (
            f"remote image URL '{raw_path}' is not allowed in pure-vector Typst decks; "
            "store local SVG assets or use engine = 'marp'"
        )

    if cleaned.startswith("file://"):
        resolved = Path(unquote(urlparse(cleaned).path)).resolve()
    elif cleaned.startswith("/"):
        candidate = (repo_root / cleaned.lstrip("/")).resolve()
        resolved = candidate if candidate.exists() else Path(cleaned).resolve()
    else:
        p = Path(cleaned)
        candidate = (src_dir / p).resolve()
        if candidate.exists():
            resolved = candidate
        else:
            repo_candidate = (repo_root / p).resolve()
            resolved = repo_candidate if repo_candidate.exists() else candidate

    allowed_roots = [repo_root.resolve(), cache_dir.resolve()]
    if not is_within_roots(resolved, allowed_roots):
        return None, f"asset path escapes repository root: '{raw_path}'"

    ext = resolved.suffix.lower()
    if ext not in ALLOWED_VECTOR_EXTS:
        return None, (
            f"raster/non-SVG image '{raw_path}' is not supported by the Typst engine "
            "(pure vector SVG + Mermaid only); use engine = 'marp' for raster images"
        )
    if not resolved.is_file():
        return None, f"missing SVG asset '{raw_path}'"
    return resolved, None


def preprocess_md_mermaid(
    slide_md: str,
    mermaid_cfg: dict[str, Any],
    repo_root: Path,
    cache_dir: Path,
    *,
    dry_run: bool = False,
) -> tuple[str, int]:
    """Replace fenced ```mermaid blocks with root-relative SVG image references."""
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
                else:
                    out.append(f"![diagram]({_typst_root_rel(svg_path, repo_root)})")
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


def rewrite_md_vector_assets(
    slide_md: str,
    src_dir: Path,
    repo_root: Path,
    cache_dir: Path,
    source_label: str,
    referenced_assets: set[Path],
    asset_errors: list[tuple[str, str]],
) -> str:
    """Validate and rewrite local image links in Markdown slides to root-relative `/...` SVG paths."""

    def repl_md(match: re.Match[str]) -> str:
        alt, raw_target = match.group(1), match.group(2)
        resolved, err = resolve_vector_asset(raw_target, src_dir, repo_root, cache_dir)
        if err or resolved is None:
            asset_errors.append((source_label, err or raw_target))
            return match.group(0)
        referenced_assets.add(resolved)
        return f"![{alt}]({_typst_root_rel(resolved, repo_root)})"

    def repl_html(match: re.Match[str]) -> str:
        prefix, quote, raw_target = match.group(1), match.group(2), match.group(3)
        resolved, err = resolve_vector_asset(raw_target, src_dir, repo_root, cache_dir)
        if err or resolved is None:
            asset_errors.append((source_label, err or raw_target))
            return match.group(0)
        referenced_assets.add(resolved)
        return f"{prefix}{quote}{_typst_root_rel(resolved, repo_root)}{quote}"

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
            st = line.strip()
            if st and set(st) == {fence_char} and len(st) >= fence_len:
                in_fence = False
                fence_char = ""
                fence_len = 0
            out.append(line)
    return "\n".join(out)


def rewrite_typst_vector_assets(
    slide_typ: str,
    src_dir: Path,
    repo_root: Path,
    cache_dir: Path,
    source_label: str,
    referenced_assets: set[Path],
    asset_errors: list[tuple[str, str]],
) -> str:
    """Validate and rewrite #image("...") calls in native .typ slides (outside raw blocks)."""

    def repl_img(match: re.Match[str]) -> str:
        prefix, quote, raw_target = match.group(1), match.group(2), match.group(3)
        resolved, err = resolve_vector_asset(raw_target, src_dir, repo_root, cache_dir)
        if err or resolved is None:
            asset_errors.append((source_label, err or raw_target))
            return match.group(0)
        referenced_assets.add(resolved)
        return f"{prefix}{quote}{_typst_root_rel(resolved, repo_root)}{quote}"

    lines = slide_typ.splitlines()
    out: list[str] = []
    in_fence = False
    fence_len = 0
    for line in lines:
        if not in_fence:
            m = FENCE_OPEN_RE.match(line)
            if m and m.group(2).startswith("`"):
                in_fence = True
                fence_len = len(m.group(2))
                out.append(line)
                continue
            out.append(TYPST_IMAGE_RE.sub(repl_img, line))
        else:
            st = line.strip()
            if st and set(st) == {"`"} and len(st) >= fence_len:
                in_fence = False
                fence_len = 0
            out.append(line)
    return "\n".join(out)


def find_unused_assets(cfg: PresentationConfig, referenced_assets: set[Path]) -> list[Path]:
    assets_dir = cfg.src_dir / "assets"
    if not assets_dir.is_dir():
        return []
    ref_resolved = {p.resolve() for p in referenced_assets}
    unused: list[Path] = []
    for p in sorted(assets_dir.rglob("*")):
        if p.is_file() and p.name != ".gitkeep" and p.resolve() not in ref_resolved:
            unused.append(p)
    return unused


def lint_slide_density(entry: SlideEntry, cfg: LintConfig) -> list[str]:
    if entry.is_auto:
        return []
    visible = HTML_COMMENT_RE.sub("", entry.raw_source)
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
            st = line.strip()
            if st and set(st) == {fence_char} and len(st) >= fence_len:
                in_fence = False
                max_code_block = max(max_code_block, cur_code_lines)
                cur_code_lines = 0
            else:
                cur_code_lines += 1

    words = re.findall(r"[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9'_-]*", " ".join(prose_parts))
    warns: list[str] = []
    if len(words) > cfg.max_words:
        warns.append(f"dense slide: {len(words)} words (budget <= {cfg.max_words})")
    if bullet_count > cfg.max_bullets:
        warns.append(f"too many bullets: {bullet_count} (budget <= {cfg.max_bullets})")
    if max_code_block > cfg.max_code_lines:
        warns.append(f"long code block: {max_code_block} lines (budget <= {cfg.max_code_lines})")
    return warns


def slide_heading(entry: SlideEntry) -> str:
    if entry.is_auto and entry.source_file == "Presentation.toml":
        return ""
    cleaned = HTML_COMMENT_RE.sub("", entry.raw_source)
    pat = HEADING_TYP_RE if entry.is_native_typst else HEADING_MD_RE
    for line in cleaned.splitlines():
        m = pat.match(line)
        if m:
            return m.group(1).strip()[:70]
    return ""


def stitch_deck(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    theme_name: str,
    theme_typ: Path,
    *,
    variant: str | None = None,
    only_segment: str | None = None,
    dry_run_mermaid: bool = False,
    is_dark: bool | None = None,
) -> StitchResult:
    selected_segments, include_title = resolve_active_segments(
        cfg, variant=variant, only_segment=only_segment
    )
    mermaid_cfg = build_mermaid_config(cfg, theme_name, is_dark=is_dark)

    slides: list[SlideEntry] = []
    referenced_assets: set[Path] = set()
    asset_errors: list[tuple[str, str]] = []
    warnings: list[str] = []
    total_mermaid = 0

    if include_title:
        v_spec = cfg.variants.get(variant, {}) if variant else {}
        t_title = str(v_spec.get("title") or cfg.title)
        t_sub = str(v_spec.get("subtitle") or cfg.subtitle)
        t_body = (
            f'#title_slide(title: "{escape_typst_string(t_title)}", '
            f'subtitle: "{escape_typst_string(t_sub)}", '
            f'author: "{escape_typst_string(cfg.author)}", '
            f'date: "{escape_typst_string(cfg.date)}")'
        )
        slides.append(
            SlideEntry(
                global_index=len(slides) + 1,
                source_file="Presentation.toml",
                local_slide=0,
                raw_source=f"# {t_title}",
                typst_body=t_body,
                slide_class="lead",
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
            s_body = (
                f'#section_slide(title: "{escape_typst_string(seg.title)}", '
                f'subtitle: "{escape_typst_string(seg.subtitle)}")'
            )
            slides.append(
                SlideEntry(
                    global_index=len(slides) + 1,
                    source_file=f"section:{seg.file}",
                    local_slide=0,
                    raw_source=f"# {seg.title}",
                    typst_body=s_body,
                    slide_class="section",
                    is_auto=True,
                )
            )

        raw_text = seg_path.read_text(encoding="utf-8")
        is_typ = seg_path.suffix.lower() == ".typ"

        if is_typ:
            raw_slides = split_typst_slides(raw_text)
            for local_idx, raw_slide in enumerate(raw_slides, start=1):
                label = f"{seg.file}#{local_idx}"
                with_assets = rewrite_typst_vector_assets(
                    raw_slide,
                    cfg.src_dir,
                    repo_root,
                    cache_dir,
                    label,
                    referenced_assets,
                    asset_errors,
                )
                slides.append(
                    SlideEntry(
                        global_index=len(slides) + 1,
                        source_file=seg.file,
                        local_slide=local_idx,
                        raw_source=raw_slide,
                        typst_body=with_assets,
                        slide_class="",
                        is_auto=False,
                        is_native_typst=True,
                    )
                )
        else:
            cleaned_text, had_fm = strip_yaml_frontmatter(raw_text)
            if had_fm:
                warnings.append(
                    f"{seg.file}: stripped leading YAML frontmatter (configure deck metadata in Presentation.toml)"
                )
            raw_slides = split_slides(cleaned_text)
            for local_idx, raw_slide in enumerate(raw_slides, start=1):
                label = f"{seg.file}#{local_idx}"
                with_mermaid, m_count = preprocess_md_mermaid(
                    raw_slide,
                    mermaid_cfg,
                    repo_root,
                    cache_dir,
                    dry_run=dry_run_mermaid,
                )
                total_mermaid += m_count
                with_assets = rewrite_md_vector_assets(
                    with_mermaid,
                    cfg.src_dir,
                    repo_root,
                    cache_dir,
                    label,
                    referenced_assets,
                    asset_errors,
                )
                typ_body, slide_cls = translate_slide_markdown(with_assets)
                slides.append(
                    SlideEntry(
                        global_index=len(slides) + 1,
                        source_file=seg.file,
                        local_slide=local_idx,
                        raw_source=with_assets,
                        typst_body=typ_body,
                        slide_class=slide_cls,
                        is_auto=False,
                        is_native_typst=False,
                    )
                )

    # Inline theme definitions directly so built-in themes work outside repo_root too
    theme_code = theme_typ.read_text(encoding="utf-8")
    setup_inline = (
        "#show: doc => setup_deck(\n"
        f'  aspect_ratio: "{escape_typst_string(cfg.aspect_ratio)}",\n'
        f'  footer_text: "{escape_typst_string(cfg.footer)}",\n'
        f'  header_text: "{escape_typst_string(cfg.header)}",\n'
        f'  paginate: {"true" if cfg.paginate else "false"},\n'
        "  doc,\n"
        ")\n"
    )

    slide_blocks: list[str] = []
    for idx, entry in enumerate(slides):
        s_id = slide_id_for_parts(entry.source_file, entry.local_slide)
        if idx > 0:
            slide_blocks.append("#pagebreak()")
        slide_blocks.append(
            f'#slide_frame(slide_id: "{escape_typst_string(s_id)}", '
            f'slide_class: "{escape_typst_string(entry.slide_class)}")[\n'
            f"{entry.typst_body}\n"
            "]"
        )
    slide_blocks.append('#context [#metadata((id: "__end__", page: here().page())) <slide-marker>]')

    typst_source = theme_code.rstrip() + "\n\n" + setup_inline + "\n" + "\n\n".join(slide_blocks) + "\n"
    return StitchResult(
        typst_source=typst_source,
        slides=slides,
        referenced_assets=referenced_assets,
        asset_errors=asset_errors,
        warnings=warnings,
        mermaid_count=total_mermaid,
    )


def sort_by_page_num(paths: list[Path]) -> list[Path]:
    """Sort rendered typst page outputs numerically by trailing page digits."""
    def key(p: Path) -> tuple[int, str]:
        m = PAGE_NUM_RE.search(p.stem)
        return (int(m.group(1)) if m else 0, p.name)
    return sorted(paths, key=key)


def svg_dimensions(svg_text: str) -> tuple[int, int]:
    """Extract integer (width, height) from root SVG viewBox attribute."""
    m = SVG_VIEWBOX_RE.search(svg_text[:2048])
    if not m:
        raise ValueError("Missing valid viewBox attribute in rendered SVG")
    return int(round(float(m.group(1)))), int(round(float(m.group(2))))


def run_typst_compile(
    deck_typ: Path,
    *,
    repo_root: Path,
    output_template: Path,
    fmt: str,
    ppi: int | None = None,
) -> None:
    typst_bin = shutil.which("typst")
    if not typst_bin:
        raise RuntimeError("'typst' CLI not found in PATH")
    cmd = [
        typst_bin,
        "compile",
        "--root",
        str(repo_root),
        "--format",
        fmt,
    ]
    if ppi is not None:
        cmd.extend(["--ppi", str(ppi)])
    cmd.extend([str(deck_typ), str(output_template)])
    try:
        res = subprocess.run(cmd, text=True, capture_output=True, timeout=TYPST_TIMEOUT_SECS)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"typst compile ({fmt}) timed out after {TYPST_TIMEOUT_SECS}s"
        ) from exc
    if res.returncode != 0:
        raise RuntimeError(
            f"typst compile ({fmt}, exit {res.returncode}) failed:\n{res.stderr or res.stdout}"
        )


def run_typst_overflow_query(deck_typ: Path, *, repo_root: Path) -> list[dict[str, Any]]:
    """Query `#context metadata((id: ..., page: here().page())) <slide-marker>` via typst query."""
    typst_bin = shutil.which("typst")
    if not typst_bin:
        raise RuntimeError("'typst' CLI not found in PATH")
    cmd = [
        typst_bin,
        "query",
        "--root",
        str(repo_root),
        "--field",
        "value",
        str(deck_typ),
        "<slide-marker>",
    ]
    try:
        res = subprocess.run(cmd, text=True, capture_output=True, timeout=TYPST_TIMEOUT_SECS)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(
            f"typst query timed out after {TYPST_TIMEOUT_SECS}s"
        ) from exc
    if res.returncode != 0:
        raise RuntimeError(
            f"typst query failed (exit {res.returncode}):\n{res.stderr or res.stdout}"
        )
    data = json.loads(res.stdout)
    if not isinstance(data, list):
        raise RuntimeError("typst query returned non-list JSON payload")
    return data


def detect_slide_overflows(
    markers: list[dict[str, Any]],
    slides: list[SlideEntry],
) -> list[str]:
    """Compute page spans from <slide-marker> records and return overflow error messages."""
    slide_markers = [m for m in markers if str(m.get("id") or "") != "__end__"]
    end_markers = [m for m in markers if str(m.get("id") or "") == "__end__"]
    if not slide_markers:
        return ["typst query returned zero slide markers"]

    final_page = int(end_markers[-1]["page"]) if end_markers else int(slide_markers[-1]["page"])
    overflows: list[str] = []
    if len(slide_markers) != len(slides):
        overflows.append(
            f"typst query returned {len(slide_markers)} slide marker(s) for {len(slides)} stitched slide(s)"
        )

    for idx, marker in enumerate(slide_markers):
        s_id = str(marker.get("id") or f"slide-{idx + 1}")
        start_page = int(marker["page"])
        if idx + 1 < len(slide_markers):
            next_start = int(slide_markers[idx + 1]["page"])
            page_span = next_start - start_page
        else:
            page_span = final_page - start_page + 1

        if page_span > 1:
            entry = slides[idx] if idx < len(slides) else None
            heading = slide_heading(entry) if entry else ""
            label = f"slide {idx + 1} ({s_id}{f' — {heading}' if heading else ''})"
            overflows.append(
                f"{label}: content overflowed onto {page_span} pages (+{page_span - 1} extra page(s))"
            )
    return overflows


def optimize_svg_with_svgo(src_svg: Path, dst_svg: Path, *, id_prefix: str) -> None:
    """Optimize SVG via SVGO v4 with deterministic prefixIds and verify zero embedded rasters."""
    svgo_bin = shutil.which("svgo")
    if not svgo_bin:
        raise RuntimeError("'svgo' CLI not found in PATH")
    dst_svg.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="svgo-") as tmp_str:
        cfg_file = Path(tmp_str) / "svgo.config.mjs"
        cfg_file.write_text(
            "export default {\n"
            "  plugins: [\n"
            '    { name: "preset-default", params: { overrides: { convertShapeToPath: false } } },\n'
            f'    {{ name: "prefixIds", params: {{ prefix: {json.dumps(id_prefix)}, delim: "-" }} }},\n'
            "  ],\n"
            "};\n",
            encoding="utf-8",
        )
        cmd = [svgo_bin, "--config", str(cfg_file), "-i", str(src_svg), "-o", str(dst_svg)]
        try:
            res = subprocess.run(cmd, text=True, capture_output=True, timeout=SVGO_TIMEOUT_SECS)
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError(
                f"svgo timed out after {SVGO_TIMEOUT_SECS}s for {src_svg.name}"
            ) from exc
        if res.returncode != 0 or not dst_svg.is_file():
            raise RuntimeError(
                f"svgo failed for {src_svg.name} (exit {res.returncode}):\n{res.stderr or res.stdout}"
            )

    svg_text = dst_svg.read_text(encoding="utf-8")
    if EMBEDDED_RASTER_RE.search(svg_text):
        raise RuntimeError(
            f"Generated SVG '{dst_svg.name}' contains embedded data:image/ raster payload; "
            "Typst engine supports pure vector presentations only (use engine = 'marp' for rasters)"
        )


def compute_inputs_hash(
    cfg: PresentationConfig,
    selected_segments: list[SegmentSpec],
    referenced_assets: set[Path],
    theme_typ_list: list[Path],
    *,
    repo_root: Path,
    variant: str | None,
) -> str:
    h = hashlib.sha256()
    h.update(f"runner=typst-{RUNNER_VERSION}\n".encode("utf-8"))
    h.update(f"schema=slidecast-v{SLIDECAST_SCHEMA_VERSION}\n".encode("utf-8"))
    h.update(f"variant={variant or ''}\n".encode("utf-8"))

    files_to_hash: list[Path] = [cfg.manifest_path]
    for seg in selected_segments:
        files_to_hash.append((cfg.src_dir / seg.file).resolve())
    for asset in sorted(referenced_assets):
        if asset.is_file():
            files_to_hash.append(asset.resolve())
    seen_themes: set[Path] = set()
    for t_path in theme_typ_list:
        rp = t_path.resolve()
        if rp.is_file() and rp not in seen_themes:
            seen_themes.add(rp)
            files_to_hash.append(rp)

    for fp in files_to_hash:
        try:
            label = fp.relative_to(repo_root.resolve()).as_posix()
        except ValueError:
            label = fp.as_posix()
        h.update(f"FILE:{label}\n".encode("utf-8"))
        h.update(fp.read_bytes())
        h.update(b"\n")
    return h.hexdigest()


def build_slidecast_chapters(
    selected_segments: list[SegmentSpec],
    slides: list[SlideEntry],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    seg_to_chapter = {seg.file: idx for idx, seg in enumerate(selected_segments, start=1)}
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

    for idx_t, (slot, theme_name, theme_typ, is_dark) in enumerate(theme_variants):
        prefix = f"[{slot}] " if multi_theme else ""
        stitch = stitch_deck(
            cfg,
            repo_root,
            cache_dir,
            theme_name,
            theme_typ,
            variant=variant,
            only_segment=only_segment,
            dry_run_mermaid=static_only,
            is_dark=is_dark,
        )
        slide_count = len(stitch.slides)
        mermaid_count = stitch.mermaid_count

        if idx_t == 0:
            warnings.extend(stitch.warnings)
            for src_label, reason in stitch.asset_errors:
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
            deck_typ = doc_cache / f"check-deck-{slot}.typ"
            deck_typ.write_text(stitch.typst_source, encoding="utf-8")
            markers = run_typst_overflow_query(deck_typ, repo_root=repo_root)
            for ov in detect_slide_overflows(markers, stitch.slides):
                errors.append(f"{prefix}{ov}")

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

    return 1 if (errors or (strict and warnings)) else 0


def _render_preview_dir(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    slides_dir: Path,
    deck_typ: Path,
    *,
    theme_name: str,
    theme_typ: Path,
    is_dark: bool,
    variant: str | None,
    only_segment: str | None,
) -> int:
    stitch = stitch_deck(
        cfg,
        repo_root,
        cache_dir,
        theme_name,
        theme_typ,
        variant=variant,
        only_segment=only_segment,
        is_dark=is_dark,
    )
    if stitch.asset_errors:
        for src_label, reason in stitch.asset_errors:
            print(f"[error] {src_label}: {reason}", file=sys.stderr)
        return 1

    if slides_dir.exists():
        shutil.rmtree(slides_dir)
    slides_dir.mkdir(parents=True, exist_ok=True)
    deck_typ.write_text(stitch.typst_source, encoding="utf-8")

    run_typst_compile(
        deck_typ,
        repo_root=repo_root,
        output_template=slides_dir / "slide.{0p}.png",
        fmt="png",
        ppi=120,
    )
    pngs = sort_by_page_num(list(slides_dir.glob("slide*.png")))
    manifest_slides: list[dict[str, Any]] = []
    print(f"[preview] Rendered {len(pngs)} slide image(s) to {slides_dir}:")
    for idx, png in enumerate(pngs, start=1):
        entry = stitch.slides[idx - 1] if idx <= len(stitch.slides) else None
        src = (
            f"{entry.source_file}#{entry.local_slide}"
            if entry and not entry.is_auto
            else (entry.source_file if entry else "?")
        )
        heading = slide_heading(entry) if entry else ""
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

    (slides_dir / "manifest.json").write_text(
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
        _slot, theme_name, theme_typ, is_dark = theme_variants[0]
        return _render_preview_dir(
            cfg,
            repo_root,
            cache_dir,
            doc_cache / f"slides{suffix}",
            doc_cache / f"preview{suffix}.typ",
            theme_name=theme_name,
            theme_typ=theme_typ,
            is_dark=is_dark,
            variant=variant,
            only_segment=only_segment,
        )

    rendered_dirs: dict[str, Path] = {}
    for slot, theme_name, theme_typ, is_dark in theme_variants:
        s_dir = doc_cache / f"slides-{slot}{suffix}"
        rc = _render_preview_dir(
            cfg,
            repo_root,
            cache_dir,
            s_dir,
            doc_cache / f"preview-{slot}{suffix}.typ",
            theme_name=theme_name,
            theme_typ=theme_typ,
            is_dark=is_dark,
            variant=variant,
            only_segment=only_segment,
        )
        if rc != 0:
            return rc
        rendered_dirs[slot] = s_dir

    primary_name, _ = resolve_theme_typ(cfg, repo_root, cfg.theme)
    primary_is_dark = primary_name in DARK_THEMES or cfg.theme.strip() == cfg.themes.get("dark")
    primary_slot = "dark" if primary_is_dark else "light"
    primary_src = rendered_dirs.get(primary_slot) or next(iter(rendered_dirs.values()))
    canonical_dir = doc_cache / f"slides{suffix}"
    staged = canonical_dir.with_name(f".{canonical_dir.name}.{os.getpid()}.tmp")
    if staged.exists():
        shutil.rmtree(staged)
    try:
        shutil.copytree(primary_src, staged)
        atomic_replace_dir(staged, canonical_dir)
    finally:
        if staged.exists():
            shutil.rmtree(staged)
    return 0


def action_build(
    cfg: PresentationConfig,
    repo_root: Path,
    cache_dir: Path,
    *,
    variant: str | None,
    formats_override: list[str] | None,
    force: bool,
    slidecast_dir: Path | None = None,
    slidecast_format: str = "auto",
) -> int:
    req_fmt = slidecast_format.strip().lower()
    if req_fmt not in {"auto", "svg", "html"}:
        raise ValueError(
            f"Unsupported --slidecast-format '{slidecast_format}' (expected 'auto', 'html', or 'svg')"
        )
    v_spec = cfg.variants.get(variant, {}) if variant else {}
    if formats_override:
        formats = [f.lower() for f in formats_override]
    elif isinstance(v_spec.get("formats"), list) and v_spec["formats"]:
        formats = [str(f).lower() for f in v_spec["formats"]]
    else:
        formats = list(cfg.formats)

    for fmt in formats:
        if fmt not in SUPPORTED_FORMATS:
            raise ValueError(
                f"Typst engine supports pure-vector SVG slidecast only; unsupported format '{fmt}'. "
                "Use engine = 'marp' for pdf/html/pptx."
            )

    effective_slidecast_dir = (slidecast_dir or (repo_root / "output" / "slidecasts")).resolve()
    if not is_within_roots(effective_slidecast_dir, [repo_root]):
        raise ValueError(
            f"Slidecast output directory escapes repository root: {effective_slidecast_dir}"
        )
    effective_slidecast_dir.mkdir(parents=True, exist_ok=True)

    doc_cache = cache_dir / cfg.doc_name
    doc_cache.mkdir(parents=True, exist_ok=True)

    dual_variants = resolve_theme_variants(cfg, repo_root, "all")
    selected_segments, _ = resolve_active_segments(cfg, variant=variant)
    has_native_typ = any(Path(seg.file).suffix.lower() == ".typ" for seg in selected_segments)
    sc_fmt = ("svg" if has_native_typ else "html") if req_fmt == "auto" else req_fmt

    # Dry-run stitch to gather referenced assets and validate before building
    dry_st = stitch_deck(
        cfg,
        repo_root,
        cache_dir,
        dual_variants[0][1],
        dual_variants[0][2],
        variant=variant,
        dry_run_mermaid=True,
        is_dark=dual_variants[0][3],
    )
    if dry_st.asset_errors:
        for src_label, reason in dry_st.asset_errors:
            print(f"[error] {src_label}: {reason}", file=sys.stderr)
        return 1

    out_stem = f"{cfg.doc_name}-{variant}" if variant else cfg.doc_name
    out_path = effective_slidecast_dir / out_stem
    inputs_hash = compute_inputs_hash(
        cfg,
        selected_segments,
        dry_st.referenced_assets,
        [v[2] for v in dual_variants],
        repo_root=repo_root,
        variant=variant,
    ) + f"-{sc_fmt}"

    state_file = doc_cache / f"build-state-{variant or 'default'}-{sc_fmt}.json"
    state_data: dict[str, Any] = {"runner_version": f"typst-{RUNNER_VERSION}", "formats": {}}
    if state_file.is_file():
        try:
            loaded = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("formats"), dict):
                state_data = loaded
        except (OSError, json.JSONDecodeError):
            pass

    formats_state: dict[str, Any] = state_data.setdefault("formats", {})
    prev_entry = formats_state.get("slidecast") or {}
    if not force and prev_entry.get("inputs_hash") == inputs_hash and (out_path / "slidecast.json").is_file():
        print(f"[up-to-date] {cfg.doc_name}: inputs unchanged ({out_path.relative_to(repo_root)})")
        return 0

    staging_dir = out_path.with_name(f".{out_path.name}.{os.getpid()}.tmp")
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    try:
        ref_slides: list[SlideEntry] = []
        width = 0
        height = 0
        theme_files: dict[str, list[str]] = {}

        for slot, t_name, t_typ, is_dark in dual_variants:
            t_stitch = stitch_deck(
                cfg,
                repo_root,
                cache_dir,
                t_name,
                t_typ,
                variant=variant,
                is_dark=is_dark,
            )
            if t_stitch.asset_errors:
                for src_label, reason in t_stitch.asset_errors:
                    print(f"[error] {src_label}: {reason}", file=sys.stderr)
                return 1
            if not ref_slides:
                ref_slides = t_stitch.slides

            if sc_fmt == "html":
                width = 960
                height = 720 if cfg.aspect_ratio == "4:3" else 540
                rel_list = []
                with tempfile.TemporaryDirectory(prefix=f"typst-html-svg-{slot}-") as tmp_str:
                    tmp_dir = Path(tmp_str)
                    for idx, entry in enumerate(t_stitch.slides, start=1):
                        if entry.is_native_typst:
                            raise RuntimeError(
                                f"Segment '{entry.source_file}' is native .typ; "
                                "--slidecast-format html requires Markdown (.md) segments"
                            )
                        diag_counter = [0]

                        def resolve_inline_svg(src: str) -> str:
                            cleaned = src.lstrip("/")
                            cand = (repo_root / cleaned).resolve()
                            if not is_within_roots(cand, [repo_root, cache_dir]) or not cand.is_file():
                                return ""
                            diag_counter[0] += 1
                            opt_dst = tmp_dir / f"s{idx:02d}-d{diag_counter[0]}.svg"
                            optimize_svg_with_svgo(
                                cand,
                                opt_dst,
                                id_prefix=f"s{idx:02d}-{slot[0]}-d{diag_counter[0]}",
                            )
                            return opt_dst.read_text(encoding="utf-8").strip()

                        if entry.source_file == "Presentation.toml":
                            html_frag = render_title_html_slide(
                                title=cfg.title,
                                subtitle=cfg.subtitle,
                                author=cfg.author,
                                date=cfg.date,
                                theme_slot=slot,
                                slide_index=idx,
                                footer_text=cfg.footer,
                                paginate=cfg.paginate,
                            )
                        elif entry.source_file.startswith("section:"):
                            sec_title = slide_heading(entry)
                            html_frag = render_section_html_slide(
                                title=sec_title,
                                theme_slot=slot,
                                slide_index=idx,
                                footer_text=cfg.footer,
                                paginate=cfg.paginate,
                            )
                        else:
                            html_frag = render_html_slide(
                                entry.raw_source,
                                theme_slot=slot,
                                slide_index=idx,
                                footer_text=cfg.footer,
                                header_text=cfg.header,
                                paginate=cfg.paginate,
                                svg_resolver=resolve_inline_svg,
                            )
                        rel_html = f"slides/{slot}/{idx:02d}.html"
                        dst_html = staging_dir / rel_html
                        dst_html.parent.mkdir(parents=True, exist_ok=True)
                        dst_html.write_text(html_frag, encoding="utf-8")
                        rel_list.append(rel_html)
                theme_files[slot] = rel_list
                continue

            deck_typ = doc_cache / f"build-{slot}-{variant or 'default'}.typ"
            deck_typ.write_text(t_stitch.typst_source, encoding="utf-8")

            with tempfile.TemporaryDirectory(prefix=f"typst-svg-{slot}-") as tmp_str:
                tmp_dir = Path(tmp_str)
                run_typst_compile(
                    deck_typ,
                    repo_root=repo_root,
                    output_template=tmp_dir / "slide-{0p}.svg",
                    fmt="svg",
                )
                svgs = sort_by_page_num(list(tmp_dir.glob("slide-*.svg")))
                if len(svgs) != len(t_stitch.slides):
                    raise RuntimeError(
                        f"Typst '{slot}' SVG page count ({len(svgs)}) does not match "
                        f"stitched slide count ({len(t_stitch.slides)}); run 'check' to locate overflow"
                    )
                rel_list: list[str] = []
                for idx, raw_svg in enumerate(svgs, start=1):
                    rel_svg = f"slides/{slot}/{idx:02d}.svg"
                    dst_svg = staging_dir / rel_svg
                    optimize_svg_with_svgo(raw_svg, dst_svg, id_prefix=f"s{idx:02d}")
                    if width == 0 and height == 0:
                        width, height = svg_dimensions(dst_svg.read_text(encoding="utf-8"))
                    rel_list.append(rel_svg)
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
            notes = (
                extract_typst_speaker_notes(entry.raw_source)
                if entry.is_native_typst
                else extract_speaker_notes(entry.raw_source)
            )
            slides_payload.append(
                {
                    "id": s_id,
                    "index": idx,
                    "heading": cfg.title if s_id == "title" else slide_heading(entry),
                    "chapter_index": ch_idx,
                    "notes": notes,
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
            "engine": "typst",
            "slide_format": sc_fmt,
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
            f"[ok] Built SLIDECAST {sc_fmt.upper()} ({len(slides_payload)} slide(s), "
            f"{width}x{height}): {out_path.relative_to(repo_root)}"
        )
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)

    formats_state["slidecast"] = {
        "inputs_hash": inputs_hash,
        "path": str(out_path.relative_to(repo_root)),
    }
    state_data["runner_version"] = f"typst-{RUNNER_VERSION}"
    state_file.write_text(json.dumps(state_data, indent=2) + "\n", encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Typst pure-vector SVG presentation engine runner.")
    parser.add_argument("--manifest", required=True, help="Path to Presentation.toml")
    parser.add_argument("--repo-root", default="/workspace/repo", help="Repository root path")
    parser.add_argument("--cache-dir", default="/workspace/repo/.cache/presentation", help="Cache dir")
    parser.add_argument("--output-dir", default="/workspace/repo/docs/presentations", help="Output dir")
    parser.add_argument("--slidecast-dir", default=None, help="Slidecast bundle output dir")
    parser.add_argument("--action", required=True, choices=["check", "preview", "build", "watch"])
    parser.add_argument("--variant", default=None, help="Optional variant name")
    parser.add_argument("--segment", default=None, help="Optional single segment filename")
    parser.add_argument("--formats", default=None, help="Comma-separated formats override (slidecast)")
    parser.add_argument(
        "--slidecast-format",
        default="auto",
        choices=["auto", "html", "svg"],
        help="Slidecast payload format (default: auto -> html for Markdown decks, svg for native .typ)",
    )
    parser.add_argument("--theme", default="default", choices=["default", "light", "dark", "all"], help="Theme selection")
    parser.add_argument("--force", action="store_true", help="Force rebuild even when inputs hash matches")
    parser.add_argument("--static-only", action="store_true", help="Skip Typst CLI execution")
    parser.add_argument("--strict", action="store_true", help="Fail check on warnings as well")
    parser.add_argument("--port", type=int, default=8080, help="Unused (watch unsupported)")
    args = parser.parse_args(argv)

    if args.action == "watch":
        print(
            "[error] 'watch' is not supported by the 'typst' engine "
            "(use 'preview' or 'build', or switch to engine = 'marp').",
            file=sys.stderr,
        )
        return 1

    repo_root = Path(args.repo_root).resolve()
    cache_dir = Path(args.cache_dir).resolve()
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
                variant=args.variant,
                formats_override=fmts,
                force=args.force,
                slidecast_dir=sc_dir,
                slidecast_format=args.slidecast_format,
            )
    except (OSError, ValueError, RuntimeError, tomllib.TOMLDecodeError) as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
