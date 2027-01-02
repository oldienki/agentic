#!/usr/bin/env python3
"""Unit tests for agentic/scripts/agentic-lint.py (stdlib unittest)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "agentic-lint.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


lint = load_module("agentic_lint_cli", SCRIPT_PATH)

NOW = datetime(2026, 12, 31, 12, 0, tzinfo=timezone.utc)


def proposal_text(status: str = "created", record: str = "", extra: str = "") -> str:
    sections = "\n".join(f"## {i}. {name}\n\nText.\n" for i, name in enumerate(lint.PROPOSAL_SECTIONS, 1))
    return (
        "# Architecture Proposal: Demo\n\n"
        "- **Author:** tester\n"
        "- **Created:** 2026-12-01\n"
        f"- **Status:** {status}\n\n"
        f"{extra}\n{sections}\n{record}"
    )


def plan_text(status: str = "active", branch: str = "main", base: str = "", risk: str = "normal",
              verification: str = "fast", updated: str = "2026-12-30T10:00:00Z", minor: bool = True,
              tier: str | None = "auto") -> str:
    names = lint.PLAN_SECTIONS_MINOR if minor else lint.PLAN_SECTIONS_STANDARD
    sections = "\n".join(f"## {i}. {name}\n\nText.\n" for i, name in enumerate(names, 1))
    resolved_tier = ("minor" if minor else "standard") if tier == "auto" else tier
    tier_line = f"- **Tier:** `{resolved_tier}`\n" if resolved_tier is not None else ""
    return (
        "> **Note:** This plan is executed according to [WORKFLOW.md](agentic/WORKFLOW.md).\n\n"
        f"- **Branch:** `{branch}`\n"
        f"- **Base Commit:** `{base}`\n"
        "- **Owner:** tester\n"
        f"- **Status:** `{status}`\n"
        f"{tier_line}"
        f"- **Risk Tier:** `{risk}`\n"
        f"- **Verification Tier:** `{verification}`\n"
        f"- **Last Update:** {updated}\n\n"
        "# Plan: Demo\n\n"
        f"{sections}"
    )


SKETCH = (
    "# Design Sketch: Demo\n\n"
    "- **Author:** tester\n- **Created:** 2026-12-01\n- **Updated:** 2026-12-02\n- **Status:** active\n\n"
    + "\n".join(f"## {i}. {name}\n\nText.\n" for i, name in enumerate(lint.SKETCH_SECTIONS, 1))
)


class Repo:
    """A throwaway git repository with helpers to write files and commit."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "t")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", "-C", str(self.root), *args], check=True,
                              capture_output=True, text=True).stdout.strip()

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def commit(self, msg: str = "c") -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "--short", "HEAD")


class LintTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.repo = Repo(Path(self._tmp.name))
        self.repo.write("src/app.py", "print('hi')\n")
        self.repo.write("README.md", "# Demo\n")
        self.base = self.repo.commit("init")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_lint(self, only=lint.CHECKS):
        return lint.Linter(self.repo.root, now=NOW).run(tuple(only))

    def messages(self, findings, level=None):
        return [f"{f.check}: {f.message}" for f in findings if level is None or f.level == level]

    def validated_proposal(self, extra: str = "Touches `src/app.py`.") -> Path:
        body = proposal_text(extra=extra)
        path = self.repo.write("docs/proposals/demo.md", body)
        sha = lint.proposal_fingerprint(body)
        rev = self.repo.git("rev-parse", "--short", "HEAD")
        record = f"## Validation Record\n\n- **Validated:** 2026-12-30 @ `{rev}` (body `sha256:{sha}`)\n"
        path.write_text(body + "\n" + record, encoding="utf-8")
        self.repo.commit("add proposal")
        return path


TEMPLATES = SCRIPT_PATH.parent.parent / "templates"


class TestTemplatesMatchLinter(unittest.TestCase):
    """The linter's section lists and the templates/ files must stay in sync."""

    def sections(self, name: str) -> tuple[str, ...]:
        lines = (TEMPLATES / name).read_text(encoding="utf-8").splitlines()
        return tuple(n for n in lint.headings(lines) if n != lint.VALIDATION_HEADING.lower())

    def test_proposal_template(self) -> None:
        self.assertEqual(self.sections("proposal.md"), tuple(n.lower() for n in lint.PROPOSAL_SECTIONS))

    def test_plan_template(self) -> None:
        self.assertEqual(self.sections("plan.md"), tuple(n.lower() for n in lint.PLAN_SECTIONS_STANDARD))
        fields = lint.header_fields((TEMPLATES / "plan.md").read_text(encoding="utf-8").splitlines())
        self.assertEqual(tuple(fields), lint.PLAN_FIELDS)

    def test_sketch_template(self) -> None:
        self.assertEqual(self.sections("sketch.md"), tuple(n.lower() for n in lint.SKETCH_SECTIONS))

    def test_research_template(self) -> None:
        self.assertEqual(self.sections("research.md"), tuple(n.lower() for n in lint.RESEARCH_SECTIONS))
        fields = lint.header_fields((TEMPLATES / "research.md").read_text(encoding="utf-8").splitlines())
        self.assertEqual(tuple(fields), lint.RESEARCH_FIELDS)


