<!-- _class: compact -->
<span class="badge">Trade-offs & Ecosystem</span>

# Trade-offs & Supporting Workflows

<div class="two-cols">
<div>

### Conscious Trade-offs
- **Up-front ceremony vs rework:** skipped via Trivial/Minor tiers; pays off on high-risk changes
- **SHA256 validation checks:** catches spec drift across concurrent branch commits
- **Untracked `project/`:** clean Git history; durable facts graduate to `docs/ARCHITECTURE.md`
- **No proposal links in `docs/`:** state facts directly + cite short commit hashes

</div>
<div>

### Beyond Feature Coding
- **`/re-architect`** — extract & sync `docs/ARCHITECTURE.md`
- **`/article`, `/revision`, `/request`** — guides, changelogs, upstream repros
- **`/presentation` & `/deepdive`** — Marp/Typst slidecasts & ONNX TTS audio
- **`/ghidra`** — headless Ghidra MCP reverse engineering

</div>
</div>

<!--
Every rule trades a small upfront cost for long-term clarity. Permanent docs never link to temporary proposals, eliminating dead links forever, and the same skill-and-workflow discipline extends to documentation, presentations, audio deep dives, and binary analysis.
-->
