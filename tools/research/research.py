#!/usr/bin/env python3
"""Stdlib-only helper CLI for the agentic RESEARCH.md empirical research workflow.

Subcommands:
    env      Probe host capabilities, virtualization/network/bench tools, and skills.
    init     Scaffold project/research/<slug>/ and a draft docs/research/<slug>.md.
    stats    Compute verified distribution statistics and optional baseline comparison.
    cleanup  Safely tear down labeled Docker containers, tracked PIDs, and netns.

Exit codes:
    0  Success
    1  Runtime or domain failure
    2  Invalid arguments or usage error
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import os
import platform
import re
import shlex
import shutil
import signal
import statistics
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Protocol, Sequence

AGENTIC_ROOT = Path(__file__).resolve().parents[2]
RESEARCH_TEMPLATE = AGENTIC_ROOT / "templates" / "research.md"

RESEARCH_CLASSES = (
    "framework-probe",
    "os-capability",
    "network-sim",
    "perf-bench",
    "feasibility-spike",
)
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,47}$")
CONTAINER_ID_RE = re.compile(r"^[a-fA-F0-9]{12,64}$")
NETNS_NAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")

PROBE_TOOL_GROUPS: dict[str, tuple[str, ...]] = {
    "containers_vm": ("docker", "podman", "unshare", "qemu-system-x86_64", "qemu-system-aarch64", "vng"),
    "network": ("ip", "tc", "nft", "iperf3", "tcpdump", "tshark", "socat"),
    "bench_trace": ("hyperfine", "perf", "bpftrace"),
    "toolchains": ("rustc", "cargo", "gcc", "clang", "go", "python3"),
}

DEFAULT_TIMEOUT_SECS = 5.0
LOW_SAMPLE_THRESHOLD = 5
HIGH_CV_THRESHOLD_PCT = 10.0


class ResearchError(Exception):
    """Domain or validation error raised by research CLI helpers."""

    def __init__(self, message: str, exit_code: int = 1) -> None:
        super().__init__(message)
        self.exit_code = exit_code


@dataclass(frozen=True)
class CmdResult:
    returncode: int
    stdout: str
    stderr: str
    timed_out: bool = False


class SystemProbe(Protocol):
    """Injectable host interaction interface for deterministic testing."""

    def uname(self) -> tuple[str, str, str]: ...
    def cpu_count(self) -> int: ...
    def path_exists(self, path: str) -> bool: ...
    def path_rw(self, path: str) -> bool: ...
    def which(self, binary: str) -> str | None: ...
    def run(self, argv: Sequence[str], *, timeout: float = DEFAULT_TIMEOUT_SECS, cwd: Path | None = None) -> CmdResult: ...
    def send_sigterm(self, pid: int) -> str: ...
    def current_pid(self) -> int: ...
    def today_iso(self) -> str: ...


class HostSystemProbe:
    """Default host implementation using Python 3.11+ standard library only."""

    def uname(self) -> tuple[str, str, str]:
        u = platform.uname()
        return (u.system, u.release, u.machine)

    def cpu_count(self) -> int:
        return os.cpu_count() or 1

    def path_exists(self, path: str) -> bool:
        return os.path.exists(path)

    def path_rw(self, path: str) -> bool:
        return os.access(path, os.R_OK | os.W_OK)

    def which(self, binary: str) -> str | None:
        return shutil.which(binary)

    def run(self, argv: Sequence[str], *, timeout: float = DEFAULT_TIMEOUT_SECS, cwd: Path | None = None) -> CmdResult:
        try:
            proc = subprocess.run(
                list(argv),
                cwd=str(cwd) if cwd is not None else None,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            return CmdResult(proc.returncode, proc.stdout, proc.stderr, timed_out=False)
        except subprocess.TimeoutExpired as exc:
            out = exc.stdout.decode("utf-8", errors="replace") if isinstance(exc.stdout, bytes) else (exc.stdout or "")
            err = exc.stderr.decode("utf-8", errors="replace") if isinstance(exc.stderr, bytes) else (exc.stderr or "")
            return CmdResult(124, out, err, timed_out=True)
        except FileNotFoundError as exc:
            return CmdResult(127, "", str(exc), timed_out=False)

    def send_sigterm(self, pid: int) -> str:
        try:
            os.kill(pid, signal.SIGTERM)
            return "terminated"
        except ProcessLookupError:
            return "not-running"
        except PermissionError as exc:
            return f"permission-denied: {exc}"

    def current_pid(self) -> int:
        return os.getpid()

    def today_iso(self) -> str:
        return date.today().isoformat()


@dataclass(frozen=True)
class EnvReport:
    os_name: str
    kernel_release: str
    machine: str
    cpu_count: int
    kvm_present: bool
    kvm_rw: bool
    unshare_userns: bool
    tools: dict[str, dict[str, str | None]]
    skills: list[str]


@dataclass(frozen=True)
class InitResult:
    slug: str
    research_class: str
    scratch_dir: str
    report_path: str
    author: str
    environment: str


@dataclass(frozen=True)
class StatsSummary:
    source: str
    column: str | None
    n: int
    min: float
    median: float
    mean: float
    p95: float
    p99: float
    max: float
    stdev: float
    mad: float
    cv_pct: float
    warnings: list[str]


@dataclass(frozen=True)
class ComparisonSummary:
    baseline: StatsSummary
    candidate: StatsSummary
    speedup: float | None
    median_delta_pct: float | None


@dataclass(frozen=True)
class CleanupAction:
    kind: str  # "docker" | "pid" | "netns"
    target: str
    status: str  # "dry-run" | "removed" | "terminated" | "not-running" | "skipped" | "error"
    detail: str = ""


@dataclass(frozen=True)
class CleanupReport:
    slug: str
    dry_run: bool
    actions: list[CleanupAction]


# --------------------------------------------------------------------------- validation & helpers


def validate_slug(slug: str) -> str:
    if not SLUG_RE.fullmatch(slug):
        raise ResearchError(
            f"Invalid slug '{slug}': must match {SLUG_RE.pattern} (lowercase alphanumeric, '-', '_', max 48 chars).",
            exit_code=2,
        )
    return slug


def ensure_contained(root: Path, target: Path) -> Path:
    resolved_root = root.resolve()
    resolved_target = target.resolve()
    if not resolved_target.is_relative_to(resolved_root):
        raise ResearchError(
            f"Refusing path outside root '{resolved_root}': '{resolved_target}'.",
            exit_code=2,
        )
    return resolved_target


def discover_skills(root: Path) -> list[str]:
    """Discover skill names registered in workspace config and local skill directories."""
    resolved_root = root.resolve()
    found: set[str] = set()

    def scan_skills_dir(directory: Path) -> None:
        if not directory.is_dir():
            return
        for entry in sorted(directory.iterdir()):
            if entry.is_dir() and (entry / "SKILL.md").is_file():
                found.add(entry.name)

    for rel in ("agentic/skills", "skills", ".claude/skills"):
        scan_skills_dir(resolved_root / rel)

    skills_json = resolved_root / ".agents" / "skills.json"
    if skills_json.is_file():
        try:
            payload = json.loads(skills_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = {}
        entries = payload.get("entries", []) if isinstance(payload, dict) else []
        if isinstance(entries, list):
            for item in entries:
                if not isinstance(item, dict) or not isinstance(item.get("path"), str):
                    continue
                raw = Path(item["path"])
                candidate = raw if raw.is_absolute() else (resolved_root / raw)
                scan_skills_dir(candidate)

    return sorted(found)


# --------------------------------------------------------------------------- env


def probe_env(root: Path, probe: SystemProbe | None = None) -> EnvReport:
    sys_probe = probe or HostSystemProbe()
    os_name, kernel_release, machine = sys_probe.uname()
    kvm_present = sys_probe.path_exists("/dev/kvm")
    kvm_rw = sys_probe.path_rw("/dev/kvm") if kvm_present else False

    unshare_userns = False
    if sys_probe.which("unshare") is not None:
        res = sys_probe.run(["unshare", "-Urn", "true"], timeout=3.0)
        unshare_userns = (not res.timed_out) and res.returncode == 0

    tools: dict[str, dict[str, str | None]] = {}
    for group, binaries in PROBE_TOOL_GROUPS.items():
        tools[group] = {name: sys_probe.which(name) for name in binaries}

    return EnvReport(
        os_name=os_name,
        kernel_release=kernel_release,
        machine=machine,
        cpu_count=sys_probe.cpu_count(),
        kvm_present=kvm_present,
        kvm_rw=kvm_rw,
        unshare_userns=unshare_userns,
        tools=tools,
        skills=discover_skills(root),
    )


def format_env_md(report: EnvReport) -> str:
    lines = [
        "### Host Environment Probe",
        "",
        f"- **OS / Kernel:** `{report.os_name} {report.kernel_release}` (`{report.machine}`, {report.cpu_count} CPUs)",
        f"- **KVM (`/dev/kvm`):** {'present (R/W)' if report.kvm_rw else ('present (no R/W)' if report.kvm_present else 'absent')}",
        f"- **Unprivileged `unshare -Urn`:** {'available' if report.unshare_userns else 'unavailable'}",
        f"- **Discovered Skills:** {', '.join(f'`{s}`' for s in report.skills) if report.skills else 'none'}",
        "",
        "| Group | Available | Missing |",
        "| :--- | :--- | :--- |",
    ]
    for group, mapping in report.tools.items():
        avail = [name for name, path in mapping.items() if path]
        missing = [name for name, path in mapping.items() if not path]
        avail_str = ", ".join(f"`{n}`" for n in avail) if avail else "—"
        miss_str = ", ".join(f"`{n}`" for n in missing) if missing else "—"
        lines.append(f"| `{group}` | {avail_str} | {miss_str} |")
    return "\n".join(lines)


# --------------------------------------------------------------------------- init


def _default_author(root: Path, probe: SystemProbe) -> str:
    if probe.which("git") is not None:
        res = probe.run(["git", "-C", str(root), "config", "user.name"], timeout=2.0)
        if not res.timed_out and res.returncode == 0 and res.stdout.strip():
            return res.stdout.strip()
    return "agent"


def _render_report(
    template_text: str,
    *,
    slug: str,
    title: str,
    author: str,
    today: str,
    research_class: str,
    environment: str,
) -> str:
    text = template_text
    text = text.replace("# Research Report: <Human-Readable Title>", f"# Research Report: {title}", 1)
    replacements = (
        ("- **Author:** <name or agent session>", f"- **Author:** {author}"),
        ("- **Date:** <YYYY-MM-DD>", f"- **Date:** {today}"),
        ("- **Class:** <framework-probe | os-capability | network-sim | perf-bench | feasibility-spike>", f"- **Class:** {research_class}"),
        ("- **Environment:** <OS/kernel, arch, target or dependency version summary>", f"- **Environment:** {environment}"),
    )
    for old, new in replacements:
        text = text.replace(old, new, 1)
    return text.replace("<slug>", slug)


def init_research(
    root: Path,
    slug: str,
    research_class: str,
    *,
    author: str | None = None,
    environment: str | None = None,
    title: str | None = None,
    force: bool = False,
    template_path: Path = RESEARCH_TEMPLATE,
    probe: SystemProbe | None = None,
) -> InitResult:
    sys_probe = probe or HostSystemProbe()
    validate_slug(slug)
    if research_class not in RESEARCH_CLASSES:
        raise ResearchError(
            f"Invalid research class '{research_class}': expected one of {', '.join(RESEARCH_CLASSES)}.",
            exit_code=2,
        )
    if not template_path.is_file():
        raise ResearchError(f"Research template not found: {template_path}")

    resolved_root = root.resolve()
    scratch_dir = ensure_contained(resolved_root, resolved_root / "project" / "research" / slug)
    artifacts_dir = ensure_contained(resolved_root, scratch_dir / "artifacts")
    manifest_path = ensure_contained(resolved_root, scratch_dir / "manifest.json")
    repro_path = ensure_contained(resolved_root, scratch_dir / "repro.sh")
    report_path = ensure_contained(resolved_root, resolved_root / "docs" / "research" / f"{slug}.md")

    if not force:
        existing = [p for p in (report_path, manifest_path) if p.exists()]
        if existing:
            joined = ", ".join(str(p) for p in existing)
            raise ResearchError(f"Refusing to overwrite existing research files without --force: {joined}")

    resolved_author = author.strip() if author and author.strip() else _default_author(resolved_root, sys_probe)
    os_name, kernel_release, machine = sys_probe.uname()
    resolved_env = (
        environment.strip()
        if environment and environment.strip()
        else f"{os_name} {kernel_release} ({machine})"
    )
    resolved_title = title.strip() if title and title.strip() else slug.replace("-", " ").replace("_", " ").title()
    today = sys_probe.today_iso()

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)

    manifest = {
        "slug": slug,
        "class": research_class,
        "created": today,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "author": resolved_author,
        "environment": resolved_env,
        "report": report_path.relative_to(resolved_root).as_posix(),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    quoted_slug = shlex.quote(slug)
    repro_script = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n\n"
        f"SLUG={quoted_slug}\n"
        'ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"\n'
        'ARTIFACTS_DIR="${ROOT_DIR}/artifacts"\n'
        'PIDS_FILE="${ROOT_DIR}/.pids"\n'
        'mkdir -p "${ARTIFACTS_DIR}"\n\n'
        "# Conventions for deterministic cleanup via research.py cleanup:\n"
        '#   - Tag Docker containers with: --label "agentic.research=${SLUG}"\n'
        '#   - Append background PIDs to:  "${PIDS_FILE}"\n'
        '#   - Prefix temp netns with:     "res_${SLUG}_"\n\n'
        'echo "[info] Replace this template with the negative control and experiment steps for ${SLUG}."\n'
    )
    repro_path.write_text(repro_script, encoding="utf-8")
    repro_path.chmod(0o755)

    rendered = _render_report(
        template_path.read_text(encoding="utf-8"),
        slug=slug,
        title=resolved_title,
        author=resolved_author,
        today=today,
        research_class=research_class,
        environment=resolved_env,
    )
    report_path.write_text(rendered, encoding="utf-8")

    return InitResult(
        slug=slug,
        research_class=research_class,
        scratch_dir=scratch_dir.relative_to(resolved_root).as_posix(),
        report_path=report_path.relative_to(resolved_root).as_posix(),
        author=resolved_author,
        environment=resolved_env,
    )


# --------------------------------------------------------------------------- stats


def _parse_float(raw: Any, source: Path, context: str) -> float:
    if isinstance(raw, bool):
        raise ResearchError(f"Non-numeric boolean value in {source} ({context}).")
    try:
        value = float(raw)
    except (TypeError, ValueError) as exc:
        raise ResearchError(f"Invalid numeric value '{raw}' in {source} ({context}).") from exc
    if not math.isfinite(value):
        raise ResearchError(f"Non-finite value '{raw}' in {source} ({context}).")
    return value


def load_samples(path: Path, column: str | None = None) -> tuple[list[float], str | None]:
    if not path.is_file():
        raise ResearchError(f"Sample file not found: {path}")

    raw_text = path.read_text(encoding="utf-8").strip()
    if not raw_text:
        raise ResearchError(f"Sample file is empty: {path}")

    if path.suffix.lower() == ".json":
        try:
            data = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise ResearchError(f"Malformed JSON in {path}: {exc}") from exc
        if not isinstance(data, list) or not data:
            raise ResearchError(f"Expected non-empty JSON array in {path}.")
        if all(isinstance(item, dict) for item in data):
            if not column:
                raise ResearchError(f"JSON object array in {path} requires --column.")
            values: list[float] = []
            for idx, item in enumerate(data):
                if column not in item:
                    raise ResearchError(f"Column '{column}' missing at JSON index {idx} in {path}.")
                values.append(_parse_float(item[column], path, f"index {idx}"))
            return values, column
        if column is not None:
            raise ResearchError(f"--column '{column}' cannot be used with a flat JSON number array in {path}.")
        return [_parse_float(item, path, f"index {i}") for i, item in enumerate(data)], None

    # CSV (with or without header)
    rows = [row for row in csv.reader(raw_text.splitlines()) if any(cell.strip() for cell in row)]
    if not rows:
        raise ResearchError(f"No data rows found in {path}.")

    first_row = [cell.strip() for cell in rows[0]]
    has_header = False
    try:
        for cell in first_row:
            _parse_float(cell, path, "row 1")
    except ResearchError:
        has_header = True

    if has_header:
        header = first_row
        data_rows = rows[1:]
        if not data_rows:
            raise ResearchError(f"CSV file has header but no data rows: {path}")
        if column is not None:
            if column not in header:
                raise ResearchError(f"Column '{column}' not found in {path} headers: {', '.join(header)}.")
            col_idx = header.index(column)
            used_col = column
        elif len(header) == 1:
            col_idx = 0
            used_col = header[0]
        else:
            raise ResearchError(f"Multi-column CSV {path} requires --column (headers: {', '.join(header)}).")
    else:
        data_rows = rows
        if column is not None:
            raise ResearchError(f"--column '{column}' specified, but {path} has no header row.")
        if any(len(r) != 1 for r in data_rows):
            raise ResearchError(f"Multi-column headerless CSV {path} is ambiguous; add a header row and --column.")
        col_idx = 0
        used_col = None

    values = []
    for row_num, row in enumerate(data_rows, start=2 if has_header else 1):
        if col_idx >= len(row):
            raise ResearchError(f"Row {row_num} in {path} has fewer columns than expected.")
        values.append(_parse_float(row[col_idx].strip(), path, f"row {row_num}"))

    if not values:
        raise ResearchError(f"No numeric samples found in {path}.")
    return values, used_col


def _percentile(sorted_values: Sequence[float], pct: float) -> float:
    if len(sorted_values) == 1:
        return sorted_values[0]
    pos = (len(sorted_values) - 1) * (pct / 100.0)
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sorted_values[lo]
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (pos - lo)


def compute_stats(path: Path, column: str | None = None) -> StatsSummary:
    values, used_col = load_samples(path, column=column)
    ordered = sorted(values)
    n = len(ordered)
    mean_val = statistics.fmean(ordered)
    median_val = statistics.median(ordered)
    stdev_val = statistics.stdev(ordered) if n >= 2 else 0.0
    mad_val = statistics.median(abs(v - median_val) for v in ordered)
    cv_pct = (stdev_val / abs(mean_val)) * 100.0 if mean_val != 0.0 else 0.0

    warnings: list[str] = []
    if n < LOW_SAMPLE_THRESHOLD:
        warnings.append(f"Low sample size (n={n} < {LOW_SAMPLE_THRESHOLD}); repeat runs before drawing conclusions.")
    if cv_pct > HIGH_CV_THRESHOLD_PCT:
        warnings.append(f"High dispersion (CV={cv_pct:.2f}% > {HIGH_CV_THRESHOLD_PCT:.0f}%); check noise or throttling.")

    return StatsSummary(
        source=str(path),
        column=used_col,
        n=n,
        min=ordered[0],
        median=median_val,
        mean=mean_val,
        p95=_percentile(ordered, 95.0),
        p99=_percentile(ordered, 99.0),
        max=ordered[-1],
        stdev=stdev_val,
        mad=mad_val,
        cv_pct=cv_pct,
        warnings=warnings,
    )


def compare_stats(candidate_path: Path, baseline_path: Path, column: str | None = None) -> ComparisonSummary:
    baseline = compute_stats(baseline_path, column=column)
    candidate = compute_stats(candidate_path, column=column)
    speedup = (baseline.median / candidate.median) if candidate.median != 0.0 else None
    delta_pct = (((candidate.median - baseline.median) / abs(baseline.median)) * 100.0) if baseline.median != 0.0 else None
    return ComparisonSummary(
        baseline=baseline,
        candidate=candidate,
        speedup=speedup,
        median_delta_pct=delta_pct,
    )


def _fmt_num(val: float) -> str:
    return f"{val:.4f}"


def format_stats_md(result: StatsSummary | ComparisonSummary) -> str:
    if isinstance(result, StatsSummary):
        lines = [
            f"| Metric | `{result.source}`" + (f" (`{result.column}`)" if result.column else "") + " |",
            "| :--- | ---: |",
            f"| n | {result.n} |",
            f"| min | {_fmt_num(result.min)} |",
            f"| median | {_fmt_num(result.median)} |",
            f"| mean | {_fmt_num(result.mean)} |",
            f"| p95 | {_fmt_num(result.p95)} |",
            f"| p99 | {_fmt_num(result.p99)} |",
            f"| max | {_fmt_num(result.max)} |",
            f"| stdev | {_fmt_num(result.stdev)} |",
            f"| MAD | {_fmt_num(result.mad)} |",
            f"| CV (%) | {result.cv_pct:.2f}% |",
        ]
        for w in result.warnings:
            lines.append(f"\n> **Warning:** {w}")
        return "\n".join(lines)

    b, c = result.baseline, result.candidate
    speedup_str = f"{result.speedup:.3f}x" if result.speedup is not None else "n/a"
    delta_str = f"{result.median_delta_pct:+.2f}%" if result.median_delta_pct is not None else "n/a"
    lines = [
        f"| Metric | Baseline (`{b.source}`) | Candidate (`{c.source}`) |",
        "| :--- | ---: | ---: |",
        f"| n | {b.n} | {c.n} |",
        f"| min | {_fmt_num(b.min)} | {_fmt_num(c.min)} |",
        f"| median | {_fmt_num(b.median)} | {_fmt_num(c.median)} |",
        f"| mean | {_fmt_num(b.mean)} | {_fmt_num(c.mean)} |",
        f"| p95 | {_fmt_num(b.p95)} | {_fmt_num(c.p95)} |",
        f"| p99 | {_fmt_num(b.p99)} | {_fmt_num(c.p99)} |",
        f"| max | {_fmt_num(b.max)} | {_fmt_num(c.max)} |",
        f"| stdev | {_fmt_num(b.stdev)} | {_fmt_num(c.stdev)} |",
        f"| MAD | {_fmt_num(b.mad)} | {_fmt_num(c.mad)} |",
        f"| CV (%) | {b.cv_pct:.2f}% | {c.cv_pct:.2f}% |",
        "",
        f"- **Median speedup (baseline / candidate):** `{speedup_str}`",
        f"- **Median delta (candidate vs. baseline):** `{delta_str}`",
    ]
    for label, summary in (("Baseline", b), ("Candidate", c)):
        for w in summary.warnings:
            lines.append(f"\n> **Warning ({label}):** {w}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- cleanup


def cleanup_research(
    root: Path,
    slug: str,
    *,
    dry_run: bool = False,
    probe: SystemProbe | None = None,
) -> CleanupReport:
    sys_probe = probe or HostSystemProbe()
    validate_slug(slug)
    resolved_root = root.resolve()
    scratch_dir = ensure_contained(resolved_root, resolved_root / "project" / "research" / slug)
    actions: list[CleanupAction] = []

    # 1. Scoped Docker containers
    if sys_probe.which("docker") is not None:
        listed = sys_probe.run(
            ["docker", "ps", "-a", "-q", "--filter", f"label=agentic.research={slug}"],
            timeout=DEFAULT_TIMEOUT_SECS,
        )
        if listed.returncode == 0 and not listed.timed_out:
            for raw_cid in listed.stdout.splitlines():
                cid = raw_cid.strip()
                if not cid or not CONTAINER_ID_RE.fullmatch(cid):
                    continue
                if dry_run:
                    actions.append(CleanupAction("docker", cid, "dry-run", f"docker rm -f {cid}"))
                else:
                    rm = sys_probe.run(["docker", "rm", "-f", cid], timeout=DEFAULT_TIMEOUT_SECS)
                    if rm.returncode == 0 and not rm.timed_out:
                        actions.append(CleanupAction("docker", cid, "removed"))
                    else:
                        actions.append(CleanupAction("docker", cid, "error", rm.stderr.strip() or f"exit {rm.returncode}"))
        elif listed.timed_out or listed.returncode != 0:
            detail = (
                f"timeout after {DEFAULT_TIMEOUT_SECS:.0f}s"
                if listed.timed_out
                else (listed.stderr.strip() or f"exit {listed.returncode}")
            )
            actions.append(CleanupAction("docker", f"label=agentic.research={slug}", "skipped", detail))

    # 2. Tracked PIDs in project/research/<slug>/.pids
    pids_file = ensure_contained(resolved_root, scratch_dir / ".pids")
    if pids_file.is_file():
        self_pid = sys_probe.current_pid()
        seen_pids: set[int] = set()
        failed_pids: list[int] = []
        for raw_line in pids_file.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                pid = int(line)
            except ValueError:
                actions.append(CleanupAction("pid", line, "skipped", "non-integer PID entry"))
                continue
            if pid <= 1 or pid == self_pid:
                actions.append(CleanupAction("pid", str(pid), "skipped", "refused unsafe PID"))
                continue
            if pid in seen_pids:
                continue
            seen_pids.add(pid)
            if dry_run:
                actions.append(CleanupAction("pid", str(pid), "dry-run", f"SIGTERM {pid}"))
            else:
                outcome = sys_probe.send_sigterm(pid)
                if outcome in ("terminated", "not-running"):
                    actions.append(CleanupAction("pid", str(pid), outcome))
                else:
                    failed_pids.append(pid)
                    actions.append(CleanupAction("pid", str(pid), "error", outcome))
        if not dry_run:
            if failed_pids:
                pids_file.write_text("\n".join(str(p) for p in failed_pids) + "\n", encoding="utf-8")
            else:
                pids_file.unlink(missing_ok=True)

    # 3. Prefixed Linux network namespaces
    prefix = f"res_{slug}_"
    if sys_probe.which("ip") is not None:
        ns_list = sys_probe.run(["ip", "netns", "list"], timeout=DEFAULT_TIMEOUT_SECS)
        if ns_list.returncode == 0 and not ns_list.timed_out:
            for raw_line in ns_list.stdout.splitlines():
                tokens = raw_line.strip().split()
                if not tokens:
                    continue
                ns_name = tokens[0]
                if not ns_name.startswith(prefix) or not NETNS_NAME_RE.fullmatch(ns_name):
                    continue
                if dry_run:
                    actions.append(CleanupAction("netns", ns_name, "dry-run", f"ip netns delete {ns_name}"))
                else:
                    rm_ns = sys_probe.run(["ip", "netns", "delete", ns_name], timeout=DEFAULT_TIMEOUT_SECS)
                    if rm_ns.returncode == 0 and not rm_ns.timed_out:
                        actions.append(CleanupAction("netns", ns_name, "removed"))
                    else:
                        detail = (
                            f"timeout after {DEFAULT_TIMEOUT_SECS:.0f}s"
                            if rm_ns.timed_out
                            else (rm_ns.stderr.strip() or f"exit {rm_ns.returncode}")
                        )
                        actions.append(CleanupAction("netns", ns_name, "error", detail))
        else:
            detail = (
                f"timeout after {DEFAULT_TIMEOUT_SECS:.0f}s"
                if ns_list.timed_out
                else (ns_list.stderr.strip() or f"exit {ns_list.returncode}")
            )
            actions.append(CleanupAction("netns", f"{prefix}*", "skipped", detail))

    return CleanupReport(slug=slug, dry_run=dry_run, actions=actions)


def format_cleanup_text(report: CleanupReport) -> str:
    mode = "dry-run" if report.dry_run else "cleanup"
    if not report.actions:
        return f"[{mode}] No tracked resources found for '{report.slug}'."
    lines = [f"[{mode}] Actions for '{report.slug}':"]
    for act in report.actions:
        suffix = f" ({act.detail})" if act.detail else ""
        lines.append(f"- {act.kind} `{act.target}`: {act.status}{suffix}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Helper CLI for agentic empirical research (RESEARCH.md).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_env = sub.add_parser("env", help="Probe host capabilities, tools, and discovered skills.")
    p_env.add_argument("--root", default=".", help="Workspace root directory (default: current directory).")
    p_env.add_argument("--format", choices=("md", "json"), default="md", help="Output format (default: md).")

    p_init = sub.add_parser("init", help="Scaffold project/research/<slug>/ and docs/research/<slug>.md.")
    p_init.add_argument("slug", help="Lowercase slug (^[a-z0-9][a-z0-9_-]{0,47}$).")
    p_init.add_argument("--class", dest="research_class", required=True, choices=RESEARCH_CLASSES, help="Research class.")
    p_init.add_argument("--root", default=".", help="Workspace root directory (default: current directory).")
    p_init.add_argument("--author", default=None, help="Report author (defaults to git user.name or 'agent').")
    p_init.add_argument("--env", dest="environment", default=None, help="Environment summary string.")
    p_init.add_argument("--title", default=None, help="Human-readable report title.")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing scaffold/report files.")

    p_stats = sub.add_parser("stats", help="Compute summary statistics from CSV or JSON samples.")
    p_stats.add_argument("path", help="Path to CSV or JSON samples file.")
    p_stats.add_argument("--column", default=None, help="Column/key name for multi-column CSV or JSON object arrays.")
    p_stats.add_argument("--compare", default=None, help="Optional baseline CSV/JSON file for speedup comparison.")
    p_stats.add_argument("--format", choices=("md", "json"), default="md", help="Output format (default: md).")

    p_clean = sub.add_parser("cleanup", help="Clean up scoped containers, tracked PIDs, and netns for <slug>.")
    p_clean.add_argument("slug", help="Research slug to clean up.")
    p_clean.add_argument("--root", default=".", help="Workspace root directory (default: current directory).")
    p_clean.add_argument("--dry-run", action="store_true", help="Report planned actions without executing them.")
    p_clean.add_argument("--format", choices=("text", "json"), default="text", help="Output format (default: text).")

    return parser


def main(argv: Sequence[str] | None = None, *, probe: SystemProbe | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    try:
        if args.command == "env":
            report = probe_env(Path(args.root), probe=probe)
            if args.format == "json":
                print(json.dumps(asdict(report), indent=2))
            else:
                print(format_env_md(report))
            return 0

        if args.command == "init":
            result = init_research(
                Path(args.root),
                args.slug,
                args.research_class,
                author=args.author,
                environment=args.environment,
                title=args.title,
                force=args.force,
                probe=probe,
            )
            print(f"[ok] Initialized research '{result.slug}' ({result.research_class})")
            print(f"     scratch: {result.scratch_dir}")
            print(f"     report:  {result.report_path}")
            return 0

        if args.command == "stats":
            if args.compare:
                comp = compare_stats(Path(args.path), Path(args.compare), column=args.column)
                if args.format == "json":
                    print(json.dumps(asdict(comp), indent=2))
                else:
                    print(format_stats_md(comp))
            else:
                summary = compute_stats(Path(args.path), column=args.column)
                if args.format == "json":
                    print(json.dumps(asdict(summary), indent=2))
                else:
                    print(format_stats_md(summary))
            return 0

        if args.command == "cleanup":
            report = cleanup_research(Path(args.root), args.slug, dry_run=args.dry_run, probe=probe)
            if args.format == "json":
                print(json.dumps(asdict(report), indent=2))
            else:
                print(format_cleanup_text(report))
            has_errors = any(a.status == "error" for a in report.actions)
            return 1 if has_errors else 0

    except ResearchError as exc:
        print(f"[error] {exc}", file=sys.stderr)
        return exc.exit_code

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
