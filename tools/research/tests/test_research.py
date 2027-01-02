#!/usr/bin/env python3
"""Unit tests for agentic/tools/research/research.py (stdlib unittest)."""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Sequence

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "research.py"


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


res = load_module("research_cli", SCRIPT_PATH)


class FakeProbe:
    """Deterministic SystemProbe stub with recorded calls."""

    def __init__(
        self,
        *,
        uname: tuple[str, str, str] = ("Linux", "6.6.12", "x86_64"),
        cpus: int = 8,
        kvm_exists: bool = True,
        kvm_rw: bool = True,
        binaries: dict[str, str] | None = None,
        run_map: dict[tuple[str, ...], res.CmdResult] | None = None,
        sigterm_outcomes: dict[int, str] | None = None,
        current_pid: int = 99999,
        today: str = "2027-01-02",
    ) -> None:
        self._uname = uname
        self._cpus = cpus
        self._kvm_exists = kvm_exists
        self._kvm_rw = kvm_rw
        self._binaries = dict(binaries or {})
        self._run_map = dict(run_map or {})
        self._sigterm_outcomes = dict(sigterm_outcomes or {})
        self._current_pid = current_pid
        self._today = today
        self.ran_commands: list[tuple[str, ...]] = []
        self.killed_pids: list[int] = []

    def uname(self) -> tuple[str, str, str]:
        return self._uname

    def cpu_count(self) -> int:
        return self._cpus

    def path_exists(self, path: str) -> bool:
        return self._kvm_exists if path == "/dev/kvm" else False

    def path_rw(self, path: str) -> bool:
        return self._kvm_rw if path == "/dev/kvm" else False

    def which(self, binary: str) -> str | None:
        return self._binaries.get(binary)

    def run(self, argv: Sequence[str], *, timeout: float = 5.0, cwd: Path | None = None) -> res.CmdResult:
        key = tuple(argv)
        self.ran_commands.append(key)
        if key in self._run_map:
            return self._run_map[key]
        return res.CmdResult(0, "", "")

    def send_sigterm(self, pid: int) -> str:
        self.killed_pids.append(pid)
        return self._sigterm_outcomes.get(pid, "terminated")

    def current_pid(self) -> int:
        return self._current_pid

    def today_iso(self) -> str:
        return self._today


