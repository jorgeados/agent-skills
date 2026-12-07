"""Tests for scripts/state.py, the only writer of a product-loop run's gate log.

Each test runs state.py through its command line in a temporary run folder, with the clock
fixed by the script's own test hooks (PRODUCT_LOOP_NOW and PRODUCT_LOOP_TODAY).
Standard library only; no network and no model calls. From the repository root:

    python3 -m unittest discover -s skills/product-loop/tests -v
"""
import hashlib
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
STATE = SKILL / "scripts" / "state.py"
NOW = "2026-01-02T03:04"
LOG_START, LOG_END = "<!-- gate-log:start -->", "<!-- gate-log:end -->"
THREAD = "0f1e2d3c-4b5a-4968-8776-a5b4c3d2e1f0"


def run_state(*args):
    env = dict(os.environ, PRODUCT_LOOP_NOW=NOW, PRODUCT_LOOP_TODAY=NOW[:10])
    return subprocess.run([sys.executable, "-I", str(STATE), *map(str, args)],
                          capture_output=True, text=True, env=env, timeout=60)


def load_state_module():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("product_loop_state", STATE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalized_sha256(data):
    """The hash state.py documents: LF line ends, no trailing spaces, one final newline."""
    text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
    text = "\n".join(line.rstrip() for line in text.split("\n")).rstrip("\n") + "\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class RunFolder(unittest.TestCase):
    """A fresh run folder per test, created with `state.py init`."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="product-loop-test-")
        self.run = os.path.join(self.tmp, "run")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def init(self, slug="deposit-disputes"):
        return run_state("init", self.run, "--slug", slug, "--mode", "full", "--entry", "problem",
                         "--research", "standard")

    def state_text(self):
        return Path(self.run, "STATE.md").read_text(encoding="utf-8")

    def fill_kickoff(self):
        """Replace the TODO placeholders that step 0's exit check refuses."""
        text = self.state_text()
        swaps = [
            ("TODO <problem>; who has it; what done means.",
             "Renters lose deposit money to cleaning deductions; students in shared flats; a tested plan."),
            ("TODO <user idea or none>", "none"),
            ("Stage: TODO <pre-product|users|paying>", "Stage: pre-product"),
            ("TODO cross-lab CLIs <yes|no> · hosted search <yes|no>", "cross-lab CLIs yes · hosted search yes"),
            ("-->\nTODO\n", "-->\nHARD: no physical hardware\n"),
        ]
        for old, new in swaps:
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        Path(self.run, "STATE.md").write_text(text, encoding="utf-8")

    def record(self, step, status, by, quote=None, note="test", *extra):
        args = ["record", self.run, "--step", step, "--status", status, "--by", by, "--note", note]
        if quote is not None:
            args += ["--quote", quote]
        return run_state(*args, *extra)

    def gate_lines(self):
        text = self.state_text()
        inside = text[text.index(LOG_START):text.index(LOG_END)]
        return [line for line in inside.splitlines() if line.startswith("GATE ")]


class InitTests(RunFolder):
    def test_init_writes_state_with_an_empty_gate_log(self):
        result = self.init()
        self.assertEqual(result.returncode, 0, result.stdout)
        text = self.state_text()
        self.assertIn("# product-loop: deposit-disputes", text)
        self.assertLess(text.index(LOG_START), text.index(LOG_END))
        self.assertEqual(self.gate_lines(), [])

    def test_a_second_init_is_refused(self):
        self.init()
        before = self.state_text()
        result = self.init()
        self.assertEqual(result.returncode, 1)
        self.assertIn("already exists", result.stdout)
        self.assertEqual(self.state_text(), before)

    def test_a_bad_slug_is_refused(self):
        result = self.init(slug="Deposit_Disputes")
        self.assertEqual(result.returncode, 1)
        self.assertIn("is not 2 to 8 lowercase kebab-case words", result.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.run, "STATE.md")))

    def test_status_after_init_names_step_0(self):
        self.init()
        result = run_state("status", self.run)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("NEXT: 0 (", result.stdout)
        self.assertIn("references/steps/0-kickoff.md", result.stdout)


