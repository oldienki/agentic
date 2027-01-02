#!/usr/bin/env python3
"""Host-side multi-language slidecast packer and standalone HTML viewer generator.

Merges 1-N built slidecast bundle directories (from `presentation.py build --formats slidecast`
or `deepdive.py build --formats slidecast`) into a single portable `slidecast-pack` v1 JSON
file (`<name>.slidecast.json`) plus an optional self-contained single-page HTML previewer
(`<name>.preview.html`) that works offline directly via `file://`.

Python 3.11+ standard library only; requires no Docker invocation.
"""

from __future__ import annotations

import base64
import copy
import hashlib
import json
import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deck_structure import is_within_roots

PACK_SCHEMA_VERSION = 1
SOURCE_SCHEMA_VERSION = 1
PACK_FORMAT = "slidecast-pack"
FLAT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
LANG_CODE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
EMBEDDED_RASTER_RE = re.compile(r"data:image/(?!svg\+xml\b)", re.IGNORECASE)
TRAILING_LANG_RE = re.compile(r"[-_](?:ru|en|es)$", re.IGNORECASE)
SIZE_WARN_BYTES = 3 * 1024 * 1024

VIEWER_TEMPLATE_PATH = Path(__file__).resolve().parent / "slidecast_viewer.html"
VIEWER_PLACEHOLDER = "<!--SLIDECAST_DATA_PLACEHOLDER-->"


@dataclass(frozen=True)
class PackResult:
    """Summary of a completed slidecast pack build."""

    pack_id: str
    pack_path: Path
    viewer_path: Path | None
    slide_format: str
    default_lang: str
    langs: tuple[str, ...]
    slide_count: int
    copied_assets: tuple[str, ...]
    warnings: tuple[str, ...]


def validate_pack_id(pack_id: str) -> str:
    """Validate a flat slidecast pack identifier (no path separators or traversal)."""
    cleaned = pack_id.strip()
    if (
        not cleaned
        or "/" in cleaned
        or "\\" in cleaned
        or ".." in cleaned
        or not FLAT_NAME_RE.match(cleaned)
    ):
        raise ValueError(
            f"Invalid pack name '{pack_id}': must match {FLAT_NAME_RE.pattern} "
            "with no path separators or '..'"
        )
    return cleaned


def derive_pack_id(targets: list[str], first_bundle_id: str) -> str:
    """Derive a sensible default pack identifier from target list and first bundle id."""
    candidate = first_bundle_id.strip()
    if len(targets) > 1:
        stripped = TRAILING_LANG_RE.sub("", candidate)
        if stripped:
            candidate = stripped
    return validate_pack_id(candidate)


def resolve_pack_id(bundle_dirs: list[Path], pack_id: str | None = None) -> str:
    """Resolve and validate the pack identifier from an explicit name or input bundle manifests."""
    if pack_id is not None:
        return validate_pack_id(pack_id)
    if not bundle_dirs:
        raise ValueError("Provide at least one slidecast bundle directory to pack")
    first_dir = bundle_dirs[0].resolve()
    manifest = _load_bundle_manifest(first_dir)
    first_id = str(manifest.get("id") or first_dir.name).strip()
    return derive_pack_id([str(p) for p in bundle_dirs], first_id)


def sha256_file(path: Path) -> str:
    """Return lowercase hex SHA-256 digest of a file."""
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def atomic_write_text(path: Path, text: str) -> None:
    """Write UTF-8 text atomically via a temporary file in the destination directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.",
        suffix=".tmp",
        dir=str(path.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def atomic_copy_file(src: Path, dst: Path) -> None:
    """Copy a binary file atomically into dst."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{dst.name}.",
        suffix=".tmp",
        dir=str(dst.parent),
    )
    tmp_path = Path(tmp_name)
    try:
        with src.open("rb") as in_fh, os.fdopen(fd, "wb") as out_fh:
            shutil.copyfileobj(in_fh, out_fh)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, dst)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink()
        raise


