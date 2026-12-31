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
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

CHECKS = ("doc-links", "proposals", "validation", "plans", "sketches")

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
STALE_DAYS = 14

VALIDATION_HEADING = "Validation Record"
FIELD_RE = re.compile(r"^\s*-\s+\*\*(?P<key>[^*]+?):\*\*\s*(?P<value>.*?)\s*$")
HEADING_RE = re.compile(r"^##\s+(?:\d+\.\s*)?(?P<name>.+?)\s*$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
LINK_TARGET_RE = re.compile(r"\]\(([^)\s]+)")
PROPOSAL_FILE_RE = re.compile(r"docs/proposals/(?:done/)?[\w.-]+\.md")
VALIDATED_RE = re.compile(
    r"(?P<date>\d{4}-\d{2}-\d{2})"
    r"(?:\s*@\s*`?(?P<hash>[0-9a-f]{7,40})`?)?"
    r"(?:.*?sha256:(?P<sha>[0-9a-f]{12,64}))?"
)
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
    in_fence = False
    for no, line in enumerate(lines, 1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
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
    in_fence = False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            in_fence = not in_fence
        if not in_fence:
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
        return self.findings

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
            if "Created" in fields and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fields["Created"][0]):
                self.add(path, fields["Created"][1], "error", "proposals", "Created must be an ISO 8601 date (YYYY-MM-DD)")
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
                token = (code or link).rstrip(".,:;)")
                if "/" not in token and "." not in token:
                    continue
                token = token.split("#", 1)[0].split("::", 1)[0]
                if not token or token.startswith(("http:", "https:", "-")) or ".." in token or "*" in token:
                    continue
                token = LINE_SUFFIX_RE.sub("", token)
                if not token:
                    continue
                candidate = self.root / token
                try:
                    candidate.resolve().relative_to(self.root)
                except (ValueError, OSError):
                    continue
                if candidate.exists() and not token.startswith("docs/proposals"):
                    paths.add(token.rstrip("/"))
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
            status = fields.get("Status")
            if not status:
                self.add(path, 1, "error", "sketches", "missing header field 'Status'")
            elif status[0] not in SKETCH_STATES:
                self.add(path, status[1], "error", "sketches",
                         f"Status must be one of {', '.join(sorted(SKETCH_STATES))}, found '{status[0]}'")
            for key in ("Created", "Updated"):
                if key not in fields:
                    self.add(path, 1, "warning", "sketches", f"missing header field '{key}'")
            found = headings(lines)
            for name in SKETCH_SECTIONS:
                if name.lower() not in found:
                    self.add(path, 1, "warning", "sketches", f"missing section '{name}'")


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Lint agentic workflow documents (plans, proposals, sketches, docs).")
    sub = parser.add_subparsers(dest="command")
    check = sub.add_parser("check", help="run the document checks (default)")
    check.add_argument("--root", default=".", help="project root (default: current directory)")
    check.add_argument("--strict", action="store_true", help="treat warnings as failures")
    check.add_argument("--only", default=",".join(CHECKS), help=f"comma-separated subset of: {', '.join(CHECKS)}")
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

    only = tuple(c.strip() for c in args.only.split(",") if c.strip())
    unknown = [c for c in only if c not in CHECKS]
    if unknown:
        print(f"error: unknown check(s): {', '.join(unknown)}", file=sys.stderr)
        return 2
    root = Path(args.root)
    if not root.is_dir():
        print(f"error: no such directory: {root}", file=sys.stderr)
        return 2

    findings = Linter(root).run(only)
    for f in findings:
        print(f.render())
    errors = sum(f.level == "error" for f in findings)
    warnings = len(findings) - errors
    print(f"{errors} error(s), {warnings} warning(s)")
    return 1 if errors or (args.strict and warnings) else 0


if __name__ == "__main__":
    raise SystemExit(main())
