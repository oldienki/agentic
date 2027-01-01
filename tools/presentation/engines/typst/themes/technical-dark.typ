// Built-in Typst theme: technical-dark (mirrors Marp technical-dark.css palette)

#let theme_palette = (
  name: "technical-dark",
  is_dark: true,
  bg: rgb("#0f141e"),
  bg_subtle: rgb("#182030"),
  bg_code: rgb("#141b29"),
  fg: rgb("#e5ebf5"),
  fg_heading: rgb("#f8fafc"),
  fg_muted: rgb("#93a3bc"),
  accent: rgb("#58a6ff"),
  accent_soft: rgb("#17253a"),
  border: rgb("#2a364c"),
  ok_bg: rgb("#13281d"),
  ok_border: rgb("#3fb950"),
  warn_bg: rgb("#2c2211"),
  warn_border: rgb("#d29922"),
  err_bg: rgb("#2f1619"),
  err_border: rgb("#f85149"),
)

#let setup_deck(aspect_ratio: "16:9", footer_text: "", header_text: "", paginate: true, doc) = {
  let page_w = 960pt
  let page_h = if aspect_ratio == "4:3" { 720pt } else { 540pt }
  set page(
    width: page_w,
    height: page_h,
    fill: theme_palette.bg,
    margin: (top: 42pt, bottom: 44pt, left: 48pt, right: 48pt),
    header: if header_text != "" {
      align(left, text(size: 11pt, fill: theme_palette.fg_muted, header_text))
    } else { none },
    footer: pad(
      bottom: 8pt,
      grid(
        columns: (1fr, auto),
        align(left, text(size: 11pt, fill: theme_palette.fg_muted, footer_text)),
        if paginate {
          context align(right, text(size: 11pt, fill: theme_palette.fg_muted, str(here().page())))
        } else { none },
      ),
    ),
  )
  set text(
    font: ("Inter", "Noto Sans", "DejaVu Sans"),
    size: 18.5pt,
    weight: 500,
    top-edge: "ascender",
    bottom-edge: "descender",
    fill: theme_palette.fg,
  )
  show strong: set text(weight: 700)
  set par(leading: 0.95em, spacing: 1.15em)
  set list(spacing: 0.9em, tight: false)
  set enum(spacing: 0.9em, tight: false)
  show heading.where(level: 1): it => {
    set text(size: 30pt, weight: "bold", fill: theme_palette.fg_heading)
    block(
      width: 100%,
      below: 16pt,
      stroke: (bottom: 1.5pt + theme_palette.border),
      inset: (bottom: 8pt),
      it.body,
    )
  }
  show heading.where(level: 2): it => {
    set text(size: 22pt, weight: "bold", fill: theme_palette.accent)
    block(below: 10pt, it.body)
  }
  show heading.where(level: 3): it => {
    set text(size: 18pt, weight: "bold", fill: theme_palette.fg_heading)
    block(below: 9pt, it.body)
  }
  show raw.where(block: true): it => {
    set text(font: ("JetBrains Mono", "DejaVu Sans Mono"), size: 13.5pt, weight: 500, fill: theme_palette.fg)
    set par(leading: 0.9em)
    block(
      width: 100%,
      fill: theme_palette.bg_code,
      stroke: 1pt + theme_palette.border,
      radius: 6pt,
      inset: (x: 12pt, y: 11pt),
      it,
    )
  }
  show raw.where(block: false): it => {
    box(
      fill: theme_palette.bg_code,
      inset: (x: 4pt, y: 0pt),
      outset: (y: 2.5pt),
      baseline: 0.26em,
      radius: 3pt,
      text(font: ("JetBrains Mono", "DejaVu Sans Mono"), size: 0.88em, weight: 500, fill: theme_palette.fg, it),
    )
  }
  show link: it => text(fill: theme_palette.accent, it)
  doc
}

#let badge(body) = box(
  fill: theme_palette.accent_soft,
  stroke: 1pt + theme_palette.accent,
  radius: 999pt,
  inset: (x: 11pt, y: 5pt),
  text(size: 12pt, weight: "semibold", fill: theme_palette.accent, body),
)

#let caption(body) = align(
  center,
  text(size: 13pt, style: "italic", fill: theme_palette.fg_muted, body),
)

#let callout(kind: "info", body) = {
  let bg = if kind == "ok" { theme_palette.ok_bg }
    else if kind == "warn" { theme_palette.warn_bg }
    else if kind == "err" { theme_palette.err_bg }
    else { theme_palette.accent_soft }
  let brd = if kind == "ok" { theme_palette.ok_border }
    else if kind == "warn" { theme_palette.warn_border }
    else if kind == "err" { theme_palette.err_border }
    else { theme_palette.accent }
  block(
    width: 100%,
    fill: bg,
    stroke: (left: 4pt + brd),
    radius: (right: 6pt),
    inset: (x: 15pt, y: 12pt),
    body,
  )
}

#let quote_box(body) = block(
  width: 100%,
  fill: theme_palette.bg_subtle,
  stroke: (left: 3pt + theme_palette.border),
  inset: (x: 12pt, y: 8pt),
  text(style: "italic", fill: theme_palette.fg_muted, body),
)

#let two_cols(ratio: (1fr, 1fr), left, right) = grid(
  columns: ratio,
  gutter: 18pt,
  align: top,
  left,
  right,
)

#let slide_table(columns: 2, ..cells) = {
  set text(size: 13.5pt)
  set par(leading: 0.78em)
  table(
    columns: (1fr,) * columns,
    stroke: 0.75pt + theme_palette.border,
    fill: (_, y) => if y == 0 { theme_palette.bg_subtle } else { none },
    inset: (x: 10pt, y: 6.5pt),
    ..cells,
  )
}

#let slide_frame(slide_id: "", slide_class: "", body) = {
  context [#metadata((id: slide_id, page: here().page())) <slide-marker>]
  if slide_class == "compact" {
    set text(size: 15.5pt)
    set par(leading: 0.8em, spacing: 0.85em)
    set list(spacing: 0.72em, tight: false)
    set enum(spacing: 0.72em, tight: false)
    body
  } else if slide_class == "lead" {
    align(horizon + center, body)
  } else if slide_class == "section" {
    align(horizon + left, {
      set text(size: 28pt, weight: "bold", fill: theme_palette.accent)
      body
    })
  } else {
    body
  }
}

#let title_slide(title: "", subtitle: "", author: "", date: "") = {
  align(horizon + center, {
    text(size: 40pt, weight: "bold", fill: theme_palette.fg_heading, title)
    if subtitle != "" {
      v(12pt)
      text(size: 22pt, fill: theme_palette.fg_muted, subtitle)
    }
    if author != "" or date != "" {
      v(24pt)
      let meta = if author != "" and date != "" { author + "  •  " + date }
        else if author != "" { author }
        else { date }
      text(size: 15pt, fill: theme_palette.fg_muted, meta)
    }
  })
}

#let section_slide(title: "", subtitle: "") = {
  align(horizon + left, {
    block(
      stroke: (left: 5pt + theme_palette.accent),
      inset: (left: 18pt, y: 8pt),
      {
        text(size: 36pt, weight: "bold", fill: theme_palette.fg_heading, title)
        if subtitle != "" {
          v(8pt)
          text(size: 20pt, fill: theme_palette.fg_muted, subtitle)
        }
      },
    )
  })
}
