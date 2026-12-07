"""Tests for scripts/codex_round.sh with a fake `codex` command on PATH.

The fake records the arguments of every `codex exec` call, answers `codex mcp list`, and
writes a verdict file, so the tests check the exact flags each mode passes without calling
any model. Needs bash, perl and python3, as the script itself does. From the repository root:

    python3 -m unittest discover -s skills/product-loop/tests -v
"""
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "codex_round.sh"
TOURNAMENT = SKILL.parent / "idea-tournament" / "workflow" / "tournament.js"
THREAD = "0f1e2d3c-4b5a-4968-8776-a5b4c3d2e1f0"

FAKE_CODEX = r'''#!/usr/bin/env python3
import json, os, subprocess, sys, time
log = os.environ["FAKE_CODEX_LOG"]
argv = sys.argv[1:]
if argv[:2] == ["mcp", "list"]:
    with open(log + ".mcp", "a") as handle:
        handle.write(json.dumps(argv) + "\n")
    if os.environ.get("FAKE_CODEX_MCP_FAILS"):
        sys.exit(1)
    print(os.environ.get("FAKE_CODEX_MCP", "[]"))
    sys.exit(0)
with open(log, "a") as handle:
    handle.write(json.dumps(argv) + "\n")
if os.environ.get("FAKE_CODEX_HANG"):
    # Like a shell command Codex starts: a child in a process group of its own.
    child = subprocess.Popen(["sleep", "60"], start_new_session=True)
    with open(log + ".child", "w") as handle:
        handle.write(str(child.pid))
    time.sleep(60)
sys.stdin.read()
out = argv[argv.index("-o") + 1]
with open(out, "w") as handle:
    handle.write("The plan covers demand and technology.\nVERDICT: APPROVED\n")
if "--json" in argv:
    print(json.dumps({"type": "thread.started", "thread_id": os.environ.get("FAKE_CODEX_THREAD", "")}))
'''

MCP_LIST = json.dumps([
    {"name": "alpha", "enabled": True},
    {"name": "beta-2", "enabled": True},
    {"name": "gamma", "enabled": False},
])


def contains(seq, sub):
    return any(seq[i:i + len(sub)] == sub for i in range(len(seq) - len(sub) + 1))


def tournament_isolation():
    """idea-tournament's CODEX_ISOLATION string, split as the shell splits it."""
    text = TOURNAMENT.read_text(encoding="utf-8")
    match = re.search(r'^const CODEX_ISOLATION = "((?:[^"\\]|\\.)*)"', text, re.M)
    return shlex.split(match.group(1).replace('\\"', '"'))


class CodexRoundTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="codex-round-test-"))
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        fake = self.bin / "codex"
        fake.write_text(FAKE_CODEX, encoding="utf-8")
        fake.chmod(fake.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        self.log = self.tmp / "exec.log"
        self.codex_home = self.tmp / "codex-home"
        self.codex_home.mkdir()
        self.run = self.tmp / "run"
        self.run.mkdir()
        (self.run / "PLAN.md").write_text("# Plan\nBuild the checklist.\n", encoding="utf-8")
        (self.run / "prompt.md").write_text("Review PLAN.md.\n", encoding="utf-8")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def env(self, **extra):
        env = dict(os.environ, PATH="%s%s%s" % (self.bin, os.pathsep, os.environ.get("PATH", "")),
                   FAKE_CODEX_LOG=str(self.log), FAKE_CODEX_MCP=MCP_LIST, FAKE_CODEX_THREAD=THREAD,
                   CODEX_HOME=str(self.codex_home))
        env.pop("PL_CODEX_EFFORT", None)
        env.pop("PL_CODEX_MODEL", None)
        env.pop("PL_CODEX_TIMEOUT", None)
        env.update(extra)
        return env

    def call(self, *args, **extra):
        return subprocess.run(["bash", str(SCRIPT), *map(str, args)], capture_output=True, text=True,
                              env=self.env(**extra), timeout=90)

    def exec_calls(self):
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    def assert_isolated(self, argv):
        self.assertTrue(contains(argv, tournament_isolation()), argv)
        self.assertTrue(contains(argv, ["-c", "mcp_servers.alpha.enabled=false"]), argv)
        self.assertTrue(contains(argv, ["-c", "mcp_servers.beta-2.enabled=false"]), argv)
        self.assertFalse(any("gamma" in arg for arg in argv), argv)
        self.assertNotIn("-m", argv)
        self.assertNotIn("--model", argv)
        self.assertEqual(argv[-1], "-")

    def test_start_runs_read_only_and_isolated(self):
        result = self.call("start", self.run, "prompt.md", 1)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        last = result.stdout.strip().splitlines()[-1]
        self.assertRegex(last, r"^OK round=1 verdict=APPROVED thread=%s sha256=[0-9a-f]{12} time=\d+s$" % THREAD)
        self.assertEqual((self.run / ".codex" / "thread.txt").read_text().strip(), THREAD)
        self.assertIn("MCP servers off: alpha beta-2", result.stdout)
        [argv] = self.exec_calls()
        self.assertEqual(argv[:3], ["exec", "-s", "read-only"])
        self.assertIn("--json", argv)
        self.assertNotIn("--ephemeral", argv)
        self.assert_isolated(argv)

    def test_resume_cannot_take_s_so_it_sets_the_sandbox_in_config(self):
        result = self.call("resume", self.run, THREAD, "prompt.md", 2)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout.strip().splitlines()[-1], r"^OK round=2 verdict=APPROVED thread=%s " % THREAD)
        [argv] = self.exec_calls()
        self.assertEqual(argv[:3], ["exec", "resume", THREAD])
        self.assertTrue(contains(argv, ["-c", 'sandbox_mode="read-only"']), argv)
        self.assertNotIn("-s", argv)
        self.assert_isolated(argv)

    def test_once_is_ephemeral_and_isolated(self):
        result = self.call("once", self.run, "prompt.md", "out/answer.txt")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertRegex(result.stdout.strip().splitlines()[-1], r"^OK round=once verdict=APPROVED thread=none ")
        [argv] = self.exec_calls()
        self.assertEqual(argv[:3], ["exec", "-s", "read-only"])
        self.assertIn("--ephemeral", argv)
        self.assertNotIn("--json", argv)
        self.assert_isolated(argv)
        self.assertTrue((self.run / "out" / "answer.txt").is_file())

    def test_effort_is_passed_only_when_set(self):
        self.call("once", self.run, "prompt.md", "a.txt", PL_CODEX_EFFORT="low")
        self.call("once", self.run, "prompt.md", "b.txt")
        with_effort, without = self.exec_calls()
        self.assertTrue(contains(with_effort, ["-c", 'model_reasoning_effort="low"']), with_effort)
        self.assertFalse(any(arg.startswith("model_reasoning_effort") for arg in without), without)

    def test_model_is_passed_only_when_set(self):
        self.call("once", self.run, "prompt.md", "a.txt", PL_CODEX_MODEL="some-model-1.2")
        self.call("once", self.run, "prompt.md", "b.txt")
        with_model, without = self.exec_calls()
        self.assertTrue(contains(with_model, ["-m", "some-model-1.2"]), with_model)
        self.assertEqual(with_model[-1], "-")
        self.assertNotIn("-m", without)

    def test_a_model_name_with_other_characters_is_refused_before_any_call(self):
        result = self.call("once", self.run, "prompt.md", "a.txt", PL_CODEX_MODEL="bad name; rm -rf x")
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("PL_CODEX_MODEL", result.stderr)
        self.assertEqual(self.exec_calls(), [])

    def test_the_server_list_falls_back_to_config_section_names(self):
        (self.codex_home / "config.toml").write_text(
            'model = "example"\n[mcp_servers.alpha]\ncommand = "a"\n[mcp_servers.beta-2]\ncommand = "b"\n',
            encoding="utf-8")
        result = self.call("once", self.run, "prompt.md", "a.txt", FAKE_CODEX_MCP_FAILS="1")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        [argv] = self.exec_calls()
        self.assertTrue(contains(argv, ["-c", "mcp_servers.alpha.enabled=false"]), argv)
        self.assertTrue(contains(argv, ["-c", "mcp_servers.beta-2.enabled=false"]), argv)

    def test_a_server_name_that_cannot_be_turned_off_stops_the_round(self):
        bad = json.dumps([{"name": "my.server", "enabled": True}])
        result = self.call("once", self.run, "prompt.md", "a.txt", FAKE_CODEX_MCP=bad)
        self.assertEqual(result.returncode, 1)
        last = result.stdout.strip().splitlines()[-1]
        self.assertTrue(last.startswith("FAILED round=once reason=the Codex MCP server 'my.server' cannot be turned off"), last)
        self.assertEqual(self.exec_calls(), [])

    def test_a_malformed_thread_id_is_refused_before_any_call(self):
        result = self.call("resume", self.run, "not-a-uuid", "prompt.md", 2)
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAILED round=2 reason=malformed thread id", result.stdout)
        self.assertEqual(self.exec_calls(), [])

    def test_the_watchdog_stops_codex_and_the_processes_it_started(self):
        started = time.monotonic()
        result = self.call("once", self.run, "prompt.md", "a.txt", PL_CODEX_TIMEOUT="2", FAKE_CODEX_HANG="1")
        self.assertEqual(result.returncode, 124, result.stdout + result.stderr)
        self.assertRegex(result.stdout.strip().splitlines()[-1], r"^TIMEOUT round=once after=\d+s$")
        self.assertLess(time.monotonic() - started, 30)
        child = int(Path(str(self.log) + ".child").read_text())
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            try:
                os.kill(child, 0)
            except ProcessLookupError:
                return
            state = subprocess.run(["ps", "-o", "stat=", "-p", str(child)], capture_output=True, text=True).stdout
            if state.strip().startswith("Z"):
                return
            time.sleep(0.2)
        self.fail("the child that the fake codex started is still running")

    def test_isolation_matches_idea_tournament(self):
        flags = tournament_isolation()
        self.assertIn("--ignore-rules", flags)
        for feature in ("plugins", "apps", "image_generation", "hooks"):
            self.assertTrue(contains(flags, ["--disable", feature]), feature)
        for setting in ("skills.include_instructions=false", "notify=[]", 'shell_environment_policy.inherit="core"'):
            self.assertTrue(contains(flags, ["-c", setting]), setting)


if __name__ == "__main__":
    unittest.main()