class TestHappyPath(LintTestCase):
    def test_conforming_project_has_no_findings(self) -> None:
        self.validated_proposal()
        self.repo.write("docs/SKETCH.md", SKETCH)
        self.repo.write(
            "docs/ARCHITECTURE.md",
            f"<!-- Generated: 2026-12-30 | Base commit: {self.base} -->\n\n"
            "Implemented in `abc1234`. Proposals live in `docs/proposals/done/`.\n",
        )
        self.repo.write(
            "docs/upstream/demo-fix.md",
            "# Feature Request: Demo\n\n"
            "- **Author:** tester\n- **Date:** 2026-12-30\n- **Status:** draft\n"
            "- **Upstream:** `demo` (https://example.invalid/demo, version `1.0.0`)\n"
            "- **Request class:** defect\n- **Downstream workaround:** none\n\n"
            + "\n".join(f"## {i}. {name}\n\nText.\n" for i, name in enumerate(lint.UPSTREAM_SECTIONS, 1)),
        )
        self.repo.write("project/PLAN_demo.md", plan_text(base=self.base))
        self.repo.write("docs/proposals/done/261230_old.md",
                        proposal_text(status="implemented").replace("- **Status:** implemented",
                                                                    "- **Status:** implemented\n- **Implemented:** 2026-12-30"))
        self.assertEqual(self.messages(self.run_lint()), [])

    def test_cli_json_format_output(self) -> None:
        self.repo.write("docs/proposals/demo.md", proposal_text())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = lint.main(["check", "--root", str(self.repo.root), "--format", "json"])
        self.assertEqual(rc, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["errors"], 0)
        self.assertEqual(payload["warnings"], 1)
        self.assertEqual(payload["findings"][0]["check"], "validation")

    def test_fingerprint_ignores_validation_record_and_trailing_spaces(self) -> None:
        body = proposal_text()
        with_record = body + "\n## Validation Record\n\n- **Validated:** 2026-12-30\n"
        self.assertEqual(lint.proposal_fingerprint(body), lint.proposal_fingerprint(with_record))
        self.assertEqual(lint.proposal_fingerprint(body), lint.proposal_fingerprint(body.replace("Text.", "Text.   ")))

    def test_cli_fingerprint_prints_value(self) -> None:
        path = self.repo.write("docs/proposals/demo.md", proposal_text())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = lint.main(["fingerprint", str(path)])
        self.assertEqual(rc, 0)
        self.assertEqual(out.getvalue().strip(), f"sha256:{lint.proposal_fingerprint(proposal_text())}")