class TestEnvProbe(unittest.TestCase):
    def test_env_discovers_tools_kvm_unshare_and_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "agentic" / "skills" / "ghidra").mkdir(parents=True)
            (root / "agentic" / "skills" / "ghidra" / "SKILL.md").write_text("---\nname: ghidra\n---\n", encoding="utf-8")
            (root / ".claude" / "skills" / "openwrt-bench").mkdir(parents=True)
            (root / ".claude" / "skills" / "openwrt-bench" / "SKILL.md").write_text("---\nname: openwrt-bench\n---\n", encoding="utf-8")
            (root / "ext_skills" / "netlab").mkdir(parents=True)
            (root / "ext_skills" / "netlab" / "SKILL.md").write_text("---\nname: netlab\n---\n", encoding="utf-8")
            (root / ".agents").mkdir()
            (root / ".agents" / "skills.json").write_text(
                json.dumps({"entries": [{"path": "ext_skills"}]}),
                encoding="utf-8",
            )

            probe = FakeProbe(
                binaries={"docker": "/usr/bin/docker", "unshare": "/usr/bin/unshare", "python3": "/usr/bin/python3"},
                run_map={("unshare", "-Urn", "true"): res.CmdResult(0, "", "")},
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["env", "--root", str(root), "--format", "json"], probe=probe)
            self.assertEqual(rc, 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(payload["kernel_release"], "6.6.12")
            self.assertTrue(payload["kvm_rw"])
            self.assertTrue(payload["unshare_userns"])
            self.assertEqual(payload["tools"]["containers_vm"]["docker"], "/usr/bin/docker")
            self.assertIsNone(payload["tools"]["containers_vm"]["vng"])
            self.assertEqual(payload["skills"], ["ghidra", "netlab", "openwrt-bench"])

    def test_env_markdown_and_timeout_edge_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            probe = FakeProbe(
                kvm_exists=True,
                kvm_rw=False,
                binaries={"unshare": "/usr/bin/unshare"},
                run_map={("unshare", "-Urn", "true"): res.CmdResult(124, "", "", timed_out=True)},
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["env", "--root", tmp, "--format", "md"], probe=probe)
            self.assertEqual(rc, 0)
            md = out.getvalue()
            self.assertIn("present (no R/W)", md)
            self.assertIn("Unprivileged `unshare -Urn`:** unavailable", md)


class TestInitResearch(unittest.TestCase):
    def test_init_scaffolds_workspace_and_clean_draft(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            probe = FakeProbe(
                binaries={"git": "/usr/bin/git"},
                run_map={("git", "-C", str(root.resolve()), "config", "user.name"): res.CmdResult(0, "Alexey\n", "")},
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["init", "nft-queue-check", "--class", "os-capability", "--root", tmp], probe=probe)
            self.assertEqual(rc, 0)

            repro = root / "project" / "research" / "nft-queue-check" / "repro.sh"
            manifest = root / "project" / "research" / "nft-queue-check" / "manifest.json"
            report = root / "docs" / "research" / "nft-queue-check.md"
            self.assertTrue((root / "project" / "research" / "nft-queue-check" / "artifacts").is_dir())
            self.assertTrue(repro.is_file())
            self.assertTrue(os.stat(repro).st_mode & stat.S_IXUSR)
            self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["class"], "os-capability")

            report_text = report.read_text(encoding="utf-8")
            self.assertIn("- **Author:** Alexey", report_text)
            self.assertIn("- **Date:** 2027-01-02", report_text)
            self.assertIn("- **Status:** active", report_text)
            self.assertIn("- **Class:** os-capability", report_text)
            self.assertIn("- **Verdict:** pending", report_text)
            self.assertIn("- **Environment:** Linux 6.6.12 (x86_64)", report_text)
            self.assertNotIn("<slug>", report_text)

    def test_init_refuses_overwrite_without_force_and_allows_with_force(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            probe = FakeProbe()
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(res.main(["init", "demo", "--class", "perf-bench", "--root", tmp], probe=probe), 0)
                self.assertEqual(res.main(["init", "demo", "--class", "perf-bench", "--root", tmp], probe=probe), 1)
                self.assertEqual(
                    res.main(["init", "demo", "--class", "perf-bench", "--root", tmp, "--author", "Bob", "--force"], probe=probe),
                    0,
                )
            self.assertIn("without --force", err.getvalue())
            self.assertIn("- **Author:** Bob", (Path(tmp) / "docs" / "research" / "demo.md").read_text(encoding="utf-8"))

    def test_init_rejects_invalid_and_traversal_slugs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for bad in ("../escape", "BadCaps", "-leading", "has space", "a" * 49):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = res.main(["init", bad, "--class", "perf-bench", "--root", tmp], probe=FakeProbe())
                self.assertEqual(rc, 2, msg=f"slug '{bad}' should fail with exit 2")


class TestStats(unittest.TestCase):
    def test_stats_csv_and_compare_happy_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base.csv"
            cand = Path(tmp) / "cand.csv"
            base.write_text("latency_ms,run\n20.0,1\n20.2,2\n19.8,3\n20.1,4\n19.9,5\n", encoding="utf-8")
            cand.write_text("latency_ms,run\n10.0,1\n10.1,2\n9.9,3\n10.0,4\n10.0,5\n", encoding="utf-8")

            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["stats", str(cand), "--column", "latency_ms", "--compare", str(base), "--format", "json"])
            self.assertEqual(rc, 0)
            data = json.loads(out.getvalue())
            self.assertEqual(data["candidate"]["n"], 5)
            self.assertAlmostEqual(data["candidate"]["median"], 10.0)
            self.assertAlmostEqual(data["speedup"], 2.0, places=3)
            self.assertAlmostEqual(data["median_delta_pct"], -50.0, places=2)
            self.assertEqual(data["candidate"]["warnings"], [])

    def test_stats_json_single_sample_and_high_cv_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            single = Path(tmp) / "one.json"
            single.write_text("[42.5]", encoding="utf-8")
            noisy = Path(tmp) / "noisy.json"
            noisy.write_text(json.dumps([{"ms": 10}, {"ms": 100}, {"ms": 12}, {"ms": 95}, {"ms": 11}]), encoding="utf-8")

            s1 = res.compute_stats(single)
            self.assertEqual(s1.n, 1)
            self.assertEqual(s1.stdev, 0.0)
            self.assertEqual(s1.p99, 42.5)
            self.assertTrue(any("Low sample size" in w for w in s1.warnings))

            s2 = res.compute_stats(noisy, column="ms")
            self.assertEqual(s2.n, 5)
            self.assertTrue(any("High dispersion" in w for w in s2.warnings))

    def test_stats_negative_cases(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / "empty.csv"
            empty.write_text("", encoding="utf-8")
            nan_csv = Path(tmp) / "nan.csv"
            nan_csv.write_text("v\n1.0\nNaN\n", encoding="utf-8")
            bool_json = Path(tmp) / "bool.json"
            bool_json.write_text("[true, 1.0]", encoding="utf-8")
            multi_csv = Path(tmp) / "multi.csv"
            multi_csv.write_text("a,b\n1,2\n3,4\n", encoding="utf-8")

            for argv in (
                ["stats", str(Path(tmp) / "missing.csv")],
                ["stats", str(empty)],
                ["stats", str(nan_csv)],
                ["stats", str(bool_json)],
                ["stats", str(multi_csv)],
                ["stats", str(multi_csv), "--column", "missing"],
            ):
                err = io.StringIO()
                with contextlib.redirect_stderr(err):
                    rc = res.main(argv)
                self.assertEqual(rc, 1, msg=f"expected failure for {argv}")


class TestCleanup(unittest.TestCase):
    def test_cleanup_dry_run_and_scoped_execution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scratch = root / "project" / "research" / "net_test"
            scratch.mkdir(parents=True)
            pids = scratch / ".pids"
            pids.write_text("# bg daemons\n1\n0\n-5\n99999\nbadpid\n12345\n12345\n23456\n", encoding="utf-8")

            cid = "a1b2c3d4e5f6"
            run_map = {
                ("docker", "ps", "-a", "-q", "--filter", "label=agentic.research=net_test"): res.CmdResult(0, f"{cid}\n", ""),
                ("docker", "rm", "-f", cid): res.CmdResult(0, f"{cid}\n", ""),
                ("ip", "netns", "list"): res.CmdResult(0, "res_net_test_r1 (id: 0)\nother_ns\nres_other_r1\n", ""),
                ("ip", "netns", "delete", "res_net_test_r1"): res.CmdResult(0, "", ""),
            }
            binaries = {"docker": "/usr/bin/docker", "ip": "/usr/sbin/ip"}

            # Dry run leaves .pids intact and performs no destructive calls
            dry_probe = FakeProbe(binaries=binaries, run_map=run_map, current_pid=99999)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["cleanup", "net_test", "--root", tmp, "--dry-run", "--format", "json"], probe=dry_probe)
            self.assertEqual(rc, 0)
            dry_data = json.loads(out.getvalue())
            self.assertTrue(dry_data["dry_run"])
            self.assertEqual(dry_probe.killed_pids, [])
            self.assertNotIn(("docker", "rm", "-f", cid), dry_probe.ran_commands)
            self.assertTrue(pids.is_file())

            # Real cleanup removes only scoped targets and skips unsafe PIDs
            real_probe = FakeProbe(
                binaries=binaries,
                run_map=run_map,
                sigterm_outcomes={12345: "terminated", 23456: "not-running"},
                current_pid=99999,
            )
            out2 = io.StringIO()
            with contextlib.redirect_stdout(out2):
                rc2 = res.main(["cleanup", "net_test", "--root", tmp, "--format", "json"], probe=real_probe)
            self.assertEqual(rc2, 0)
            self.assertEqual(real_probe.killed_pids, [12345, 23456])
            self.assertIn(("docker", "rm", "-f", cid), real_probe.ran_commands)
            self.assertIn(("ip", "netns", "delete", "res_net_test_r1"), real_probe.ran_commands)
            self.assertNotIn(("ip", "netns", "delete", "other_ns"), real_probe.ran_commands)
            self.assertFalse(pids.is_file())

    def test_cleanup_handles_missing_docker_and_ip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["cleanup", "quiet", "--root", tmp], probe=FakeProbe(binaries={}))
            self.assertEqual(rc, 0)
            self.assertIn("No tracked resources found", out.getvalue())

    def test_cleanup_retains_failed_pids_and_surfaces_netns_list_timeout(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scratch = root / "project" / "research" / "perm_test"
            scratch.mkdir(parents=True)
            pids = scratch / ".pids"
            pids.write_text("11111\n22222\n", encoding="utf-8")

            probe = FakeProbe(
                binaries={"ip": "/usr/sbin/ip"},
                run_map={("ip", "netns", "list"): res.CmdResult(124, "", "", timed_out=True)},
                sigterm_outcomes={11111: "terminated", 22222: "permission-denied: EPERM"},
            )
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = res.main(["cleanup", "perm_test", "--root", tmp, "--format", "json"], probe=probe)
            self.assertEqual(rc, 1)
            payload = json.loads(out.getvalue())
            self.assertEqual(pids.read_text(encoding="utf-8"), "22222\n")
            netns_actions = [a for a in payload["actions"] if a["kind"] == "netns"]
            self.assertEqual(len(netns_actions), 1)
            self.assertEqual(netns_actions[0]["status"], "skipped")
            self.assertIn("timeout after 5s", netns_actions[0]["detail"])


if __name__ == "__main__":
    unittest.main()