class GateTests(RunFolder):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.init().returncode, 0)

    def test_step_0_is_refused_while_the_kickoff_holds_todo(self):
        result = self.record("0", "passed", "human", "Yes, start.")
        self.assertEqual(result.returncode, 1)
        self.assertIn("refused: exit check 0: STATE.md Brief line still holds TODO", result.stdout)
        self.assertEqual(self.gate_lines(), [])

    def test_a_mandatory_gate_needs_the_user_and_a_quote(self):
        self.fill_kickoff()
        result = self.record("0", "passed", "claude", "Yes, start.")
        self.assertEqual(result.returncode, 1)
        self.assertIn("step 0 is a mandatory gate: a passed record needs --by human (not claude)", result.stdout)
        result = self.record("0", "passed", "human", None)
        self.assertEqual(result.returncode, 1)
        self.assertIn("a passed record needs the user's fresh words in --quote", result.stdout)
        self.assertEqual(self.gate_lines(), [])

    def test_a_recorded_gate_lands_inside_the_log_markers(self):
        self.fill_kickoff()
        result = self.record("0", "passed", "human", "Yes, start with the full mode.", "kickoff done")
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("recorded step 0 passed", result.stdout)
        self.assertIn("NEXT: 1", result.stdout)
        lines = self.gate_lines()
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].startswith("GATE step=0 status=passed by=human at=%s " % NOW), lines[0])
        self.assertIn("quote='Yes, start with the full mode.'", lines[0])
        self.assertIn("note='kickoff done'", lines[0])

    def test_the_gate_log_only_grows(self):
        self.fill_kickoff()
        self.assertEqual(self.record("0", "passed", "human", "Yes, start.").returncode, 0)
        first = self.gate_lines()
        result = self.record("1", "running", "claude", None, "researchers started")
        self.assertEqual(result.returncode, 0, result.stdout)
        lines = self.gate_lines()
        self.assertEqual(len(lines), 2)
        self.assertEqual(lines[0], first[0])
        self.assertTrue(lines[1].startswith("GATE step=1 status=running by=claude"), lines[1])
        self.assertIn("| 1 | Problem evidence | running |", self.state_text())

    def test_a_changed_input_makes_its_step_stale(self):
        self.fill_kickoff()
        notes = Path(self.run, "notes.md")
        notes.write_text("first version\n", encoding="utf-8")
        result = self.record("0", "passed", "human", "Yes, start.", "kickoff", "--in", "notes.md")
        self.assertEqual(result.returncode, 0, result.stdout)
        old = normalized_sha256(b"first version\n")[:12]
        self.assertIn("in=notes.md#%s" % old, self.gate_lines()[0])
        notes.write_text("second version\n", encoding="utf-8")
        new = normalized_sha256(b"second version\n")[:12]
        result = run_state("status", self.run)
        self.assertIn("stale:", result.stdout)
        self.assertIn("0: notes.md changed (%s -> %s)" % (old, new), result.stdout)

    def test_a_later_gate_cannot_reuse_the_kickoff_quote(self):
        self.fill_kickoff()
        self.assertEqual(self.record("0", "passed", "human", "Yes, go.").returncode, 0)
        result = self.record("3", "passed", "human", "Yes,  GO.", "pick", "--set", "pick=A1", "--set", "runners=none")
        self.assertEqual(result.returncode, 1)
        self.assertIn("the quote repeats the kickoff answer", result.stdout)
        self.assertEqual(len(self.gate_lines()), 1)

    def test_step_3_cannot_be_skipped(self):
        result = self.record("3", "skipped", "human", "Skip it.", "no time")
        self.assertEqual(result.returncode, 1)
        self.assertIn("step 3 cannot be skipped", result.stdout)

    def test_steps_after_3_need_a_pick(self):
        result = self.record("4", "running", "claude", None, "demand test")
        self.assertEqual(result.returncode, 1)
        self.assertIn("no pick yet: record step 3 with pick= first", result.stdout)


class HashTests(RunFolder):
    def setUp(self):
        super().setUp()
        os.makedirs(self.run)

    def hash_line(self, name):
        result = run_state("hash", self.run, name)
        self.assertEqual(result.returncode, 0, result.stdout)
        return result.stdout.split()

    def test_line_endings_and_trailing_spaces_do_not_change_the_hash(self):
        Path(self.run, "crlf.md").write_bytes(b"# Plan\r\nStep one.  \r\n\r\n")
        Path(self.run, "lf.md").write_bytes(b"# Plan\nStep one.\n")
        digest, h12, name = self.hash_line("crlf.md")
        self.assertEqual(digest, hashlib.sha256(b"# Plan\nStep one.\n").hexdigest())
        self.assertEqual(h12, digest[:12])
        self.assertEqual(name, "crlf.md")
        self.assertEqual(self.hash_line("lf.md")[0], digest)

    def test_a_folder_hash_skips_hidden_files(self):
        folder = Path(self.run, "golden")
        (folder / "sub").mkdir(parents=True)
        (folder / "a.md").write_text("a\n", encoding="utf-8")
        (folder / "sub" / "b.md").write_text("b\n", encoding="utf-8")
        before = self.hash_line("golden")[0]
        (folder / ".DS_Store").write_bytes(b"\x00\x01")
        self.assertEqual(self.hash_line("golden")[0], before)
        (folder / "c.md").write_text("c\n", encoding="utf-8")
        self.assertNotEqual(self.hash_line("golden")[0], before)