class TestEdgeCases(LintTestCase):
    def test_proposal_link_inside_code_fence_is_ignored(self) -> None:
        self.repo.write("docs/guide.md", "```bash\ncat docs/proposals/demo.md\n```\n")
        self.assertEqual(self.messages(self.run_lint(["doc-links"])), [])

    def test_plan_stale_threshold(self) -> None:
        fresh = (NOW - timedelta(days=13)).isoformat()
        old = (NOW - timedelta(days=15)).isoformat()
        self.repo.write("project/PLAN_fresh.md", plan_text(base=self.base, updated=fresh, branch="main"))
        self.assertEqual(self.messages(self.run_lint(["plans"])), [])
        self.repo.write("project/PLAN_fresh.md", plan_text(base=self.base, updated=old, branch="main"))
        self.assertIn("not updated for more than 14 days", " ".join(self.messages(self.run_lint(["plans"]), "warning")))

    def test_high_risk_plan_requires_standard_sections(self) -> None:
        self.repo.write("project/PLAN_risky.md",
                        plan_text(base=self.base, risk="high:security", verification="dependency", minor=True, tier="standard"))
        errors = self.messages(self.run_lint(["plans"]), "error")
        self.assertIn("plans: missing section 'Scope'", errors)

    def test_legacy_plan_without_tier_warns_and_detects_missing_scope(self) -> None:
        # Legacy standard plan missing Tier and accidentally missing Scope, but having Acceptance Criteria
        text = plan_text(base=self.base, minor=False, tier=None).replace("## 2. Scope\n\nText.\n", "")
        self.repo.write("project/PLAN_legacy.md", text)
        findings = self.run_lint(["plans"])
        warnings = self.messages(findings, "warning")
        errors = self.messages(findings, "error")
        self.assertTrue(any("missing metadata field 'Tier'" in w for w in warnings))
        self.assertIn("plans: missing section 'Scope'", errors)

    def test_line_and_column_citations_track_validation_staleness(self) -> None:
        self.validated_proposal(extra="Inspect `src/app.py:42`, `src/app.py:10-20`, `src/app.py:10:5`, and `http://example.com:8080/x`.")
        self.repo.write("src/app.py", "print('updated')\n")
        self.repo.commit("update app")
        warnings = " ".join(self.messages(self.run_lint(["validation"]), "warning"))
        self.assertIn("1 commit(s) changed referenced files", warnings)

    def test_docs_dir_reference_does_not_self_invalidate_proposal(self) -> None:
        self.validated_proposal(extra="Updates files under `docs/` and `src/app.py`.")
        self.assertEqual(self.messages(self.run_lint(["validation"])), [])

    def test_file_relative_link_in_proposal_tracks_staleness(self) -> None:
        self.validated_proposal(extra="See [app](../../src/app.py#L1).")
        self.repo.write("src/app.py", "print('v2')\n")
        self.repo.commit("update app")
        warnings = " ".join(self.messages(self.run_lint(["validation"]), "warning"))
        self.assertIn("1 commit(s) changed referenced files", warnings)

    def test_nested_four_backtick_fence_ignores_inner_proposal_link(self) -> None:
        self.repo.write("docs/guide.md", "````markdown\n```text\ndocs/proposals/demo.md\n```\n````\n")
        self.assertEqual(self.messages(self.run_lint(["doc-links"])), [])

    def test_architecture_commit_lag_is_not_warned(self) -> None:
        self.repo.write("docs/ARCHITECTURE.md", f"<!-- Generated: 2026-12-30 | Base commit: {self.base} -->\n")
        self.assertEqual(self.messages(self.run_lint(["architecture"])), [])
        for i in range(25):
            self.repo.write("src/app.py", f"print({i})\n")
            self.repo.commit(f"c{i}")
        self.assertEqual(self.messages(self.run_lint(["architecture"])), [])

        self.repo.write("docs/ARCHITECTURE.md", "<!-- Generated: 2026-12-30 | Base commit: deadbeef -->\n")
        warnings = " ".join(self.messages(self.run_lint(["architecture"]), "warning"))
        self.assertIn("not found", warnings)

    def test_archive_prefix_mismatch_is_warning(self) -> None:
        self.repo.write("docs/proposals/done/261201_old.md",
                        proposal_text(status="implemented").replace("- **Status:** implemented",
                                                                    "- **Status:** implemented\n- **Implemented:** 2026-12-30"))
        findings = self.run_lint(["proposals"])
        self.assertEqual([f.level for f in findings], ["warning"])

    def test_done_plans_are_not_linted(self) -> None:
        self.repo.write("project/DONE_old.md", "no metadata at all\n")
        self.assertEqual(self.messages(self.run_lint(["plans"])), [])