def resolve_bundle_dir(
    target: str,
    *,
    project_root: Path,
    kind: str = "presentation",
) -> Path:
    """Resolve a target slug or directory path to a built slidecast bundle directory."""
    raw = target.strip()
    if not raw:
        raise ValueError("Empty slidecast bundle target")

    direct = Path(raw)
    if direct.is_dir():
        resolved = direct.resolve()
        if not (resolved / "slidecast.json").is_file():
            raise ValueError(f"Directory '{resolved}' does not contain slidecast.json")
        return resolved

    rel_direct = (project_root / raw).resolve()
    if rel_direct.is_dir() and (rel_direct / "slidecast.json").is_file():
        return rel_direct

    pres_candidate = (project_root / "output" / "slidecasts" / raw).resolve()
    dd_name = raw if raw.endswith(".slidecast") else f"{raw}.slidecast"
    dd_candidate = (project_root / "output" / "deepdives" / dd_name).resolve()

    candidates = (
        [dd_candidate, pres_candidate]
        if kind == "deepdive"
        else [pres_candidate, dd_candidate]
    )
    for cand in candidates:
        if cand.is_dir() and (cand / "slidecast.json").is_file():
            return cand

    searched = ", ".join(str(c) for c in candidates)
    raise ValueError(
        f"Slidecast bundle not found for '{target}' (expected slidecast.json in: {searched})"
    )


def _require_contained_file(bundle_dir: Path, rel_path: str, label: str) -> Path:
    if not isinstance(rel_path, str) or not rel_path.strip():
        raise ValueError(f"{bundle_dir.name}: missing {label} path")
    candidate = (bundle_dir / rel_path).resolve()
    if not is_within_roots(candidate, [bundle_dir]):
        raise ValueError(
            f"{bundle_dir.name}: {label} path escapes bundle directory: {rel_path}"
        )
    if not candidate.is_file():
        raise ValueError(
            f"{bundle_dir.name}: {label} file not found: {rel_path} ({candidate})"
        )
    return candidate


