#!/usr/bin/env python3
"""Translate presentation Markdown slides into clean semantic HTML fragments
for `slide_format = "html"` slidecasts (native browser fonts + CSS cqw scaling
+ inline pure-vector SVG Mermaid diagrams).

Python 3.11+ standard library only.
"""

from __future__ import annotations

import html
import re
from typing import Callable

HTML_COMMENT_RE = re.compile(r"<!--[\s\S]*?-->")
SLIDE_CLASS_RE = re.compile(r"<!--\s*_class\s*:\s*([a-zA-Z0-9_-]+)\s*-->")
FENCE_OPEN_RE = re.compile(r"^(\s*)(`{3,}|~{3,})(.*)$")

TWO_COLS_DIV_RE = re.compile(
    r'<div\s+class="([^"]*two-cols[^"]*)"\s*>\s*<div>([\s\S]*?)</div>\s*<div>([\s\S]*?)</div>\s*</div>',
    re.IGNORECASE,
)
CALLOUT_DIV_RE = re.compile(
    r'<div\s+class="([^"]*callout[^"]*)"\s*>([\s\S]*?)</div>',
    re.IGNORECASE,
)
CAPTION_DIV_RE = re.compile(
    r'<div\s+class="[^"]*caption[^"]*"\s*>([\s\S]*?)</div>',
    re.IGNORECASE,
)
BADGE_SPAN_RE = re.compile(
    r'<span\s+class="[^"]*badge[^"]*"\s*>([\s\S]*?)</span>',
    re.IGNORECASE,
)

INLINE_HTML_STRONG_RE = re.compile(r"<(?:strong|b)>([\s\S]*?)</(?:strong|b)>", re.IGNORECASE)
INLINE_HTML_EM_RE = re.compile(r"<(?:em|i)>([\s\S]*?)</(?:em|i)>", re.IGNORECASE)
INLINE_HTML_CODE_RE = re.compile(r"<code>([\s\S]*?)</code>", re.IGNORECASE)
INLINE_HTML_BR_RE = re.compile(r"<br\s*/?>", re.IGNORECASE)

