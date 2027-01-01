#!/usr/bin/env python3
"""Pure-stdlib Markdown-to-Typst slide translator for the Typst presentation engine."""

from __future__ import annotations

import re

FENCE_OPEN_RE = re.compile(r"^([ \t]*)(`{3,}|~{3,})([^\n]*)$")
SLIDE_CLASS_RE = re.compile(r"<!--\s*_class\s*:\s*([A-Za-z0-9_ -]+)\s*-->", re.IGNORECASE)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
HEADING_RE = re.compile(r"^(#{1,4})\s+(.+?)\s*$")
UL_RE = re.compile(r"^(\s*)[-*+]\s+(.*)$")
OL_RE = re.compile(r"^(\s*)\d+\.\s+(.*)$")
BLOCKQUOTE_RE = re.compile(r"^\s*>\s?(.*)$")
MD_IMG_ONLY_RE = re.compile(r"^\s*!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)\s*$")
HTML_IMG_ONLY_RE = re.compile(
    r"^\s*(?:<div\b[^>]*class=[\"']diagram[\"'][^>]*>\s*)?<img\b[^>]*\bsrc=([\"'])([^\"']+)\1[^>]*/?>\s*(?:</div>)?\s*$",
    re.IGNORECASE,
)
BADGE_SPAN_RE = re.compile(
    r"<span\b[^>]*class=[\"'][^\"']*\bbadge\b[^\"']*[\"'][^>]*>(.*?)</span>",
    re.IGNORECASE | re.DOTALL,
)
CAPTION_DIV_RE = re.compile(
    r"<div\b[^>]*class=[\"'][^\"']*\bcaption\b[^\"']*[\"'][^>]*>(.*?)</div>",
    re.IGNORECASE | re.DOTALL,
)
CALLOUT_DIV_RE = re.compile(
    r"<div\b[^>]*class=[\"']([^\"']*\bcallout\b[^\"']*)[\"'][^>]*>(.*?)</div>",
    re.IGNORECASE | re.DOTALL,
)
TWO_COLS_DIV_RE = re.compile(
    r"<div\b[^>]*class=[\"']([^\"']*\btwo-cols(?:-wide-left|-wide-right)?\b[^\"']*)[\"'][^>]*>"
    r"\s*<div\b[^>]*>(.*?)</div>\s*<div\b[^>]*>(.*?)</div>\s*</div>",
    re.IGNORECASE | re.DOTALL,
)
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{3,}:?\s*\|)+\s*:?-{3,}:?\s*\|?\s*$")

TYPST_ESCAPE_RE = re.compile(r"([\\#$@<>*_\[\]`~])")

INLINE_TOKEN_RE = re.compile(
    r"(`[^`\n]+`)"  # 1: inline code
    r"|(\[[^\]]+\]\([^)\s]+\))"  # 2: markdown link
    r"|(\*\*[^*\n]+\*\*|__[^_\n]+__)"  # 3: bold
    r"|(?<!\*)(\*[^*\n]+\*)(?!\*)"  # 4: italic
    r"|(<strong\b[^>]*>.*?</strong>)"  # 5: html strong
    r"|(<em\b[^>]*>.*?</em>)"  # 6: html em
    r"|(<code\b[^>]*>.*?</code>)"  # 7: html code
    r"|(<br\s*/?>)",  # 8: html br
    re.IGNORECASE | re.DOTALL,
)


def escape_typst_text(text: str) -> str:
    """Escape Typst markup metacharacters in plain prose."""
    return TYPST_ESCAPE_RE.sub(r"\\\1", text)


def escape_typst_string(text: str) -> str:
    """Escape a string literal placed inside Typst double quotes."""
    return text.replace("\\", "\\\\").replace('"', '\\"')


KNOWN_HTML_TAG_RE = re.compile(
    r"</?(?:div|span|p|b|i|u|small|sup|sub|section|article|table|thead|tbody|tr|td|th|ul|ol|li|hr|a)\b[^>]*>",
    re.IGNORECASE,
)


def _strip_inline_html_tags(text: str) -> str:
    return KNOWN_HTML_TAG_RE.sub("", text)


def translate_inline_markdown(text: str) -> str:
    """Translate inline Markdown and simple HTML emphasis into Typst markup."""
    # Convert inline <span class="badge">...</span> first
    parts: list[str] = []
    pos = 0
    for bm in BADGE_SPAN_RE.finditer(text):
        if bm.start() > pos:
            parts.append(_translate_inline_fragment(text[pos : bm.start()]))
        inner = _translate_inline_fragment(bm.group(1).strip())
        parts.append(f"#badge[{inner}]")
        pos = bm.end()
    if pos < len(text):
        parts.append(_translate_inline_fragment(text[pos:]))
    return "".join(parts)