class TestNegativeCases(LintTestCase):
    def test_doc_link_to_proposal_is_error(self) -> None:
        self.repo.write("docs/ARCHITECTURE.md", "See [the proposal](proposals/demo.md).\n")
        self.repo.write("README.md", "Details: docs/proposals/done/261230_x.md\n")
        errors = self.messages(self.run_lint(["doc-links"]), "error")
        self.assertEqual(len(errors), 2)

    def test_incomplete_active_proposal(self) -> None:
        self.repo.write("docs/proposals/bad.md", "# Architecture Proposal: Bad\n\n- **Status:** implemented\n\n## 1. Summary\n")
        errors = self.messages(self.run_lint(["proposals"]), "error")
        self.assertIn("proposals: missing header field 'Author'", errors)
        self.assertTrue(any("must have Status 'created'" in e for e in errors))
        self.assertIn("proposals: missing section 'Testing Strategy'", errors)

    def test_unvalidated_proposal_warns(self) -> None:
        self.repo.write("docs/proposals/demo.md", proposal_text())
        self.assertIn("no '## Validation Record'", " ".join(self.messages(self.run_lint(["validation"]), "warning")))

    def test_proposal_edited_after_validation_warns(self) -> None:
        path = self.validated_proposal()
        path.write_text(path.read_text().replace("## 1. Summary\n\nText.", "## 1. Summary\n\nChanged."), encoding="utf-8")
        self.assertIn("proposal text changed since validation", " ".join(self.messages(self.run_lint(["validation"]))))

    def test_code_change_after_validation_warns(self) -> None:
        self.validated_proposal()
        self.repo.write("src/app.py", "print('changed')\n")
        self.repo.commit("change app")
        warnings = " ".join(self.messages(self.run_lint(["validation"]), "warning"))
        self.assertIn("1 commit(s) changed referenced files", warnings)

    def test_unrelated_change_after_validation_is_clean(self) -> None:
        self.validated_proposal()
        self.repo.write("other.txt", "x\n")
        self.repo.commit("unrelated")
        self.assertEqual(self.messages(self.run_lint(["validation"])), [])

    def test_two_active_plans_on_one_branch(self) -> None:
        self.repo.write("project/PLAN_a.md", plan_text(base=self.base))
        self.repo.write("project/PLAN_b.md", plan_text(base=self.base))
        self.repo.write("project/PLAN_c.md", plan_text(base=self.base, status="paused"))
        errors = [m for m in self.messages(self.run_lint(["plans"]), "error") if "more than one active" in m]
        self.assertEqual(len(errors), 2)

    def test_plan_metadata_errors(self) -> None:
        self.repo.write("project/PLAN_bad.md",
                        plan_text(base="deadbee", status="running", risk="high:security", verification="fast",
                                  updated="yesterday", branch="gone", minor=False))
        found = self.messages(self.run_lint(["plans"]))
        joined = " ".join(found)
        for expected in ("unknown Status 'running'", "needs Verification Tier 'dependency'",
                         "Last Update must be an ISO 8601", "Base Commit deadbee not found", "branch 'gone' does not exist"):
            self.assertIn(expected, joined)

    def test_plan_tier_errors(self) -> None:
        self.repo.write("project/PLAN_bad_tier.md", plan_text(base=self.base, tier="huge"))
        self.repo.write("project/PLAN_high_minor.md",
                        plan_text(base=self.base, risk="high:security", verification="dependency", minor=True, tier="minor"))
        text = plan_text(base=self.base, minor=False, tier="standard").replace("## 2. Scope\n\nText.\n", "")
        self.repo.write("project/PLAN_no_scope.md", text)
        errors = " ".join(self.messages(self.run_lint(["plans"]), "error"))
        self.assertIn("Tier must be 'standard' or 'minor'", errors)
        self.assertIn("a high-risk plan cannot use Tier 'minor'", errors)
        self.assertIn("missing section 'Scope'", errors)

    def test_placeholder_sketch_architecture_and_upstream_errors(self) -> None:
        self.repo.write("docs/proposals/demo.md", proposal_text().replace("tester", "<name or agent session>"))
        self.repo.write("docs/sketches/Bad-Name.md", SKETCH.replace("2026-12-01", "not-a-date").replace("- **Author:** tester\n", ""))
        self.repo.write("docs/ARCHITECTURE.md", "# Arch without header\n")
        self.repo.write(
            "docs/upstream/bad.md",
            "# Feature Request: Bad\n\n- **Author:** <you>\n- **Date:** nope\n- **Status:** open\n"
            "- **Upstream:** foo\n- **Request class:** wish\n\n## 1. Summary\n",
        )
        findings = self.run_lint(["proposals", "sketches", "architecture", "upstream"])
        msgs = " ".join(self.messages(findings))
        for expected in (
            "unfilled placeholder",
            "missing header field 'Author'",
            "Created must be an ISO 8601 date",
            "sketch file name should be snake_case",
            "missing '<!-- Generated:",
            "Date must be an ISO 8601 date",
            "Status must be one of",
            "Request class must be one of",
            "missing section 'References'",
        ):
            self.assertIn(expected, msgs)

    def test_research_reports_triad_and_doc_links(self) -> None:
        sections = "\n".join(f"## {i}. {name}\n\nText.\n" for i, name in enumerate(lint.RESEARCH_SECTIONS, 1))
        valid_active = (
            "# Research Report: Active Probe\n\n"
            "- **Author:** tester\n- **Date:** 2027-01-02\n- **Status:** active\n"
            "- **Class:** os-capability\n- **Verdict:** pending\n- **Environment:** Linux 6.8 (x86_64)\n\n"
            f"{sections}"
        )
        valid_concluded = valid_active.replace("active", "concluded", 1).replace("pending", "conditional", 1)
        self.repo.write("docs/research/active-probe.md", valid_active)
        self.repo.write("docs/research/done_probe.md", valid_concluded)
        self.assertEqual(self.run_lint(["research", "doc-links"]), [])

        # Edge/negative: concluded with pending verdict, bad filename, bad enums, placeholders, missing section, proposal link
        bad_report = (
            "# Research Report: Bad\n\n"
            "- **Author:** <you>\n- **Date:** nope\n- **Status:** concluded\n"
            "- **Class:** magic\n- **Verdict:** pending\n\n"
            "See [prop](../proposals/demo.md).\n\n"
            "## 1. Question and Hypothesis\n"
        )
        self.repo.write("docs/research/Bad-Report.md", bad_report)
        msgs = " ".join(self.messages(self.run_lint(["research", "doc-links"])))
        for expected in (
            "research: research report file name should be lowercase slug",
            "research: missing header field 'Environment'",
            "research: Date must be an ISO 8601 date",
            "research: Class must be one of",
            "research: Verdict must be one of",
            "research: header field 'Author' still contains an unfilled placeholder",
            "research: missing section 'Reproduction'",
            "doc-links: documentation points at a proposal",
        ):
            self.assertIn(expected, msgs)

    def test_research_init_output_passes_strict_lint(self) -> None:
        research_mod = load_module("research_cli_for_lint_test", SCRIPT_PATH.parent.parent / "tools" / "research" / "research.py")
        research_mod.init_research(
            self.repo.root,
            "fresh-spike",
            "feasibility-spike",
            author="tester",
            environment="Linux 6.8 (x86_64)",
        )
        self.assertEqual(self.run_lint(["research", "doc-links"]), [])

    def test_cli_exit_codes(self) -> None:
        self.repo.write("docs/proposals/demo.md", proposal_text())  # only a validation warning
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            self.assertEqual(lint.main(["--root", str(self.repo.root)]), 0)
            self.assertEqual(lint.main(["check", "--root", str(self.repo.root), "--strict"]), 1)
            self.assertEqual(lint.main(["check", "--root", str(self.repo.root), "--only", "nope"]), 2)
            self.assertEqual(lint.main(["fingerprint", str(self.repo.root / "missing.md")]), 2)