MD_IMAGE_RE = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)\s*$")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
MD_STRONG_RE = re.compile(r"\*\*(.+?)\*\*")
MD_EM_RE = re.compile(r"(?<!\*)\*([^*\n]+?)\*(?!\*)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
BULLET_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
ORDERED_RE = re.compile(r"^(\s*)\d+[.)]\s+(.*)$")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$")

SAFE_HREF_RE = re.compile(r"^(?:https?://|mailto:|#|/)", re.IGNORECASE)


def _escape_html(text: str) -> str:
    return html.escape(text, quote=True)


def _translate_plain_inline(text: str, tokens: list[str] | None = None) -> str:
    if tokens is None:
        tokens = []

    def stash(fragment: str) -> str:
        key = f"\x00INL{len(tokens)}\x00"
        tokens.append(fragment)
        return key

    work = text
    work = INLINE_HTML_CODE_RE.sub(
        lambda m: stash(f"<code>{_escape_html(m.group(1))}</code>"), work
    )
    work = INLINE_HTML_STRONG_RE.sub(
        lambda m: stash(f"<strong>{_translate_plain_inline(m.group(1), tokens)}</strong>"), work
    )
    work = INLINE_HTML_EM_RE.sub(
        lambda m: stash(f"<em>{_translate_plain_inline(m.group(1), tokens)}</em>"), work
    )
    work = INLINE_HTML_BR_RE.sub(lambda _m: stash("<br />"), work)

    def repl_link(m: re.Match[str]) -> str:
        label = _translate_plain_inline(m.group(1), tokens)
        href = m.group(2).strip()
        if not SAFE_HREF_RE.match(href):
            return label
        return stash(
            f'<a href="{_escape_html(href)}" target="_blank" rel="noopener noreferrer">{label}</a>'
        )

    work = MD_LINK_RE.sub(repl_link, work)
    work = MD_STRONG_RE.sub(
        lambda m: stash(f"<strong>{_translate_plain_inline(m.group(1), tokens)}</strong>"), work
    )
    work = MD_EM_RE.sub(
        lambda m: stash(f"<em>{_translate_plain_inline(m.group(1), tokens)}</em>"), work
    )

    escaped = _escape_html(work)
    # Restore tokens in reverse order so nested tokens inside strong/em/link resolve too
    for idx in range(len(tokens) - 1, -1, -1):
        escaped = escaped.replace(f"\x00INL{idx}\x00", tokens[idx])
    return escaped


def translate_inline_markdown_to_html(text: str) -> str:
    """Translate inline Markdown (backticks, bold, italic, links, badges) to safe HTML."""
    tokens: list[str] = []
    parts: list[str] = []
    pos = 0
    length = len(text)
    while pos < length:
        if text[pos] == "`":
            tick_end = pos
            while tick_end < length and text[tick_end] == "`":
                tick_end += 1
            ticks = text[pos:tick_end]
            close = text.find(ticks, tick_end)
            if close != -1:
                code_str = text[tick_end:close]
                key = f"\x00INL{len(tokens)}\x00"
                tokens.append(f"<code>{_escape_html(code_str)}</code>")
                parts.append(key)
                pos = close + len(ticks)
                continue
        next_tick = text.find("`", pos)
        if next_tick == -1:
            parts.append(text[pos:])
            pos = length
        else:
            parts.append(text[pos:next_tick])
            pos = next_tick
    return _translate_plain_inline("".join(parts), tokens)


def _parse_table_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [cell.strip() for cell in stripped.split("|")]


def _translate_table(header_line: str, body_lines: list[str]) -> str:
    headers = _parse_table_row(header_line)
    cols = max(1, len(headers))
    th_cells = "".join(
        f"<th>{translate_inline_markdown_to_html(h)}</th>" for h in headers
    )
    rows_html: list[str] = []
    for row_line in body_lines:
        cells = (_parse_table_row(row_line) + [""] * cols)[:cols]
        td_cells = "".join(
            f"<td>{translate_inline_markdown_to_html(c)}</td>" for c in cells
        )
        rows_html.append(f"<tr>{td_cells}</tr>")
    return (
        '<div class="sc-table-wrap"><table class="sc-table">'
        f"<thead><tr>{th_cells}</tr></thead>"
        f"<tbody>{''.join(rows_html)}</tbody>"
        "</table></div>"
    )


def _translate_blocks_to_html(
    markdown: str,
    svg_resolver: Callable[[str], str],
    placeholders: dict[str, str] | None = None,
) -> str:
    if placeholders is None:
        placeholders = {}

    def stash(html_chunk: str) -> str:
        key = f"@@HTMLBLOCK{len(placeholders)}@@"
        placeholders[key] = html_chunk
        return f"\n{key}\n"

    def repl_callout(m: re.Match[str]) -> str:
        classes = m.group(1).lower().split()
        kind = "info"
        for k in ("ok", "warn", "err"):
            if k in classes:
                kind = k
                break
        inner = _translate_blocks_to_html(m.group(2).strip(), svg_resolver, placeholders)
        return stash(f'<div class="sc-callout sc-callout-{kind}">{inner}</div>')

    def repl_caption(m: re.Match[str]) -> str:
        inner = translate_inline_markdown_to_html(m.group(1).strip())
        return stash(f'<div class="sc-caption">{inner}</div>')

    def repl_two_cols(m: re.Match[str]) -> str:
        classes = m.group(1).lower()
        mod = "sc-two-cols"
        if "two-cols-wide-left" in classes:
            mod = "sc-two-cols sc-wide-left"
        elif "two-cols-wide-right" in classes:
            mod = "sc-two-cols sc-wide-right"
        left = _translate_blocks_to_html(m.group(2).strip(), svg_resolver, placeholders)
        right = _translate_blocks_to_html(m.group(3).strip(), svg_resolver, placeholders)
        return stash(
            f'<div class="{mod}"><div class="sc-col">{left}</div>'
            f'<div class="sc-col">{right}</div></div>'
        )

    protected: list[str] = []
    lines_in = markdown.splitlines()
    i = 0
    while i < len(lines_in):
        m = FENCE_OPEN_RE.match(lines_in[i])
        if m:
            fence_char = m.group(2)[0]
            fence_len = len(m.group(2))
            lang = m.group(3).strip().split()[0].lower() if m.group(3).strip() else ""
            body: list[str] = []
            i += 1
            while i < len(lines_in):
                st = lines_in[i].strip()
                if st and set(st) == {fence_char} and len(st) >= fence_len:
                    i += 1
                    break
                body.append(lines_in[i])
                i += 1
            code_escaped = _escape_html("\n".join(body))
            lang_cls = f' class="language-{_escape_html(lang)}"' if lang else ""
            protected.append(stash(f'<pre class="sc-code"><code{lang_cls}>{code_escaped}</code></pre>'))
            continue
        protected.append(lines_in[i])
        i += 1

    work = "\n".join(protected)
    work = HTML_COMMENT_RE.sub("", work)
    work = CALLOUT_DIV_RE.sub(repl_callout, work)
    work = CAPTION_DIV_RE.sub(repl_caption, work)
    work = TWO_COLS_DIV_RE.sub(repl_two_cols, work)

    out_blocks: list[str] = []
    lines = work.splitlines()
    idx = 0
    while idx < len(lines):
        stripped = lines[idx].strip()
        if not stripped:
            idx += 1
            continue

        if stripped in placeholders:
            out_blocks.append(placeholders[stripped])
            idx += 1
            continue

        bm = BADGE_SPAN_RE.fullmatch(stripped)
        if bm:
            out_blocks.append(
                f'<div class="sc-badge-row"><span class="sc-badge">'
                f"{translate_inline_markdown_to_html(bm.group(1).strip())}</span></div>"
            )
            idx += 1
            continue

        hm = HEADING_RE.match(stripped)
        if hm:
            lvl = min(6, len(hm.group(1)))
            out_blocks.append(
                f"<h{lvl}>{translate_inline_markdown_to_html(hm.group(2))}</h{lvl}>"
            )
            idx += 1
            continue

        im = MD_IMAGE_RE.match(stripped)
        if im:
            alt = im.group(1).strip()
            src = im.group(2).strip()
            inline_svg = svg_resolver(src)
            if inline_svg:
                out_blocks.append(
                    f'<div class="sc-diagram" role="img" aria-label="{_escape_html(alt or "Diagram")}">'
                    f"{inline_svg}</div>"
                )
            idx += 1
            continue

        if "|" in stripped and idx + 1 < len(lines) and TABLE_SEP_RE.match(lines[idx + 1]):
            header = lines[idx]
            idx += 2
            body_rows: list[str] = []
            while idx < len(lines) and lines[idx].strip() and "|" in lines[idx]:
                body_rows.append(lines[idx])
                idx += 1
            out_blocks.append(_translate_table(header, body_rows))
            continue

        if stripped.startswith(">"):
            q_lines: list[str] = []
            while idx < len(lines) and lines[idx].strip().startswith(">"):
                q_lines.append(lines[idx].strip().lstrip(">").strip())
                idx += 1
            out_blocks.append(
                f'<blockquote class="sc-quote">'
                f"{translate_inline_markdown_to_html(' '.join(q_lines))}</blockquote>"
            )
            continue

        if BULLET_RE.match(lines[idx]):
            items: list[str] = []
            while idx < len(lines) and BULLET_RE.match(lines[idx]):
                m = BULLET_RE.match(lines[idx])
                assert m
                items.append(f"<li>{translate_inline_markdown_to_html(m.group(2))}</li>")
                idx += 1
            out_blocks.append(f"<ul>{''.join(items)}</ul>")
            continue

        if ORDERED_RE.match(lines[idx]):
            items = []
            while idx < len(lines) and ORDERED_RE.match(lines[idx]):
                m = ORDERED_RE.match(lines[idx])
                assert m
                items.append(f"<li>{translate_inline_markdown_to_html(m.group(2))}</li>")
                idx += 1
            out_blocks.append(f"<ol>{''.join(items)}</ol>")
            continue

        para_lines: list[str] = []
        while (
            idx < len(lines)
            and lines[idx].strip()
            and lines[idx].strip() not in placeholders
            and not HEADING_RE.match(lines[idx].strip())
            and not BULLET_RE.match(lines[idx])
            and not ORDERED_RE.match(lines[idx])
            and not MD_IMAGE_RE.match(lines[idx].strip())
            and not BADGE_SPAN_RE.fullmatch(lines[idx].strip())
            and not lines[idx].strip().startswith(">")
        ):
            para_lines.append(lines[idx].strip())
            idx += 1
        if para_lines:
            out_blocks.append(
                f"<p>{translate_inline_markdown_to_html(' '.join(para_lines))}</p>"
            )

    return "\n".join(out_blocks)


def render_html_slide(
    markdown: str,
    *,
    theme_slot: str,
    slide_index: int,
    footer_text: str = "",
    header_text: str = "",
    paginate: bool = True,
    svg_resolver: Callable[[str], str] | None = None,
) -> str:
    """Render one Markdown slide into a complete `.sc-slide` HTML fragment."""
    resolver = svg_resolver or (lambda _src: "")
    cls_match = SLIDE_CLASS_RE.search(markdown)
    slide_class = cls_match.group(1).strip().lower() if cls_match else ""
    body_html = _translate_blocks_to_html(markdown, resolver)
    return _wrap_slide_shell(
        body_html=body_html,
        theme_slot=theme_slot,
        slide_class=slide_class,
        slide_index=slide_index,
        footer_text=footer_text,
        header_text=header_text,
        paginate=paginate,
    )


def render_title_html_slide(
    *,
    title: str,
    subtitle: str,
    author: str,
    date: str,
    theme_slot: str,
    slide_index: int,
    footer_text: str = "",
    paginate: bool = True,
) -> str:
    parts = [f'<h1 class="sc-title-main">{_escape_html(title)}</h1>']
    if subtitle:
        parts.append(f'<p class="sc-title-sub">{_escape_html(subtitle)}</p>')
    meta_items = [x for x in (author, date) if x]
    if meta_items:
        parts.append(
            f'<p class="sc-title-meta">{_escape_html("  •  ".join(meta_items))}</p>'
        )
    return _wrap_slide_shell(
        body_html="\n".join(parts),
        theme_slot=theme_slot,
        slide_class="lead",
        slide_index=slide_index,
        footer_text=footer_text,
        header_text="",
        paginate=paginate,
    )


def render_section_html_slide(
    *,
    title: str,
    theme_slot: str,
    slide_index: int,
    footer_text: str = "",
    paginate: bool = True,
) -> str:
    body = f'<div class="sc-section-box"><h1>{_escape_html(title)}</h1></div>'
    return _wrap_slide_shell(
        body_html=body,
        theme_slot=theme_slot,
        slide_class="section",
        slide_index=slide_index,
        footer_text=footer_text,
        header_text="",
        paginate=paginate,
    )


def _wrap_slide_shell(
    *,
    body_html: str,
    theme_slot: str,
    slide_class: str,
    slide_index: int,
    footer_text: str,
    header_text: str,
    paginate: bool,
) -> str:
    classes = ["sc-slide", f"sc-theme-{theme_slot}"]
    if slide_class:
        classes.append(f"sc-{slide_class}")

    header_html = (
        f'<div class="sc-header">{_escape_html(header_text)}</div>'
        if header_text
        else ""
    )
    page_html = f'<span class="sc-page">{slide_index}</span>' if paginate else ""
    footer_html = (
        f'<div class="sc-footer"><span>{_escape_html(footer_text)}</span>{page_html}</div>'
        if (footer_text or paginate)
        else ""
    )
    return (
        f'<div class="{" ".join(classes)}">'
        f"{header_html}"
        f'<div class="sc-body">{body_html}</div>'
        f"{footer_html}"
        "</div>"
    )