def _translate_inline_fragment(text: str) -> str:
    out: list[str] = []
    pos = 0
    for m in INLINE_TOKEN_RE.finditer(text):
        if m.start() > pos:
            plain = _strip_inline_html_tags(text[pos : m.start()])
            out.append(escape_typst_text(plain))
        g_code, g_link, g_bold, g_italic, g_strong, g_em, g_hcode, g_br = m.groups()
        if g_code:
            inner = g_code[1:-1]
            out.append(f'#raw("{escape_typst_string(inner)}")')
        elif g_link:
            lm = re.match(r"^\[([^\]]+)\]\(([^)\s]+)\)$", g_link)
            if lm:
                label = _translate_inline_fragment(lm.group(1))
                url = escape_typst_string(lm.group(2))
                out.append(f'#link("{url}")[{label}]')
            else:
                out.append(escape_typst_text(g_link))
        elif g_bold:
            inner = _translate_inline_fragment(g_bold[2:-2])
            out.append(f"#strong[{inner}]")
        elif g_italic:
            inner = _translate_inline_fragment(g_italic[1:-1])
            out.append(f"#emph[{inner}]")
        elif g_strong:
            body = re.sub(r"^<strong\b[^>]*>|</strong>$", "", g_strong, flags=re.IGNORECASE | re.DOTALL)
            out.append(f"#strong[{_translate_inline_fragment(body)}]")
        elif g_em:
            body = re.sub(r"^<em\b[^>]*>|</em>$", "", g_em, flags=re.IGNORECASE | re.DOTALL)
            out.append(f"#emph[{_translate_inline_fragment(body)}]")
        elif g_hcode:
            body = re.sub(r"^<code\b[^>]*>|</code>$", "", g_hcode, flags=re.IGNORECASE | re.DOTALL)
            out.append(f'#raw("{escape_typst_string(body)}")')
        elif g_br:
            out.append("\\\n")
        pos = m.end()
    if pos < len(text):
        out.append(escape_typst_text(_strip_inline_html_tags(text[pos:])))
    return "".join(out)


def _format_raw_block(code: str, lang: str) -> str:
    """Render a Typst fenced raw block, bumping backtick length if code contains triple backticks."""
    max_run = 2
    for run in re.findall(r"`+", code):
        if len(run) > max_run:
            max_run = len(run)
    fence = "`" * max(3, max_run + 1)
    safe_lang = re.sub(r"[^A-Za-z0-9_+-]", "", lang)
    return f"{fence}{safe_lang}\n{code}\n{fence}"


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
    rows_typ: list[str] = []
    header_items = ", ".join(f"[{translate_inline_markdown(h)}]" for h in headers)
    for row_line in body_lines:
        cells = _parse_table_row(row_line)
        padded = (cells + [""] * cols)[:cols]
        rows_typ.append(", ".join(f"[{translate_inline_markdown(c)}]" for c in padded))
    lines = [
        f"#slide_table(columns: {cols},",
        f"  table.header({header_items}),",
    ]
    for r in rows_typ:
        lines.append(f"  {r},")
    lines.append(")")
    return "\n".join(lines)


def _render_image_call(src: str) -> str:
    return f'#align(center)[#image("{escape_typst_string(src)}", fit: "contain", height: auto)]'