class TestSelfLinter(unittest.TestCase):
    def test_live_agentic_repo_passes_self_check(self) -> None:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = lint.main(["--self", "--strict"])
        self.assertEqual(rc, 0, msg=out.getvalue())

    def test_self_linter_detects_all_failure_modes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "AGENTS.md").write_text("# Router\n", encoding="utf-8")
            (root / "DOC.md").write_text(
                "Broken [link](missing.md) and inline `[ok](ignored.md)`.\n```bash\necho unclosed\n",
                encoding="utf-8",
            )
            (root / "skills" / "demo").mkdir(parents=True)
            (root / "skills" / "demo" / "SKILL.md").write_text(
                "---\nname: wrong\ndescription: >-\n  \n---\n# Demo\n",
                encoding="utf-8",
            )
            (root / "lang" / "x" / "review_roles").mkdir(parents=True)
            (root / "lang" / "x" / "REVIEW.md").write_text(
                "# X\nUses `agentic/lang/x/review_roles/missing.md`.\n",
                encoding="utf-8",
            )
            (root / "lang" / "x" / "review_roles" / "bad.md").write_text(
                "## Role Guideline: Bad\n\n## Persona & Mindset\n",
                encoding="utf-8",
            )
            (root / "templates").mkdir()
            (root / "templates" / "plan.md").write_text("# Broken template\n", encoding="utf-8")

            findings = lint.SelfLinter(root).run()
            msgs = " ".join(f"{f.check}: {f.message}" for f in findings)
            for expected in (
                "self-fences: unclosed fenced code block",
                "self-links: broken relative link 'missing.md'",
                "self-skills: frontmatter name 'wrong'",
                "self-skills: frontmatter description is empty",
                "self-skills: skill 'demo' is not registered in AGENTS.md",
                "self-reviews: language REVIEW.md must reference '../../REVIEW.md'",
                "self-reviews: referenced role file not found",
                "self-reviews: role file must define the 5 canonical '###' sections",
                "self-templates: missing template 'proposal.md'",
                "self-templates: missing template 'research.md'",
                "self-templates: plan template header fields",
            ):
                self.assertIn(expected, msgs)
            self.assertNotIn("ignored.md", msgs)


if __name__ == "__main__":
    unittest.main()