def _load_bundle_manifest(bundle_dir: Path) -> dict[str, Any]:
    manifest_path = bundle_dir / "slidecast.json"
    if not manifest_path.is_file():
        raise ValueError(f"Missing slidecast.json in bundle directory: {bundle_dir}")
    try:
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {manifest_path}: {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Manifest {manifest_path} must be a JSON object")
    if data.get("schema_version") != SOURCE_SCHEMA_VERSION:
        raise ValueError(
            f"{manifest_path}: unsupported schema_version={data.get('schema_version')!r} "
            f"(expected {SOURCE_SCHEMA_VERSION})"
        )
    slide_format = str(data.get("slide_format") or "").strip().lower()
    if slide_format not in {"svg", "webp", "html"}:
        raise ValueError(
            f"{manifest_path}: unsupported slide_format={slide_format!r} "
            "(expected 'svg', 'html', or 'webp')"
        )
    mode = str(data.get("mode") or "deck").strip().lower()
    if mode not in {"deck", "deepdive"}:
        raise ValueError(
            f"{manifest_path}: unsupported mode={mode!r} (expected 'deck' or 'deepdive')"
        )
    lang = str(data.get("lang") or "").strip()
    if not lang or not LANG_CODE_RE.match(lang):
        raise ValueError(
            f"{manifest_path}: invalid 'lang' value {lang!r} "
            f"(must match {LANG_CODE_RE.pattern})"
        )
    themes = data.get("themes")
    if not isinstance(themes, list) or not themes or not all(isinstance(t, str) and t.strip() for t in themes):
        raise ValueError(f"{manifest_path}: 'themes' must be a non-empty list of theme names")
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ValueError(f"{manifest_path}: 'slides' must be a non-empty list")
    return data


def escape_json_for_html(payload: dict[str, Any]) -> str:
    """Serialize JSON safely for embedding inside an HTML <script type="application/json"> tag."""
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return (
        raw.replace("&", "\\u0026")
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def default_viewer_path(pack_path: Path) -> Path:
    """Derive the sibling `.preview.html` path for a pack JSON output path."""
    name = pack_path.name
    if name.endswith(".slidecast.json"):
        base = name[: -len(".slidecast.json")]
    elif name.endswith(".json"):
        base = name[: -len(".json")]
    else:
        base = pack_path.stem
    return pack_path.with_name(f"{base}.preview.html")


def render_viewer_html(
    pack_payload: dict[str, Any],
    *,
    template_path: Path = VIEWER_TEMPLATE_PATH,
) -> str:
    """Render a standalone single-page HTML previewer with embedded slidecast-pack JSON."""
    if not template_path.is_file():
        raise ValueError(f"Slidecast viewer template not found: {template_path}")
    template = template_path.read_text(encoding="utf-8")
    if VIEWER_PLACEHOLDER not in template:
        raise ValueError(
            f"Slidecast viewer template '{template_path}' is missing placeholder {VIEWER_PLACEHOLDER}"
        )
    embedded = (
        '<script type="application/json" id="slidecast-data">'
        f"{escape_json_for_html(pack_payload)}"
        "</script>"
    )
    return template.replace(VIEWER_PLACEHOLDER, embedded, 1)


def _extract_pack_sidecars(pack_data: dict[str, Any]) -> set[str]:
    """Return relative sidecar asset filenames (audio and webp slides) referenced by a pack."""
    refs: set[str] = set()
    if not isinstance(pack_data, dict):
        return refs
    fmt = str(pack_data.get("slide_format") or "").strip().lower()
    themes = [str(t).strip() for t in (pack_data.get("themes") or ["light", "dark"])]
    langs = pack_data.get("langs")
    if not isinstance(langs, dict):
        return refs
    for entry in langs.values():
        if not isinstance(entry, dict):
            continue
        audio = entry.get("audio")
        if isinstance(audio, dict):
            rel = str(audio.get("file") or "").strip()
            if rel:
                refs.add(rel)
        if fmt == "webp":
            for slide in entry.get("slides") or []:
                if not isinstance(slide, dict):
                    continue
                for th in themes:
                    rel = str(slide.get(th) or "").strip()
                    if rel:
                        refs.add(rel)
    return refs


def _cleanup_stale_sidecars(
    out_path: Path,
    old_sidecars: set[str],
    new_sidecars: set[str],
) -> None:
    """Remove obsolete sidecar files from a replaced pack if unused by sibling packs."""
    out_dir = out_path.parent.resolve()
    sibling_refs: set[str] = set()
    for sibling in out_dir.glob("*.slidecast.json"):
        if sibling.resolve() == out_path.resolve():
            continue
        try:
            sibling_refs.update(
                _extract_pack_sidecars(json.loads(sibling.read_text(encoding="utf-8")))
            )
        except (OSError, json.JSONDecodeError):
            continue
    for rel in sorted(old_sidecars - new_sidecars - sibling_refs):
        cand = (out_dir / rel).resolve()
        if is_within_roots(cand, [out_dir]) and cand.is_file():
            try:
                cand.unlink()
            except OSError:
                pass


def _normalize_speakers(raw_speakers: Any, source_label: str) -> list[dict[str, str]]:
    if raw_speakers is None:
        return []
    if not isinstance(raw_speakers, list):
        raise ValueError(f"{source_label}: 'speakers' must be a list of objects")
    normalized: list[dict[str, str]] = []
    for idx, item in enumerate(raw_speakers):
        if not isinstance(item, dict):
            raise ValueError(f"{source_label}: speakers[{idx}] must be an object")
        name = item.get("name")
        role = item.get("role", "")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"{source_label}: speakers[{idx}].name must be a non-empty string")
        if role is not None and not isinstance(role, str):
            raise ValueError(f"{source_label}: speakers[{idx}].role must be a string")
        normalized.append({"name": name.strip(), "role": (role or "").strip()})
    return normalized


def pack_slidecast(
    bundle_dirs: list[Path],
    *,
    out_path: Path,
    pack_id: str | None = None,
    default_lang: str | None = None,
    write_viewer: bool = True,
    embed_audio: bool = False,
    viewer_path: Path | None = None,
    template_path: Path = VIEWER_TEMPLATE_PATH,
) -> PackResult:
    """Merge 1-N built slidecast bundle directories into a single slidecast-pack v1 JSON file."""
    if not bundle_dirs:
        raise ValueError("Provide at least one slidecast bundle directory to pack")

    resolved_dirs = [p.resolve() for p in bundle_dirs]
    manifests = [_load_bundle_manifest(d) for d in resolved_dirs]

    first_id = str(manifests[0].get("id") or resolved_dirs[0].name).strip()
    resolved_pack_id = (
        validate_pack_id(pack_id)
        if pack_id is not None
        else derive_pack_id([str(d) for d in resolved_dirs], first_id)
    )

    base_format = str(manifests[0]["slide_format"]).strip().lower()
    base_themes = [str(t).strip() for t in manifests[0]["themes"]]
    base_theme_set = set(base_themes)
    base_aspect = str(manifests[0].get("aspect_ratio") or "16:9").strip()
    base_width = int(manifests[0].get("width") or 0)
    base_height = int(manifests[0].get("height") or 0)
    base_slide_ids = [str(s.get("id") or "").strip() for s in manifests[0]["slides"]]
    if any(not sid for sid in base_slide_ids):
        raise ValueError(f"{resolved_dirs[0].name}: every slide must have a non-empty 'id'")
    if len(set(base_slide_ids)) != len(base_slide_ids):
        raise ValueError(f"{resolved_dirs[0].name}: duplicate slide IDs found in manifest")

    warnings: list[str] = []
    seen_langs_lower: set[str] = set()
    ordered_langs: list[str] = []
    langs_payload: dict[str, dict[str, Any]] = {}
    audio_sources_by_lang: dict[str, Path] = {}
    copied_assets: list[str] = []
    pending_copies: list[tuple[Path, Path, str]] = []
    out_dir = out_path.resolve().parent

    for bundle_dir, manifest in zip(resolved_dirs, manifests):
        lang = str(manifest["lang"]).strip()
        lang_key = lang.lower()
        if lang_key in seen_langs_lower:
            raise ValueError(
                f"Duplicate language '{lang}' across input bundles (duplicate in {bundle_dir.name})"
            )
        seen_langs_lower.add(lang_key)
        ordered_langs.append(lang)

        fmt = str(manifest["slide_format"]).strip().lower()
        if fmt != base_format:
            raise ValueError(
                f"Mixed slide_format across bundles: '{base_format}' vs '{fmt}' in {bundle_dir.name}"
            )

        themes = [str(t).strip() for t in manifest["themes"]]
        if set(themes) != base_theme_set:
            raise ValueError(
                f"Theme mismatch in {bundle_dir.name}: expected {sorted(base_theme_set)}, "
                f"got {sorted(set(themes))}"
            )

        aspect = str(manifest.get("aspect_ratio") or base_aspect).strip()
        width = int(manifest.get("width") or base_width)
        height = int(manifest.get("height") or base_height)
        if (aspect, width, height) != (base_aspect, base_width, base_height):
            warnings.append(
                f"{bundle_dir.name} ({lang}): dimensions {width}x{height} ({aspect}) "
                f"differ from base {base_width}x{base_height} ({base_aspect})"
            )

        slides = manifest["slides"]
        slide_ids = [str(s.get("id") or "").strip() for s in slides]
        if slide_ids != base_slide_ids:
            raise ValueError(
                f"Slide ID parity mismatch in {bundle_dir.name} ({lang}): "
                f"expected {base_slide_ids}, got {slide_ids}"
            )

        packed_slides: list[dict[str, Any]] = []
        for idx, slide in enumerate(slides, start=1):
            if not isinstance(slide, dict):
                raise ValueError(f"{bundle_dir.name}: slide #{idx} must be an object")
            files_map = slide.get("files")
            if not isinstance(files_map, dict):
                raise ValueError(f"{bundle_dir.name}: slide '{slide['id']}' missing 'files' object")

            packed_slide: dict[str, Any] = {
                "id": str(slide["id"]).strip(),
                "index": int(slide.get("index") or idx),
                "heading": str(slide.get("heading") or ""),
                "chapter_index": int(slide.get("chapter_index") or 0),
                "notes": str(slide.get("notes") or ""),
            }

            sha_map: dict[str, str] = {}
            for theme in base_themes:
                rel_slide_path = files_map.get(theme)
                slide_file = _require_contained_file(
                    bundle_dir,
                    rel_slide_path,
                    f"slide '{slide['id']}' ({theme})",
                )
                if base_format == "svg":
                    svg_text = slide_file.read_text(encoding="utf-8")
                    if EMBEDDED_RASTER_RE.search(svg_text):
                        raise ValueError(
                            f"{bundle_dir.name}: SVG slide '{slide['id']}' ({theme}) contains "
                            "embedded raster data:image/ payload (pure vector SVG required)"
                        )
                    packed_slide[theme] = svg_text
                elif base_format == "html":
                    html_text = slide_file.read_text(encoding="utf-8")
                    if "<script" in html_text.lower():
                        raise ValueError(
                            f"{bundle_dir.name}: HTML slide '{slide['id']}' ({theme}) contains "
                            "forbidden <script> tag"
                        )
                    if EMBEDDED_RASTER_RE.search(html_text):
                        raise ValueError(
                            f"{bundle_dir.name}: HTML slide '{slide['id']}' ({theme}) contains "
                            "embedded raster data:image/ payload"
                        )
                    packed_slide[theme] = html_text
                else:
                    digest = sha256_file(slide_file)
                    ext = slide_file.suffix.lower() or ".webp"
                    rel_asset = f"{resolved_pack_id}.assets/{digest}{ext}"
                    dst_asset = out_dir / rel_asset
                    pending_copies.append((slide_file, dst_asset, rel_asset))
                    packed_slide[theme] = rel_asset
                    sha_map[theme] = digest

            if sha_map:
                packed_slide["sha256"] = sha_map
            packed_slides.append(packed_slide)

        mode = str(manifest.get("mode") or "deck").strip().lower()
        lang_entry: dict[str, Any] = {
            "mode": mode,
            "engine": str(manifest.get("engine") or ""),
            "title": str(manifest.get("title") or ""),
            "subtitle": str(manifest.get("subtitle") or ""),
            "author": str(manifest.get("author") or ""),
            "date": str(manifest.get("date") or ""),
            "slides": packed_slides,
            "chapters": list(manifest.get("chapters") or []),
        }
        speakers_norm = _normalize_speakers(manifest.get("speakers"), bundle_dir.name)
        if speakers_norm:
            lang_entry["speakers"] = speakers_norm

        if mode == "deepdive":
            audio_meta = manifest.get("audio")
            if not isinstance(audio_meta, dict):
                raise ValueError(f"{bundle_dir.name}: deepdive bundle missing 'audio' object")
            audio_src = _require_contained_file(
                bundle_dir,
                audio_meta.get("file", ""),
                "audio",
            )
            audio_sources_by_lang[lang] = audio_src
            audio_sha = sha256_file(audio_src)
            audio_ext = audio_src.suffix.lower() or ".m4a"
            rel_audio = f"{resolved_pack_id}.{lang}{audio_ext}"
            pending_copies.append((audio_src, out_dir / rel_audio, rel_audio))

            lang_entry["audio"] = {
                "file": rel_audio,
                "sha256": audio_sha,
                "codec": str(audio_meta.get("codec") or "aac"),
                "sample_rate": int(audio_meta.get("sample_rate") or 48000),
                "channels": int(audio_meta.get("channels") or 1),
                "duration_ms": int(audio_meta.get("duration_ms") or 0),
            }

            sub_meta = manifest.get("subtitles")
            if isinstance(sub_meta, dict) and sub_meta.get("file"):
                sub_src = _require_contained_file(
                    bundle_dir,
                    sub_meta.get("file", ""),
                    "subtitles",
                )
                lang_entry["subtitles_vtt"] = sub_src.read_text(encoding="utf-8")
            else:
                lang_entry["subtitles_vtt"] = ""

            lang_entry["timeline"] = list(manifest.get("timeline") or [])

        langs_payload[lang] = lang_entry

    resolved_default_lang = (default_lang or "").strip() or ordered_langs[0]
    if resolved_default_lang not in langs_payload:
        raise ValueError(
            f"--default-lang '{resolved_default_lang}' is not among packed languages: "
            f"{', '.join(ordered_langs)}"
        )

    # Copy all validated binary assets after every bundle passed validation
    copied_seen: set[str] = set()
    for src_file, dst_file, rel_asset in pending_copies:
        if rel_asset not in copied_seen:
            atomic_copy_file(src_file, dst_file)
            copied_seen.add(rel_asset)
            copied_assets.append(rel_asset)

    pack_payload: dict[str, Any] = {
        "schema_version": PACK_SCHEMA_VERSION,
        "pack_format": PACK_FORMAT,
        "id": resolved_pack_id,
        "default_lang": resolved_default_lang,
        "slide_format": base_format,
        "aspect_ratio": base_aspect,
        "width": base_width,
        "height": base_height,
        "themes": base_themes,
        "langs": langs_payload,
    }

    pack_json = json.dumps(pack_payload, indent=2, ensure_ascii=False) + "\n"
    if len(pack_json.encode("utf-8")) > SIZE_WARN_BYTES:
        size_mb = len(pack_json.encode("utf-8")) / (1024 * 1024)
        warnings.append(
            f"Packed JSON size is {size_mb:.1f} MB (> 3.0 MB raw); consider engine = 'marp' "
            "with R2-hosted WebP slides for very large decks"
        )

    resolved_out_path = out_path.resolve()
    old_sidecars: set[str] = set()
    if resolved_out_path.is_file():
        try:
            old_sidecars = _extract_pack_sidecars(
                json.loads(resolved_out_path.read_text(encoding="utf-8"))
            )
        except (OSError, json.JSONDecodeError):
            old_sidecars = set()

    atomic_write_text(resolved_out_path, pack_json)

    resolved_viewer: Path | None = None
    if write_viewer:
        resolved_viewer = (viewer_path or default_viewer_path(resolved_out_path)).resolve()
        viewer_payload = pack_payload
        if embed_audio and audio_sources_by_lang:
            viewer_payload = copy.deepcopy(pack_payload)
            for lang, audio_src in audio_sources_by_lang.items():
                b64 = base64.b64encode(audio_src.read_bytes()).decode("ascii")
                ext = audio_src.suffix.lower()
                mime = "audio/mpeg" if ext == ".mp3" else ("audio/ogg" if ext == ".opus" else "audio/mp4")
                viewer_payload["langs"][lang]["audio"]["data_uri"] = f"data:{mime};base64,{b64}"
        html = render_viewer_html(viewer_payload, template_path=template_path)
        atomic_write_text(resolved_viewer, html)

    if old_sidecars:
        _cleanup_stale_sidecars(
            resolved_out_path,
            old_sidecars,
            _extract_pack_sidecars(pack_payload),
        )

    return PackResult(
        pack_id=resolved_pack_id,
        pack_path=resolved_out_path,
        viewer_path=resolved_viewer,
        slide_format=base_format,
        default_lang=resolved_default_lang,
        langs=tuple(ordered_langs),
        slide_count=len(base_slide_ids),
        copied_assets=tuple(copied_assets),
        warnings=tuple(warnings),
    )