def _translate_blocks(
    markdown: str,
    placeholders: dict[str, str] | None = None,
) -> str:
    """Translate Markdown blocks (without outer slide class comments) into Typst markup."""
    # Share placeholders across recursive helper-div translations so fenced code blocks
    # and nested callouts/captions inside two-cols resolve cleanly.
    if placeholders is None:
        placeholders = {}

    def stash(typst_code: str) -> str:
        key = f"@@TYPSTBLOCK{len(placeholders)}@@"
        placeholders[key] = typst_code
        return f"\n{key}\n"

    def repl_two_cols(match: re.Match[str]) -> str:
        classes = match.group(1).lower()
        left_typ = _translate_blocks(match.group(2).strip(), placeholders)
        right_typ = _translate_blocks(match.group(3).strip(), placeholders)
        if "two-cols-wide-left" in classes:
            ratio = "(3fr, 2fr)"
        elif "two-cols-wide-right" in classes:
            ratio = "(2fr, 3fr)"
        else:
            ratio = "(1fr, 1fr)"
        return stash(f"#two_cols(ratio: {ratio})[\n{left_typ}\n][\n{right_typ}\n]")

    def repl_callout(match: re.Match[str]) -> str:
        classes = match.group(1).lower().split()
        kind = "info"
        for k in ("ok", "warn", "err"):
            if k in classes:
                kind = k
                break
        body_typ = _translate_blocks(match.group(2).strip(), placeholders)
        return stash(f'#callout(kind: "{kind}")[\n{body_typ}\n]')

    def repl_caption(match: re.Match[str]) -> str:
        inner = translate_inline_markdown(match.group(1).strip())
        return stash(f"#caption[{inner}]")

    # Protect fenced code blocks before replacing HTML helper divs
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
            protected.append(stash(_format_raw_block("\n".join(body), lang)))
            continue
        protected.append(lines_in[i])
        i += 1

    work = "\n".join(protected)
    work = HTML_COMMENT_RE.sub("", work)
    # Replace inner callout/caption divs BEFORE two-cols so their closing </div>
    # tags never truncate the non-greedy two-cols match.
    work = CALLOUT_DIV_RE.sub(repl_callout, work)
    work = CAPTION_DIV_RE.sub(repl_caption, work)
    work = TWO_COLS_DIV_RE.sub(repl_two_cols, work)

    out_blocks: list[str] = []
    lines = work.splitlines()
    idx = 0
    while idx < len(lines):
        raw_line = lines[idx]
        stripped = raw_line.strip()
        if not stripped:
            idx += 1
            continue

        if stripped in placeholders:
            out_blocks.append(placeholders[stripped])
            idx += 1
            continue

        hm = HEADING_RE.match(stripped)
        if hm:
            level = len(hm.group(1))
            eqs = "=" * level
            out_blocks.append(f"{eqs} {translate_inline_markdown(hm.group(2))}")
            idx += 1
            continue

        im_md = MD_IMG_ONLY_RE.match(stripped)
        if im_md:
            out_blocks.append(_render_image_call(im_md.group(2)))
            idx += 1
            continue

        im_html = HTML_IMG_ONLY_RE.match(stripped)
        if im_html:
            out_blocks.append(_render_image_call(im_html.group(2)))
            idx += 1
            continue

        # Markdown pipe table
        if "|" in stripped and idx + 1 < len(lines) and TABLE_SEP_RE.match(lines[idx + 1]):
            header_line = stripped
            idx += 2
            body_rows: list[str] = []
            while idx < len(lines) and lines[idx].strip() and "|" in lines[idx]:
                body_rows.append(lines[idx].strip())
                idx += 1
            out_blocks.append(_translate_table(header_line, body_rows))
            continue

        # Unordered list
        if UL_RE.match(raw_line):
            items: list[str] = []
            while idx < len(lines):
                um = UL_RE.match(lines[idx])
                if not um:
                    break
                indent = "  " * (len(um.group(1)) // 2)
                items.append(f"{indent}- {translate_inline_markdown(um.group(2).strip())}")
                idx += 1
            out_blocks.append("\n".join(items))
            continue

        # Ordered list
        if OL_RE.match(raw_line):
            items = []
            while idx < len(lines):
                om = OL_RE.match(lines[idx])
                if not om:
                    break
                indent = "  " * (len(om.group(1)) // 2)
                items.append(f"{indent}+ {translate_inline_markdown(om.group(2).strip())}")
                idx += 1
            out_blocks.append("\n".join(items))
            continue

        # Blockquote
        if BLOCKQUOTE_RE.match(raw_line):
            q_lines: list[str] = []
            while idx < len(lines):
                qm = BLOCKQUOTE_RE.match(lines[idx])
                if not qm:
                    break
                q_lines.append(translate_inline_markdown(qm.group(1).strip()))
                idx += 1
            out_blocks.append("#quote_box[\n" + " \\\n".join(q_lines) + "\n]")
            continue

        # Standalone badge line or paragraph
        para_lines: list[str] = []
        while idx < len(lines):
            cur = lines[idx]
            cur_s = cur.strip()
            if (
                not cur_s
                or cur_s in placeholders
                or HEADING_RE.match(cur_s)
                or UL_RE.match(cur)
                or OL_RE.match(cur)
                or BLOCKQUOTE_RE.match(cur)
                or MD_IMG_ONLY_RE.match(cur_s)
                or HTML_IMG_ONLY_RE.match(cur_s)
                or ("|" in cur_s and idx + 1 < len(lines) and TABLE_SEP_RE.match(lines[idx + 1]))
            ):
                break
            para_lines.append(translate_inline_markdown(cur_s))
            idx += 1
        if para_lines:
            out_blocks.append(" ".join(para_lines))

    return "\n\n".join(out_blocks)


def translate_slide_markdown(slide_md: str) -> tuple[str, str]:
    """Translate one stitched Markdown slide into (typst_body, slide_class)."""
    slide_class = ""
    m = SLIDE_CLASS_RE.search(slide_md)
    if m:
        tokens = m.group(1).strip().lower().split()
        for cls in ("lead", "section", "compact"):
            if cls in tokens:
                slide_class = cls
                break
    return _translate_blocks(slide_md), slide_class