class ApproveTests(RunFolder):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.init().returncode, 0)
        self.plan = Path(self.run, "PLAN.md")
        self.plan.write_text("# Plan\nBuild the checklist.\n", encoding="utf-8")

    def test_the_thread_must_be_a_uuid(self):
        result = run_state("approve", self.run, "--round", "1", "--thread", "not-a-uuid", "--expect", "0" * 12)
        self.assertEqual(result.returncode, 1)
        self.assertIn("thread 'not-a-uuid' is not a UUID", result.stdout)

    def test_a_plan_that_changed_after_the_round_started_is_refused(self):
        reviewed = normalized_sha256(self.plan.read_bytes())
        self.plan.write_text("# Plan\nBuild the checklist and a reminder.\n", encoding="utf-8")
        now = normalized_sha256(self.plan.read_bytes())
        result = run_state("approve", self.run, "--round", "2", "--thread", THREAD, "--expect", reviewed)
        self.assertEqual(result.returncode, 1)
        self.assertIn("PLAN.md changed since round 2 launched (expected %s, now %s)" % (reviewed[:12], now[:12]),
                      result.stdout)
        self.assertEqual(self.gate_lines(), [])


class PreregTests(RunFolder):
    def setUp(self):
        super().setUp()
        self.assertEqual(self.init().returncode, 0)
        self.module = load_state_module()

    def write_prereg(self, leave_out=None):
        lines = ["# Pre-registration: A1 demand test — 2026-01-02 03:04", ""]
        for name in self.module.PREREG_SECTIONS:
            if name != leave_out:
                lines += ["## " + name, "Filled in before any outreach.", ""]
        path = Path(self.run, "raw", "prereg.md")
        path.parent.mkdir(exist_ok=True)
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def test_a_complete_preregistration_prints_its_hash(self):
        path = self.write_prereg()
        result = run_state("prereg", self.run)
        self.assertEqual(result.returncode, 0, result.stdout)
        h12 = normalized_sha256(path.read_bytes())[:12]
        self.assertEqual(result.stdout.strip(), "prereg=raw/prereg.md#%s at=%s" % (h12, NOW))

    def test_a_missing_section_is_named(self):
        self.write_prereg(leave_out="Kill line")
        result = run_state("prereg", self.run)
        self.assertEqual(result.returncode, 1)
        self.assertIn("raw/prereg.md has no filled ## Kill line section", result.stdout)

    def test_the_templates_carry_every_section_state_py_checks(self):
        for template, names in (("prereg.md", self.module.PREREG_SECTIONS),
                                ("spike-prereg.md", self.module.SPIKE_PREREG_SECTIONS)):
            text = (SKILL / "references" / "templates" / template).read_text(encoding="utf-8")
            headings = re.findall(r"^## (.+?)\s*$", text, re.M)
            self.assertEqual(headings, names, template)


class IdeasContractTests(RunFolder):
    def setUp(self):
        super().setUp()
        os.makedirs(self.run)

    def idea(self, **change):
        item = {"id": "A1", "title": "Move-out photo log", "pitch": "Timestamped photos for renters.",
                "frame": "regulator", "basis": {"type": "argument", "text": "Disputes need proof.", "links": []},
                "scores": {"novelty": 6, "viability": 7, "fit": 8, "weighted": 6.9},
                "cluster": "evidence tools", "deepened": False}
        item.update(change)
        return item

    def validate(self, items):
        import json
        Path(self.run, "ideas.json").write_text(json.dumps(items), encoding="utf-8")
        return run_state("validate", self.run, "ideas.json")

    def test_a_valid_file_passes(self):
        result = self.validate([self.idea(), self.idea(id="B2")])
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("holds 2 ideas", result.stdout)

    def test_a_wrong_weighted_score_and_a_duplicate_id_are_named(self):
        bad = self.idea(scores={"novelty": 6, "viability": 7, "fit": 8, "weighted": 9})
        result = self.validate([bad, self.idea()])
        self.assertEqual(result.returncode, 1)
        self.assertIn("A1: scores.weighted 9 should be 6.90", result.stdout)
        self.assertIn("A1: duplicate id", result.stdout)


if __name__ == "__main__":
    unittest.main()
