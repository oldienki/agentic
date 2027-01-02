#!/usr/bin/env python3
"""Check agentic workflow documents for the rules that WORKFLOW.md, PROPOSAL.md, SKETCH.md,
VALIDATE.md, and STYLE.md state in prose.

Usage:
    agentic-lint.py [check] [--root DIR] [--strict] [--only CHECK[,CHECK...]]
    agentic-lint.py fingerprint PROPOSAL.md

Exit status: 0 when no errors (and, with --strict, no warnings); 1 otherwise; 2 on usage errors.
Standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

CHECKS = ("doc-links", "proposals", "validation", "plans", "sketches", "architecture", "upstream", "research")

PROPOSAL_SECTIONS = (
    "Summary",
    "Motivation",
    "Current Architecture",
    "Proposed Changes",
    "Trade-offs",
    "Implementation Plan",
    "Implementation Guidance",
    "Testing Strategy",
    "Open Questions",
)
PLAN_SECTIONS_STANDARD = (
    "Feature Summary",
    "Scope",
    "Architecture & Technical Blueprint",
    "Testing Strategy",
    "Execution Tasks",
    "Dependencies",
    "Acceptance Criteria",
    "Discovered Gotchas & Constraints",
)
PLAN_SECTIONS_MINOR = ("Feature Summary", "Execution Tasks")
PLAN_SECTIONS_STANDARD_ONLY = tuple(s.lower() for s in PLAN_SECTIONS_STANDARD if s not in PLAN_SECTIONS_MINOR)
PLAN_FIELDS = ("Branch", "Base Commit", "Owner", "Status", "Tier", "Risk Tier", "Verification Tier", "Last Update")
PLAN_STATES = {"active", "blocked", "paused", "completed", "stale"}
PLAN_TIERS = {"standard", "minor"}
SKETCH_SECTIONS = (
    "Vision and Goals",
    "Core Principles and Constraints",
    "High-Level Architecture",
    "Key Design Decisions and Trade-offs",
    "Phased Roadmap",
    "Out of Scope and Non-Goals",
    "Open Questions and Future Ideas",
)
SKETCH_STATES = {"draft", "active", "realized"}
UPSTREAM_SECTIONS = (
    "Summary",
    "Environment",
    "Background",
    "Problem",
    "Minimal Reproduction",
    "Proposed Solutions",
    "Current Workaround",
    "Recommendation",
    "Contribution Offer",
    "References",
)
UPSTREAM_STATES = {"draft", "sent", "accepted", "rejected", "implemented", "superseded"}
UPSTREAM_CLASSES = {"defect", "missing-api", "missing-feature", "ergonomics"}
RESEARCH_FIELDS = ("Author", "Date", "Status", "Class", "Verdict", "Environment")
RESEARCH_SECTIONS = (
    "Question and Hypothesis",
    "Environment and Versions",
    "Methodology and Controls",
    "Evidence and Measurements",
    "Verdict and Constraints",
    "Reproduction",
    "Next Steps and Handoffs",
)
RESEARCH_STATES = {"active", "concluded", "superseded"}
RESEARCH_CLASSES = {"framework-probe", "os-capability", "network-sim", "perf-bench", "feasibility-spike"}
RESEARCH_VERDICTS = {"feasible", "infeasible", "conditional", "inconclusive"}
RESEARCH_SLUG_FILE_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*\.md$")
STALE_DAYS = 14

VALIDATION_HEADING = "Validation Record"
FIELD_RE = re.compile(r"^\s*-\s+\*\*(?P<key>[^*]+?):\*\*\s*(?P<value>.*?)\s*$")
HEADING_RE = re.compile(r"^##\s+(?:\d+\.\s*)?(?P<name>.+?)\s*$")
FENCE_OPEN_RE = re.compile(r"^\s*(?P<fence>`{3,}|~{3,})")
LINK_TARGET_RE = re.compile(r"\]\(([^)\s]+)")
PROPOSAL_FILE_RE = re.compile(r"docs/proposals/(?:done/)?[\w.-]+\.md")
VALIDATED_RE = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2})"
    r"(?:\s*@\s*`?(?P<hash>[0-9a-f]{7,40})`?)?"
    r"(?:.*?sha256:(?P<sha>[0-9a-f]{12,64}))?"
)
ARCH_HEADER_RE = re.compile(
    r"<!--\s*Generated:\s*(?P<date>\d{4}-\d{2}-\d{2})\s*\|\s*Base commit:\s*(?P<hash>[0-9a-f]{7,40})\s*-->"
)
ISO_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
PLACEHOLDER_RE = re.compile(r"<[^<>\n]+>")
INLINE_CODE_RE = re.compile(r"(`+)(?:(?!\1).)*?\1")
ROLE_REF_RE = re.compile(r"agentic/(lang/[a-z0-9_]+/review_roles/[a-z0-9_]+\.md)")
PATH_TOKEN_RE = re.compile(r"`([^`\s]+)`|\]\(([^)\s#]+)")
LINE_SUFFIX_RE = re.compile(r":\d+(?:[-:]\d+)?$")
FINGERPRINT_LEN = 12


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    level: str  # "error" | "warning"
    check: str
    message: str

    def render(self) -> str:
        return f"{self.path}:{self.line}: {self.level}: [{self.check}] {self.message}"


# --------------------------------------------------------------------------- parsing helpers


def strip_code(value: str) -> str:
    return value.strip().strip("`").strip()


def iter_prose(lines: list[str]):
    """Yield (lineno, line) for lines outside fenced code blocks."""
    fence_char = ""
    fence_len = 0
    for no, line in enumerate(lines, 1):
        m = FENCE_OPEN_RE.match(line)
        if m:
            tok = m.group("fence")
            if not fence_char:
                fence_char, fence_len = tok[0], len(tok)
                continue
            if tok[0] == fence_char and len(tok) >= fence_len and not line[m.end():].strip():
                fence_char, fence_len = "", 0
                continue
        if not fence_char:
            yield no, line


def header_fields(lines: list[str]) -> dict[str, tuple[str, int]]:
    """Collect `- **Key:** value` fields that appear before the first `## ` heading."""
    fields: dict[str, tuple[str, int]] = {}
    for no, line in iter_prose(lines):
        if line.startswith("## "):
            break
        m = FIELD_RE.match(line)
        if m:
            fields.setdefault(m.group("key").strip(), (strip_code(m.group("value")), no))
    return fields


def headings(lines: list[str]) -> dict[str, int]:
    found: dict[str, int] = {}
    for no, line in iter_prose(lines):
        m = HEADING_RE.match(line)
        if m:
            found.setdefault(m.group("name").strip().lower(), no)
    return found


def section_lines(lines: list[str], name: str) -> list[tuple[int, str]]:
    """Return (lineno, line) pairs of the `## name` section body."""
    out: list[tuple[int, str]] = []
    inside = False
    for no, line in iter_prose(lines):
        m = HEADING_RE.match(line)
        if m:
            if inside:
                break
            inside = m.group("name").strip().lower() == name.lower()
            continue
        if inside:
            out.append((no, line))
    return out


def proposal_fingerprint(text: str) -> str:
    """sha256 of the proposal without its Validation Record section, whitespace-normalized."""
    kept: list[str] = []
    skipping = False
    fence_char = ""
    fence_len = 0
    for line in text.splitlines():
        m_fence = FENCE_OPEN_RE.match(line)
        if m_fence:
            tok = m_fence.group("fence")
            if not fence_char:
                fence_char, fence_len = tok[0], len(tok)
            elif tok[0] == fence_char and len(tok) >= fence_len and not line[m_fence.end():].strip():
                fence_char, fence_len = "", 0
        elif not fence_char:
            m = HEADING_RE.match(line)
            if m:
                skipping = m.group("name").strip().lower() == VALIDATION_HEADING.lower()
        if not skipping:
            kept.append(line.rstrip())
    body = "\n".join(kept).strip() + "\n"
    return hashlib.sha256(body.encode("utf-8")).hexdigest()[:FINGERPRINT_LEN]


def parse_iso(value: str) -> datetime | None:
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def parse_skill_frontmatter(text: str) -> dict[str, str] | None:
    """Parse minimal YAML frontmatter (single-line and folded/block scalar keys) using stdlib only."""
    m = re.match(r"^---\n(.*?)\n---(?:\n|$)", text, re.S)
    if not m:
        return None
    data: dict[str, str] = {}
    current_key: str | None = None
    buf: list[str] = []
    for raw in m.group(1).splitlines():
        if current_key is not None:
            if raw.startswith((" ", "\t")) or not raw.strip():
                if raw.strip():
                    buf.append(raw.strip())
                continue
            data[current_key] = " ".join(buf).strip()
            current_key = None
            buf = []
        km = re.match(r"^([a-zA-Z0-9_-]+):\s*(.*)$", raw)
        if not km:
            continue
        key, val = km.group(1), km.group(2).strip()
        if val in (">", ">-", "|", "|-"):
            current_key = key
            buf = []
        else:
            data[key] = val.strip("'\"")
    if current_key is not None:
        data[current_key] = " ".join(buf).strip()
    return data


# --------------------------------------------------------------------------- linter


class Linter:
    def __init__(self, root: Path, now: datetime | None = None) -> None:
        self.root = root.resolve()
        self.now = now or datetime.now(timezone.utc)
        self.findings: list[Finding] = []
        self._git_ok: bool | None = None

    # -- infrastructure

    def add(self, path: Path, line: int, level: str, check: str, message: str) -> None:
        rel = path.relative_to(self.root).as_posix() if path.is_absolute() else path.as_posix()
        self.findings.append(Finding(rel, line, level, check, message))

    def git(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True)

    def has_git(self) -> bool:
        if self._git_ok is None:
            try:
                self._git_ok = self.git("rev-parse", "--git-dir").returncode == 0
            except FileNotFoundError:
                self._git_ok = False
        return self._git_ok

    def commit_exists(self, rev: str) -> bool:
        return self.git("rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}").returncode == 0

    @staticmethod
    def read(path: Path) -> list[str]:
        return path.read_text(encoding="utf-8").splitlines()

    def run(self, only: tuple[str, ...] = CHECKS) -> list[Finding]:
        if "doc-links" in only:
            self.check_doc_links()
        if "proposals" in only:
            self.check_proposals()
        if "validation" in only:
            self.check_validation()
        if "plans" in only:
            self.check_plans()
        if "sketches" in only:
            self.check_sketches()
        if "architecture" in only:
            self.check_architecture()
        if "upstream" in only:
            self.check_upstream()
        if "research" in only:
            self.check_research()
        return self.findings

    def check_placeholders(self, path: Path, fields: dict[str, tuple[str, int]], check: str) -> None:
        for key, (val, no) in fields.items():
            if PLACEHOLDER_RE.search(val):
                self.add(path, no, "warning", check, f"header field '{key}' still contains an unfilled placeholder")

    # -- doc-links: documentation must not point at proposals (STYLE.md, References in Documentation)

    def doc_files(self) -> list[Path]:
        files: list[Path] = []
        readme = self.root / "README.md"
        if readme.is_file():
            files.append(readme)
        docs = self.root / "docs"
        if docs.is_dir():
            proposals = docs / "proposals"
            files.extend(p for p in sorted(docs.rglob("*.md")) if proposals not in p.parents)
        return files

    def check_doc_links(self) -> None:
        for path in self.doc_files():
            for no, line in iter_prose(self.read(path)):
                targets = [t for t in LINK_TARGET_RE.findall(line) if "proposals/" in t]
                files = PROPOSAL_FILE_RE.findall(line)
                if targets or files:
                    what = (targets or files)[0]
                    self.add(path, no, "error", "doc-links",
                             f"documentation points at a proposal ({what}); state the facts and cite commit hashes instead")

    # -- proposals

    def active_proposals(self) -> list[Path]:
        d = self.root / "docs" / "proposals"
        return sorted(p for p in d.glob("*.md") if p.is_file()) if d.is_dir() else []

    def check_proposals(self) -> None:
        for path in self.active_proposals():
            lines = self.read(path)
            fields = header_fields(lines)
            if not any(l.startswith("# Architecture Proposal:") for l in lines[:3]):
                self.add(path, 1, "warning", "proposals", "title should start with '# Architecture Proposal:'")
            for key in ("Author", "Created", "Status"):
                if key not in fields:
                    self.add(path, 1, "error", "proposals", f"missing header field '{key}'")
            if "Status" in fields and fields["Status"][0] != "created":
                value, no = fields["Status"]
                self.add(path, no, "error", "proposals",
                         f"active proposal must have Status 'created', found '{value}' (implemented proposals move to docs/proposals/done/)")
            if "Created" in fields and not ISO_DATE_RE.fullmatch(fields["Created"][0]):
                self.add(path, fields["Created"][1], "error", "proposals", "Created must be an ISO 8601 date (YYYY-MM-DD)")
            self.check_placeholders(path, fields, "proposals")
            found = headings(lines)
            for name in PROPOSAL_SECTIONS:
                if name.lower() not in found:
                    self.add(path, 1, "error", "proposals", f"missing section '{name}'")
            if not re.fullmatch(r"[a-z0-9_]+\.md", path.name) or len(path.stem) >= 40:
                self.add(path, 1, "warning", "proposals", "file name should be snake_case and under 40 characters")

        done = self.root / "docs" / "proposals" / "done"
        if done.is_dir():
            for path in sorted(done.glob("*.md")):
                self.check_archived_proposal(path)

    def check_archived_proposal(self, path: Path) -> None:
        m = re.fullmatch(r"(\d{6})_[\w.-]+\.md", path.name)
        if not m:
            self.add(path, 1, "error", "proposals", "archived proposal name must be '<yymmdd>_<name>.md'")
        fields = header_fields(self.read(path))
        status = fields.get("Status", ("", 1))
        if status[0] != "implemented":
            self.add(path, status[1], "error", "proposals", f"archived proposal must have Status 'implemented', found '{status[0]}'")
        impl = fields.get("Implemented")
        if not impl or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", impl[0]):
            self.add(path, impl[1] if impl else 1, "error", "proposals", "archived proposal needs an ISO 8601 'Implemented' date")
        elif m and impl[0][2:].replace("-", "") != m.group(1):
            self.add(path, impl[1], "warning", "proposals",
                     f"file prefix {m.group(1)} does not match Implemented date {impl[0]}")

    # -- validation freshness (VALIDATE.md 5.3, WORKFLOW.md Phase 1)

    def referenced_paths(self, lines: list[str], proposal: Path) -> list[str]:
        paths: set[str] = set()
        for _, line in iter_prose(lines):
            for code, link in PATH_TOKEN_RE.findall(line):
                is_link = bool(link)
                token = (code or link).rstrip(".,:;)")
                if "/" not in token and "." not in token:
                    continue
                token = token.split("#", 1)[0].split("::", 1)[0]
                if not token or token.startswith(("http:", "https:", "mailto:", "-")) or "*" in token:
                    continue
                token = LINE_SUFFIX_RE.sub("", token)
                if not token:
                    continue
                if is_link:
                    candidates = [proposal.parent / token, self.root / token]
                else:
                    if ".." in token:
                        continue
                    candidates = [self.root / token]
                for candidate in candidates:
                    try:
                        resolved = candidate.resolve()
                        rel = resolved.relative_to(self.root).as_posix()
                    except (ValueError, OSError):
                        continue
                    if resolved.exists() and rel and rel != "." and not rel.startswith("docs/proposals"):
                        paths.add(rel.rstrip("/"))
                        break
        paths.discard(proposal.relative_to(self.root).as_posix())
        return sorted(paths)

    def check_validation(self) -> None:
        for path in self.active_proposals():
            lines = self.read(path)
            record = section_lines(lines, VALIDATION_HEADING)
            heading_line = headings(lines).get(VALIDATION_HEADING.lower(), 1)
            entry = next(((no, FIELD_RE.match(l)) for no, l in record
                          if FIELD_RE.match(l) and FIELD_RE.match(l).group("key").strip() == "Validated"), None)
            if entry is None:
                self.add(path, heading_line, "warning", "validation",
                         "no '## Validation Record' with a 'Validated' field; validate per VALIDATE.md before planning")
                continue
            no, fm = entry
            m = VALIDATED_RE.search(fm.group("value"))
            if not m:
                self.add(path, no, "warning", "validation", "Validated field must start with an ISO 8601 date")
                continue
            sha = m.group("sha")
            current = proposal_fingerprint(path.read_text(encoding="utf-8"))
            if not sha:
                self.add(path, no, "warning", "validation",
                         f"Validated field lacks a body fingerprint; add 'sha256:{current}' if the text is unchanged since validation")
            elif not current.startswith(sha) and not sha.startswith(current):
                self.add(path, no, "warning", "validation",
                         f"proposal text changed since validation (sha256:{sha} -> sha256:{current}); re-validate")
            rev = m.group("hash")
            if not rev:
                self.add(path, no, "warning", "validation", "Validated field lacks the validated commit hash ('@ <hash>')")
                continue
            if not self.has_git():
                continue
            if not self.commit_exists(rev):
                self.add(path, no, "warning", "validation", f"validated commit {rev} not found in this repository")
                continue
            refs = self.referenced_paths(lines, path)
            if not refs:
                continue
            pathspecs = [*refs, ":(exclude)docs/proposals"]
            log = self.git("log", "--format=%h", f"{rev}..HEAD", "--", *pathspecs)
            commits = log.stdout.split()
            if commits:
                shown = ", ".join(commits[:5]) + (" ..." if len(commits) > 5 else "")
                self.add(path, no, "warning", "validation",
                         f"{len(commits)} commit(s) changed referenced files since {rev} ({shown}); re-validate")
            dirty = self.git("status", "--porcelain", "--", *pathspecs).stdout.strip()
            if dirty:
                self.add(path, no, "warning", "validation", "referenced files have uncommitted changes")

    # -- plans (WORKFLOW.md Plan Lifecycle, Phase 2)

    def check_plans(self) -> None:
        project = self.root / "project"
        if not project.is_dir():
            return
        active_by_branch: dict[str, list[Path]] = {}
        for path in sorted(project.glob("PLAN_*.md")):
            lines = self.read(path)
            fields = header_fields(lines)
            first = next((l for l in lines if l.strip()), "")
            if "WORKFLOW.md" not in first:
                self.add(path, 1, "error", "plans", "plan must start with the Workflow Reference blockquote linking WORKFLOW.md")
            for key in PLAN_FIELDS:
                if key not in fields:
                    if key == "Tier":
                        self.add(path, 1, "warning", "plans",
                                 "missing metadata field 'Tier' (legacy plan; add 'standard' or 'minor')")
                    else:
                        self.add(path, 1, "error", "plans", f"missing metadata field '{key}'")
            self.check_placeholders(path, fields, "plans")
            status = fields.get("Status", ("", 1))
            if "Status" in fields and status[0] not in PLAN_STATES:
                self.add(path, status[1], "error", "plans", f"unknown Status '{status[0]}'")
            tier = fields.get("Tier")
            if tier and tier[0] not in PLAN_TIERS:
                self.add(path, tier[1], "error", "plans", "Tier must be 'standard' or 'minor'")
            risk = fields.get("Risk Tier")
            if risk and not re.fullmatch(r"normal|high:[\w,-]+", risk[0]):
                self.add(path, risk[1], "error", "plans", "Risk Tier must be 'normal' or 'high:<category>'")
            if risk and risk[0].startswith("high") and tier and tier[0] == "minor":
                self.add(path, tier[1], "error", "plans", "a high-risk plan cannot use Tier 'minor'")
            vt = fields.get("Verification Tier")
            if vt and vt[0] not in ("fast", "dependency"):
                self.add(path, vt[1], "error", "plans", "Verification Tier must be 'fast' or 'dependency'")
            if risk and risk[0].startswith("high") and vt and vt[0] != "dependency":
                self.add(path, vt[1], "error", "plans", "a high-risk plan needs Verification Tier 'dependency'")
            upd = fields.get("Last Update")
            if upd:
                dt = parse_iso(upd[0])
                if dt is None:
                    self.add(path, upd[1], "error", "plans", "Last Update must be an ISO 8601 timestamp")
                elif status[0] == "active" and (self.now - dt).days > STALE_DAYS:
                    self.add(path, upd[1], "warning", "plans",
                             f"active plan not updated for more than {STALE_DAYS} days; Phase 0 must mark it stale")
            branch = fields.get("Branch")
            if self.has_git():
                base = fields.get("Base Commit")
                if base and base[0] and not self.commit_exists(base[0]):
                    self.add(path, base[1], "warning", "plans", f"Base Commit {base[0]} not found in this repository")
                if branch and branch[0] and self.git("show-ref", "--verify", "--quiet", f"refs/heads/{branch[0]}").returncode != 0:
                    self.add(path, branch[1], "warning", "plans",
                             f"branch '{branch[0]}' does not exist; discard or re-target the plan")
            found = headings(lines)
            if tier and tier[0] in PLAN_TIERS:
                standard = (tier[0] == "standard") or bool(risk and risk[0].startswith("high"))
            else:
                standard = bool(risk and risk[0].startswith("high")) or any(
                    s in found for s in PLAN_SECTIONS_STANDARD_ONLY
                )
            for name in PLAN_SECTIONS_STANDARD if standard else PLAN_SECTIONS_MINOR:
                if name.lower() not in found:
                    self.add(path, 1, "error", "plans", f"missing section '{name}'")
            if status[0] == "active" and branch:
                active_by_branch.setdefault(branch[0], []).append(path)
        for branch, paths in active_by_branch.items():
            if len(paths) > 1:
                names = ", ".join(p.name for p in paths)
                for p in paths:
                    self.add(p, 1, "error", "plans", f"more than one active plan on branch '{branch}': {names}")

    # -- sketches (SKETCH.md template and lifecycle)

    def check_sketches(self) -> None:
        candidates = [self.root / "docs" / "SKETCH.md"]
        sketches = self.root / "docs" / "sketches"
        if sketches.is_dir():
            candidates.extend(sorted(sketches.glob("*.md")))
        for path in candidates:
            if not path.is_file():
                continue
            lines = self.read(path)
            fields = header_fields(lines)
            if "Author" not in fields:
                self.add(path, 1, "warning", "sketches", "missing header field 'Author'")
            status = fields.get("Status")
            if not status:
                self.add(path, 1, "error", "sketches", "missing header field 'Status'")
            elif status[0] not in SKETCH_STATES:
                self.add(path, status[1], "error", "sketches",
                         f"Status must be one of {', '.join(sorted(SKETCH_STATES))}, found '{status[0]}'")
            for key in ("Created", "Updated"):
                if key not in fields:
                    self.add(path, 1, "warning", "sketches", f"missing header field '{key}'")
                elif not ISO_DATE_RE.fullmatch(fields[key][0]):
                    self.add(path, fields[key][1], "error", "sketches", f"{key} must be an ISO 8601 date (YYYY-MM-DD)")
            self.check_placeholders(path, fields, "sketches")
            if path.parent == sketches and (not re.fullmatch(r"[a-z0-9_]+\.md", path.name) or len(path.stem) >= 40):
                self.add(path, 1, "warning", "sketches", "sketch file name should be snake_case and under 40 characters")
            found = headings(lines)
            for name in SKETCH_SECTIONS:
                if name.lower() not in found:
                    self.add(path, 1, "warning", "sketches", f"missing section '{name}'")

    # -- architecture metadata (REARCHITECT.md)

    def check_architecture(self) -> None:
        path = self.root / "docs" / "ARCHITECTURE.md"
        if not path.is_file():
            return
        lines = self.read(path)
        header_match = None
        header_line = 1
        for no, line in enumerate(lines[:5], 1):
            m = ARCH_HEADER_RE.search(line)
            if m:
                header_match, header_line = m, no
                break
        if not header_match:
            self.add(path, 1, "warning", "architecture",
                     "missing '<!-- Generated: YYYY-MM-DD | Base commit: <sha> -->' header")
            return
        if not self.has_git():
            return
        rev = header_match.group("hash")
        if not self.commit_exists(rev):
            self.add(path, header_line, "warning", "architecture", f"Base commit {rev} not found in this repository")

    # -- upstream feature requests (REQUEST.md)

    def check_upstream(self) -> None:
        upstream_dir = self.root / "docs" / "upstream"
        if not upstream_dir.is_dir():
            return
        for path in sorted(upstream_dir.glob("*.md")):
            if not path.is_file():
                continue
            lines = self.read(path)
            fields = header_fields(lines)
            for key in ("Author", "Date", "Status", "Upstream", "Request class"):
                if key not in fields:
                    self.add(path, 1, "error", "upstream", f"missing header field '{key}'")
            if "Date" in fields and not ISO_DATE_RE.fullmatch(fields["Date"][0]):
                self.add(path, fields["Date"][1], "error", "upstream", "Date must be an ISO 8601 date (YYYY-MM-DD)")
            if "Status" in fields and fields["Status"][0] not in UPSTREAM_STATES:
                self.add(path, fields["Status"][1], "error", "upstream",
                         f"Status must be one of {', '.join(sorted(UPSTREAM_STATES))}, found '{fields['Status'][0]}'")
            if "Request class" in fields and fields["Request class"][0] not in UPSTREAM_CLASSES:
                self.add(path, fields["Request class"][1], "error", "upstream",
                         f"Request class must be one of {', '.join(sorted(UPSTREAM_CLASSES))}, found '{fields['Request class'][0]}'")
            self.check_placeholders(path, fields, "upstream")
            found = headings(lines)
            for name in UPSTREAM_SECTIONS:
                if name.lower() not in found:
                    self.add(path, 1, "warning", "upstream", f"missing section '{name}'")

    # -- empirical research reports (RESEARCH.md)

    def check_research(self) -> None:
        research_dir = self.root / "docs" / "research"
        if not research_dir.is_dir():
            return
        for path in sorted(research_dir.glob("*.md")):
            if not path.is_file():
                continue
            if not RESEARCH_SLUG_FILE_RE.fullmatch(path.name):
                self.add(path, 1, "warning", "research",
                         "research report file name should be lowercase slug (^[a-z0-9][a-z0-9_-]*\\.md$)")
            lines = self.read(path)
            fields = header_fields(lines)
            for key in RESEARCH_FIELDS:
                if key not in fields:
                    self.add(path, 1, "error", "research", f"missing header field '{key}'")
            if "Date" in fields and not ISO_DATE_RE.fullmatch(fields["Date"][0]):
                self.add(path, fields["Date"][1], "error", "research", "Date must be an ISO 8601 date (YYYY-MM-DD)")
            status_val = fields["Status"][0] if "Status" in fields else ""
            if "Status" in fields and status_val not in RESEARCH_STATES:
                self.add(path, fields["Status"][1], "error", "research",
                         f"Status must be one of {', '.join(sorted(RESEARCH_STATES))}, found '{status_val}'")
            if "Class" in fields and fields["Class"][0] not in RESEARCH_CLASSES:
                self.add(path, fields["Class"][1], "error", "research",
                         f"Class must be one of {', '.join(sorted(RESEARCH_CLASSES))}, found '{fields['Class'][0]}'")
            if "Verdict" in fields:
                verdict_val, verdict_line = fields["Verdict"]
                allowed = RESEARCH_VERDICTS | ({"pending"} if status_val == "active" else set())
                if verdict_val not in allowed:
                    self.add(path, verdict_line, "error", "research",
                             f"Verdict must be one of {', '.join(sorted(allowed))}, found '{verdict_val}'")
            self.check_placeholders(path, fields, "research")
            found = headings(lines)
            for name in RESEARCH_SECTIONS:
                if name.lower() not in found:
                    self.add(path, 1, "warning", "research", f"missing section '{name}'")


# --------------------------------------------------------------------------- framework self-linter


class SelfLinter:
    """Verify internal consistency of the agentic/ framework repository itself."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.findings: list[Finding] = []

    def add(self, path: Path, line: int, level: str, check: str, message: str) -> None:
        rel = path.relative_to(self.root).as_posix() if path.is_absolute() else path.as_posix()
        self.findings.append(Finding(rel, line, level, check, message))

    def _md_files(self) -> list[Path]:
        out: list[Path] = []
        for p in sorted(self.root.rglob("*.md")):
            rel = p.relative_to(self.root)
            if rel.parts and rel.parts[0] in (".git", "project"):
                continue
            out.append(p)
        return out

    def run(self) -> list[Finding]:
        self.check_fences()
        self.check_internal_links()
        self.check_skills()
        self.check_reviews()
        self.check_templates()
        return self.findings

    def check_fences(self) -> None:
        for path in self._md_files():
            fence_char = ""
            fence_len = 0
            open_line = 0
            for no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                m = FENCE_OPEN_RE.match(line)
                if not m:
                    continue
                tok = m.group("fence")
                if not fence_char:
                    fence_char, fence_len, open_line = tok[0], len(tok), no
                elif tok[0] == fence_char and len(tok) >= fence_len and not line[m.end():].strip():
                    fence_char, fence_len, open_line = "", 0, 0
            if fence_char:
                self.add(path, open_line, "error", "self-fences", f"unclosed fenced code block opened at line {open_line}")

    def check_internal_links(self) -> None:
        for path in self._md_files():
            rel = path.relative_to(self.root)
            if rel.parts[0] == "templates" or rel.parts[:3] == ("docs", "proposals", "done"):
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            for no, line in iter_prose(lines):
                cleaned = INLINE_CODE_RE.sub("", line)
                for target in LINK_TARGET_RE.findall(cleaned):
                    if target.startswith(("http://", "https://", "mailto:", "#")) or "<" in target or ">" in target:
                        continue
                    t = target.split("#", 1)[0]
                    if not t:
                        continue
                    resolved = (path.parent / t).resolve()
                    if not resolved.exists():
                        self.add(path, no, "error", "self-links", f"broken relative link '{target}'")

    def check_skills(self) -> None:
        skills_dir = self.root / "skills"
        if not skills_dir.is_dir():
            return
        agents_path = self.root / "AGENTS.md"
        agents_text = agents_path.read_text(encoding="utf-8") if agents_path.is_file() else ""
        for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
            name = skill_md.parent.name
            fm = parse_skill_frontmatter(skill_md.read_text(encoding="utf-8"))
            if fm is None:
                self.add(skill_md, 1, "error", "self-skills", "missing YAML frontmatter")
                continue
            if fm.get("name") != name:
                self.add(skill_md, 1, "error", "self-skills", f"frontmatter name '{fm.get('name')}' does not match directory '{name}'")
            if not fm.get("description", "").strip():
                self.add(skill_md, 1, "error", "self-skills", "frontmatter description is empty")
            if agents_text and f"agentic/skills/{name}/SKILL.md" not in agents_text:
                self.add(skill_md, 1, "error", "self-skills", f"skill '{name}' is not registered in AGENTS.md")

    def check_reviews(self) -> None:
        lang_dir = self.root / "lang"
        if not lang_dir.is_dir():
            return
        for rev in sorted(lang_dir.glob("*/REVIEW.md")):
            text = rev.read_text(encoding="utf-8")
            if "../../REVIEW.md" not in text:
                self.add(rev, 1, "error", "self-reviews", "language REVIEW.md must reference '../../REVIEW.md'")
            for role_rel in sorted(set(ROLE_REF_RE.findall(text))):
                if not (self.root / role_rel).is_file():
                    self.add(rev, 1, "error", "self-reviews", f"referenced role file not found: {role_rel}")
        for role in sorted(lang_dir.glob("*/review_roles/*.md")):
            lines = role.read_text(encoding="utf-8").splitlines()
            h2: list[str] = []
            h3: list[str] = []
            for _, line in iter_prose(lines):
                if line.startswith("## "):
                    h2.append(line.strip())
                elif line.startswith("### "):
                    h3.append(line.strip())
            if len(h2) != 1 or not h2[0].startswith("## Role Guideline:"):
                self.add(role, 1, "error", "self-reviews", "role file must have exactly one '## Role Guideline: ...' heading")
            if (
                len(h3) != 5
                or h3[0] != "### Persona & Mindset"
                or "Inspection Checklist" not in h3[1]
                or "Anti-Patterns" not in h3[2]
                or "Best Practices" not in h3[3]
                or "Severity Assessment Criteria" not in h3[4]
            ):
                self.add(role, 1, "error", "self-reviews",
                         "role file must define the 5 canonical '###' sections (Persona & Mindset, Inspection Checklist, Anti-Patterns, Best Practices, Severity Assessment Criteria)")

    def check_templates(self) -> None:
        templates = self.root / "templates"
        if not templates.is_dir():
            return
        expected = {
            "proposal.md": tuple(s.lower() for s in PROPOSAL_SECTIONS),
            "plan.md": tuple(s.lower() for s in PLAN_SECTIONS_STANDARD),
            "sketch.md": tuple(s.lower() for s in SKETCH_SECTIONS),
            "research.md": tuple(s.lower() for s in RESEARCH_SECTIONS),
        }
        for name, want_sections in expected.items():
            path = templates / name
            if not path.is_file():
                self.add(path, 1, "error", "self-templates", f"missing template '{name}'")
                continue
            lines = path.read_text(encoding="utf-8").splitlines()
            got = tuple(k for k in headings(lines) if k != VALIDATION_HEADING.lower())
            if got != want_sections:
                self.add(path, 1, "error", "self-templates", f"template sections do not match linter constants: {got}")
            if name == "plan.md":
                got_fields = tuple(header_fields(lines))
                if got_fields != PLAN_FIELDS:
                    self.add(path, 1, "error", "self-templates", f"plan template header fields {got_fields} do not match PLAN_FIELDS")
            if name == "research.md":
                got_fields = tuple(header_fields(lines))
                if got_fields != RESEARCH_FIELDS:
                    self.add(path, 1, "error", "self-templates", f"research template header fields {got_fields} do not match RESEARCH_FIELDS")


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lint agentic workflow documents (plans, proposals, sketches, docs).")
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check", help="run the document checks (default)")
    check.add_argument("--root", default=None, help="project root (default: current directory, or agentic/ with --self)")
    check.add_argument("--self", dest="self_check", action="store_true", help="lint the agentic/ framework repository itself")
    check.add_argument("--strict", action="store_true", help="treat warnings as failures")
    check.add_argument("--only", default=",".join(CHECKS), help=f"comma-separated subset of: {', '.join(CHECKS)}")
    check.add_argument("--format", choices=("text", "json"), default="text", help="output format (default: text)")
    fp = sub.add_parser("fingerprint", help="print the body fingerprint to record in a Validation Record")
    fp.add_argument("proposal", help="path to the proposal file")
    return parser


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] not in ("check", "fingerprint", "-h", "--help"):
        argv.insert(0, "check")
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "fingerprint":
        path = Path(args.proposal)
        if not path.is_file():
            print(f"error: no such file: {path}", file=sys.stderr)
            return 2
        print(f"sha256:{proposal_fingerprint(path.read_text(encoding='utf-8'))}")
        return 0

    if args.self_check:
        root = Path(args.root) if args.root else Path(__file__).resolve().parent.parent
        if not root.is_dir():
            print(f"error: no such directory: {root}", file=sys.stderr)
            return 2
        findings = SelfLinter(root).run()
    else:
        only = tuple(c.strip() for c in args.only.split(",") if c.strip())
        unknown = [c for c in only if c not in CHECKS]
        if unknown:
            print(f"error: unknown check(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        root = Path(args.root or ".")
        if not root.is_dir():
            print(f"error: no such directory: {root}", file=sys.stderr)
            return 2
        findings = Linter(root).run(only)

    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    if args.format == "json":
        print(json.dumps({
            "findings": [asdict(f) for f in findings],
            "errors": errors,
            "warnings": warnings,
        }, indent=2))
    else:
        for f in findings:
            print(f.render())
        print(f"{errors} error(s), {warnings} warning(s)")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
