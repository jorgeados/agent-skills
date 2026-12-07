#!/usr/bin/env python3
"""product-loop run state: the only writer of the gate log in <run>/STATE.md.

Run every command as:
    python3 -I ~/.claude/skills/product-loop/scripts/state.py <command> <run> ...

Commands: init, status, record, check, explain, validate, hash, approve, prereg, lint-plan.
Exit codes: 0 OK, 1 a failed check or a refusal, 2 a usage error.
Every failure prints one line that names the missing item. Standard library only.

Test hooks: PRODUCT_LOOP_NOW=YYYY-MM-DDTHH:MM fixes the clock; PRODUCT_LOOP_TODAY=YYYY-MM-DD
fixes the date used by the freshness checks.
"""
import argparse
import csv
import datetime
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
from urllib.parse import unquote, urlparse

# --------------------------------------------------------------------------------------
# Steps, dependencies and gate rules (section 6 of the design)
# --------------------------------------------------------------------------------------
ORDER = ["0", "1", "2", "3", "4", "5", "6", "7a", "7b", "7c", "7d", "7e", "7f", "7g",
         "7h", "7i", "7j", "7k", "8"]
NAMES = {
    "0": "Kickoff", "1": "Problem evidence", "2": "Ideas", "3": "Prior art, tournament, rerank",
    "4": "Demand gate", "5": "Competitors", "6": "State of the art", "7a": "Interview",
    "7b": "Experience", "7c": "Core interface", "7d": "Technology selection", "7e": "Bake-off",
    "7f": "Plan v1", "7g": "Senior review", "7h": "Spike", "7i": "Lint and builder check",
    "7j": "Final review", "7k": "Sign-off", "8": "Hand-off",
}
# One procedure file per step, under references/steps/ (SKILL.md maps step names to these ids).
STEP_FILES = {
    "0": "0-kickoff.md", "1": "1-evidence.md", "2": "2-ideas.md", "3": "3-tournament.md",
    "4": "4-demand.md", "5": "5-competitors.md", "6": "6-sota.md", "7a": "7a-interview.md",
    "7b": "7b-experience.md", "7c": "7c-interface.md", "7d": "7d-selection.md", "7e": "7e-bakeoff.md",
    "7f": "7f-plan.md", "7g": "7g-senior.md", "7h": "7h-spike.md", "7i": "7i-builder-check.md",
    "7j": "7j-review.md", "7k": "7k-signoff.md", "8": "8-handoff.md",
}


def step_file(step):
    return "references/steps/" + STEP_FILES[step]
NEEDS = {
    "0": [], "1": ["0"], "2": ["1"], "3": ["2"], "4": ["3"], "5": ["3"], "6": ["3"],
    "7a": ["4", "5", "6"], "7b": ["7a"], "7c": ["7b"], "7d": ["7c"], "7e": ["7d"],
    "7f": ["7e"], "7g": ["7f"], "7h": ["7g"], "7i": ["7h"], "7j": ["7i"], "7k": ["7j"],
    "8": ["7k"],
}
VERDICTS_FOR_PLAN = {"GO", "NARROW", "DEFER", "SKIPPED"}   # step 4 outcomes that let 7a start
MANDATORY = {"0", "3", "4", "7k", "8"}                  # final status needs by=human and a quote
HUMAN_SKIP = {"1", "2", "4", "7i", "7j"}                # skipped/waived needs by=human and a quote
NO_SKIP = {
    "0": "",
    "1": ": run it at lite size at least; a thin result is recorded waived, with the user's words",
    "3": ": every later record needs a pick; run the solo collision check instead",
    "7j": ": a review the user overrides is recorded waived, with review=USER-OVERRIDE or DEGRADED-REVIEW",
}
STATUSES = ["running", "waiting", "passed", "waived", "skipped", "failed"]
FINAL = {"passed", "waived", "skipped"}
BY_VALUES = ["human", "human-preapproved", "claude", "claude-autopilot", "codex", "council", "script"]
SET_KEYS = ["idea", "pick", "runners", "verdict", "size", "prereg", "approved", "review", "thread",
            "round", "builder", "repo", "degraded", "took"]
STEP4_VERDICTS = {"GO", "NARROW", "PIVOT", "KILL", "DEFER", "INCONCLUSIVE"}
STEP4_FINAL_VERDICTS = {"GO", "NARROW", "PIVOT", "KILL", "DEFER"}
REVIEWS = {"APPROVED", "USER-OVERRIDE", "DEGRADED-REVIEW"}
STAGES = {"pre-product", "users", "paying"}
DECIDING = {"pre-product": ["Q1", "Q2", "Q3"], "users": ["Q2", "Q4", "Q5"], "paying": ["Q4", "Q5", "Q6"]}
IDEA_ID = re.compile(r"^[A-Za-z0-9_-]{1,16}$")
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+){1,7}$")
LOG_START, LOG_END = "<!-- gate-log:start -->", "<!-- gate-log:end -->"

# Default in= and out= lists. Only in= files make a step stale. Inside step 7, PLAN.md evolves
# on purpose, so 7b to 8 list no in= files: rule 3 (order) and the approval hash guard them.
DEFAULT_IO = {
    "0": ([], []),
    "1": ([], ["evidence.md"]),
    "2": (["evidence.md"], ["ideas.json", "ideas.md"]),
    "3": (["ideas.json", "evidence.md"], ["prior-art.json", "prior-art.md", "tournament.md", "shortlist.md"]),
    "4": (["shortlist.md", "prior-art.json", "evidence.md"], ["demand.md"]),
    "5": (["evidence.md", "prior-art.json"], ["competitor-landscape.md", "competitors/"]),
    "6": (["evidence.md", "shortlist.md"], ["sota.md"]),
    "7a": (["evidence.md", "demand.md", "competitor-landscape.md", "sota.md"], ["work/decision-map.md", "PLAN.md"]),
    "7b": ([], ["golden/", "PLAN.md"]),
    "7c": ([], ["PLAN-REVIEW-LOG.md"]),
    "7d": ([], ["work/selection/"]),
    "7e": ([], ["work/bakeoff/"]),
    "7f": ([], ["PLAN.md", "PLAN-REVIEW-LOG.md"]),
    "7g": ([], ["PLAN.md"]),
    "7h": ([], ["PLAN.md", "spike/"]),
    "7i": ([], ["builder-check.md", "PLAN.md"]),
    "7j": ([], ["PLAN.md"]),
    "7k": ([], ["PLAN.md"]),
    "8": ([], ["PLAN.md"]),
}

# Exit-check thresholds: (full, lite). The only home of these numbers; `explain` prints them.
THRESHOLDS = {
    "1": {"signals_linked_dated": (15, 8), "max_age_months": (24, 24), "source_types": (3, 2),
          "distinct_pains": (5, 3), "pains_two_domains": (3, 0), "workaround_or_spend": (3, 1),
          "recent_share_pct": (50, 0), "recent_window_months": (12, 12), "max_kb": (40, 40),
          "warn_kb": (20, 20), "verifier_links": (5, 5)},
    "2": {"ideas": (20, 6), "frames": (3, 3)},
    "3": {"max_products": (3, 3), "max_papers": (3, 3), "novelty_max": (3, 3)},
    "4": {"completed_rows": (12, 12), "kill_assumptions": (3, 3), "paying_customers": (3, 3)},
    "5": {"direct_rivals": (5, 3), "dated_searches": (8, 8), "critical_issues": (0, 0)},
    "6": {"critical_issues": (0, 0)},
    "7b": {"finish_items": (3, 3), "golden_files": (1, 1)},
    "7i": {"high_cost_open": (0, 0)},
}

EVIDENCE_SECTIONS = ["Problem statement", "Signals", "Pain clusters", "Four basics",
                     "Workarounds and their cost", "Unmet needs", "Who has it worst",
                     "Users' own words", "Summary for judges", "Evidence against", "Sufficiency check",
                     "Gaps", "Flags"]
SIGNAL_TYPES = {"complaint", "workaround", "spend", "unmet-need", "search-demand"}
SOURCE_TYPES = {"forum", "social", "review-site", "app-store", "issue-tracker", "job-ad", "news",
                "survey", "user-reported"}
FOUR_BASICS = ["who suffers", "how often", "current workaround", "cost of the workaround"]
GAPS = ["evidence", "specificity", "counterfactual", "attachment", "durability", "failure world"]
GAP_STATUSES = ("closed", "partly closed", "open")
MATRIX_COLUMNS = ["name", "product", "pricing", "target", "funding", "traction", "key strength",
                  "key weakness", "tech stack signals", "changelog direction", "threat"]
SOTA_SECTIONS = ["Capability questions", "Technical pack", "Academic pack", "Feasibility contradictions",
                 "Gaps", "Unverified claims", "Sources"]
SELECTION_LABELS = ["Finalists", "Pick", "Version", "Runner-up", "Runner-up wins if",
                    "Strongest argument against", "Answer", "Cheapest reversal", "Lock-in and exit cost",
                    "Sensitivity", "Evidence dates", "Refresh by"]
PLAN_HEADINGS = [
    "## 1 Goal and non-goals",
    "## 2 Users, problem and evidence",
    "## 3 Magic moment and finish list",
    "## 4 Release-1 scope",
    "## 5 Budgets",
    "## 6 Technology decisions",
    "## 7 Architecture",
    "## 8 Complexity tracking",
    "## 9 Spike results",
    "## 10 Milestones",
    "## 11 Acceptance and proof",
    "## 12 Toolchain",
    "## 13 Assumptions",
    "## 14 Risks and open questions",
    "## 15 Out of scope",
    "## 16 Builder notes",
    "## Appendix A Selection matrices",
    "## Appendix B Bake-off summary and grafts",
    "## Appendix C Evidence index",
]
BUDGET_COLUMNS = ["budget", "[lb]", "target", "ceiling", "source", "measured", "how measured", "status"]
COMPLEXITY_COLUMNS = ["added part", "simpler alternative", "rejected because", "evidence"]
AD_COLUMNS = ["ad-n", "decision", "binds", "prevents", "rule"]
PREREG_SECTIONS = ["Target definition", "Screener and qualifying bar", "Channels and caps",
                   "Concept cards", "Price and why", "Rotation", "Commitment ask", "Thresholds", "Kill line",
                   "Segments for NARROW", "Prediction"]
SPIKE_PREREG_SECTIONS = ["Question", "Decision it settles", "Method and command", "Pass line",
                         "Expected value", "Time box"]
PREREG_FILES = {"4": "raw/prereg.md", "7h": "spike/prereg.md"}
# Relative links in PLAN.md may point only into the build packet copied at hand-off.
PACKET_PREFIXES = ("golden/", "spike/", "PLAN-REVIEW-LOG.md", "builder-check.md", "CONTEXT.md")
URL_RE = re.compile(r"https?://[^\s)>\]|\"'`]+")
DATE_RE = re.compile(r"\b(\d{4})-(\d{2})(?:-(\d{2}))?\b")


class Refusal(Exception):
    """A failed check or refusal: exit code 1, one line per item."""

    def __init__(self, lines):
        super().__init__("\n".join(lines))
        self.lines = list(lines)


def fail(*lines):
    raise Refusal(lines)


# --------------------------------------------------------------------------------------
# Clock, hashing and small text helpers
# --------------------------------------------------------------------------------------
def now_stamp():
    fixed = os.environ.get("PRODUCT_LOOP_NOW", "").strip()
    if fixed:
        datetime.datetime.strptime(fixed, "%Y-%m-%dT%H:%M")
        return fixed
    return datetime.datetime.now().strftime("%Y-%m-%dT%H:%M")


def today():
    fixed = os.environ.get("PRODUCT_LOOP_TODAY", "").strip()
    if fixed:
        return datetime.date.fromisoformat(fixed)
    return datetime.date.today()


def normalize_text(data):
    """CRLF becomes LF, trailing spaces go, and the text ends with exactly one newline."""
    text = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    return ("\n".join(lines).rstrip("\n") + "\n").encode("utf-8")


def git_blob_hash(path):
    """What `git hash-object <path>` prints: sha1 of the raw bytes behind a 'blob <size>' header."""
    with open(path, "rb") as handle:
        data = handle.read()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def file_hash(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(normalize_text(handle.read())).hexdigest()


def path_hash(path):
    """Normalized sha256 of a file; for a folder, of its sorted non-hidden files and their hashes."""
    if os.path.isdir(path):
        digest = hashlib.sha256()
        for root, dirs, files in os.walk(path):
            dirs[:] = sorted(d for d in dirs if not d.startswith("."))
            for name in sorted(files):
                if name.startswith("."):
                    continue
                full = os.path.join(root, name)
                rel = os.path.relpath(full, path).replace(os.sep, "/")
                digest.update(("%s %s\n" % (rel, file_hash(full))).encode("utf-8"))
        return digest.hexdigest()
    return file_hash(path)


def h12_of(run, name):
    full = os.path.join(run, name)
    if not os.path.exists(full):
        return "missing"
    return path_hash(full)[:12]


def one_line(text):
    return " ".join(str(text).split())


def squash(text):
    """Lowercase text with every whitespace character removed: the form in which quotes are compared."""
    return re.sub(r"\s+", "", str(text or "")).lower()


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def months_between(earlier, later):
    return (later.year - earlier.year) * 12 + (later.month - earlier.month) - (1 if later.day < earlier.day else 0)


def parse_date(text):
    """YYYY-MM-DD or YYYY-MM (read as the first of the month). None when absent or invalid."""
    match = DATE_RE.search(text or "")
    if not match:
        return None
    year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3) or 1)
    try:
        return datetime.date(year, month, day)
    except ValueError:
        return None


def site_of(url):
    host = (urlparse(url).netloc or "").lower().split("@")[-1].split(":")[0]
    labels = [x for x in host.split(".") if x]
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in {"co", "com", "org", "net", "ac", "gov", "edu"}:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def first_url(text):
    match = URL_RE.search(text or "")
    return match.group(0) if match else ""


# --------------------------------------------------------------------------------------
# Markdown helpers: sections by heading, tables by fixed headers
# --------------------------------------------------------------------------------------
def sections(text, level=2):
    """Map heading text (without the #s, trailing HTML comment removed) to its body lines.
    Lines inside code fences are body text, never headings."""
    out, current, fence = {}, None, False
    for line in text.split("\n"):
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
        match = None if fence else re.match(r"^(#{1,6}) (.*)$", line)
        if match:
            depth = len(match.group(1))
            if depth == level:
                current = re.sub(r"<!--.*?-->", "", match.group(2)).strip()
                out.setdefault(current, [])
                continue
            if depth < level:
                current = None
                continue
        if current is not None:
            out[current].append(line)
    return out


def find_section(secs, name, prefix=True):
    """Return the body of the first section whose title equals (or starts with) name."""
    low = name.lower()
    for title, body in secs.items():
        t = title.lower()
        if t == low or (prefix and t.startswith(low)):
            return body
    return None


def split_row(line):
    raw = line.strip()
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|") and not raw.endswith("\\|"):
        raw = raw[:-1]
    cells = re.split(r"(?<!\\)\|", raw)
    return [c.strip().replace("\\|", "|") for c in cells]


def tables(lines):
    """Every Markdown table in the lines, as (header cells, data rows)."""
    found, i = [], 0
    while i < len(lines):
        line = lines[i].strip()
        nxt = lines[i + 1].strip() if i + 1 < len(lines) else ""
        if line.startswith("|") and re.match(r"^\|?\s*:?-{2,}", nxt):
            header = [norm_header(c) for c in split_row(line)]
            rows, j = [], i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            found.append((header, rows))
            i = j
        else:
            i += 1
    return found


def norm_header(cell):
    return " ".join(cell.replace("*", "").lower().split())


def col(header, name, prefix=False):
    for idx, cell in enumerate(header):
        if cell == name or (prefix and cell.startswith(name)):
            return idx
    return None


def table_with(lines, names):
    """First table whose header has every column in names (prefix match)."""
    for header, rows in tables(lines or []):
        if all(col(header, n, prefix=True) is not None for n in names):
            return header, rows
    return None, None


def cell(row, idx):
    if idx is None or idx >= len(row):
        return ""
    return row[idx].strip()


def nonempty(lines):
    return [l for l in (lines or []) if l.strip() and not l.strip().startswith("<!--")]


def label_value(lines, label):
    """Value of a 'Label: value' line, allowing '- **Label:** value' and '**Label**: value'."""
    pattern = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?" + re.escape(label) + r"(?:\*\*)?\s*:\s*(?:\*\*)?\s*(.*)$", re.I)
    for line in lines or []:
        match = pattern.match(line)
        if match and match.group(1).strip().strip("*").strip():
            return match.group(1).strip()
    return None


# --------------------------------------------------------------------------------------
# STATE.md: header fields, gate log parsing and regeneration
# --------------------------------------------------------------------------------------
STATE_TEMPLATE = """# product-loop: {slug}
- Brief: TODO <problem>; who has it; what done means. Idea (withheld from step 1–2 subagents): TODO <user idea or none>
- Mode: {mode} · Research: {research} · Entry: {entry} · Field: {field} · Stage: TODO <pre-product|users|paying> · Until: {until} · Builder: ask · Confirm: {confirm}
- Consent: TODO cross-lab CLIs <yes|no> · hosted search <yes|no> · confidential {confidential}
- Tools (probed TODO): TODO
- Pick: none yet  <!-- state.py -->
- Next: 0  <!-- state.py -->

## Constraints  <!-- read by idea-tournament: one constraint per line; a must-hold line starts with the word HARD and a colon -->
TODO

## Steps  <!-- regenerated by state.py; do not edit -->

## Degradations  <!-- regenerated by state.py from degraded= fields -->

## Decisions  <!-- written by Claude; one line each: D<n> (step, who): decision — quote or reason -->

## Gate log  <!-- append-only; written only by state.py -->
{start}
{end}
"""


def state_path(run):
    return os.path.join(run, "STATE.md")


def load_state(run):
    path = state_path(run)
    if not os.path.isfile(path):
        fail("no STATE.md in %s: run `state.py init` first" % run)
    return read_text(path)


def header_fields(text):
    fields = {"mode": "full", "research": "standard", "entry": "", "field": "open", "stage": "", "until": "none",
              "builder": "ask", "confirm": "gates", "brief": "", "idea": "", "consent": "", "slug": ""}
    for line in text.split("\n"):
        if line.startswith("# product-loop:"):
            fields["slug"] = line.split(":", 1)[1].strip()
        elif line.startswith("- Mode:"):
            for part in line[2:].split("·"):
                if ":" in part:
                    key, value = part.split(":", 1)
                    fields[key.strip().lower()] = value.strip()
        elif line.startswith("- Brief:"):
            fields["brief"] = line[len("- Brief:"):].strip()
            match = re.search(r"Idea \(withheld[^)]*\):\s*(.*)$", line)
            if match:
                fields["idea"] = match.group(1).strip()
        elif line.startswith("- Consent:"):
            fields["consent"] = line[len("- Consent:"):].strip()
    fields["mode"] = fields["mode"].split()[0].lower() if fields["mode"] else "full"
    return fields


def parse_gates(text):
    lines = text.split("\n")
    try:
        start = next(i for i, l in enumerate(lines) if l.strip() == LOG_START)
    except StopIteration:
        fail("STATE.md has no gate log marker %s" % LOG_START)
    gates = []
    for number, line in enumerate(lines[start + 1:], start=start + 2):
        if not line.startswith("GATE "):
            continue
        try:
            tokens = shlex.split(line[5:])
        except ValueError as err:
            fail("gate log line %d is malformed (%s)" % (number, err))
        record = {}
        for token in tokens:
            key, _, value = token.partition("=")
            record[key] = value
        if record.get("step") not in NAMES:
            fail("gate log line %d has an unknown step %r" % (number, record.get("step")))
        record["_index"] = len(gates)
        gates.append(record)
    return gates


def files_field(value):
    out = []
    for item in [x for x in (value or "").split(",") if x]:
        name, _, digest = item.rpartition("#")
        out.append((name, digest))
    return out


def fmt_value(value):
    value = one_line(value)
    if re.match(r"^[A-Za-z0-9_./#:,@+%=-]*$", value):
        return value
    return shlex.quote(value)


class Model:
    """Everything state.py knows about one run, computed from STATE.md and the run's files."""

    def __init__(self, run):
        self.run = run
        self.text = load_state(run)
        self.head = header_fields(self.text)
        self.gates = parse_gates(self.text)
        self.mode = self.head["mode"] if self.head["mode"] in ("full", "lite") else "full"
        self.latest = {}
        for g in self.gates:
            self.latest[g["step"]] = g
        self.pick, self.runners = None, []
        for g in self.gates:
            if g.get("pick"):
                self.pick = g["pick"]
                self.runners = [x for x in g.get("runners", "").split(",") if x and x != "none"]
        self.info = {}
        self._compute()

    def pivot_pending(self):
        g4, g3 = self.latest.get("4"), self.latest.get("3")
        return bool(g4 and g4["status"] in FINAL and g4.get("verdict") == "PIVOT"
                    and (g3 is None or g3["_index"] < g4["_index"]))

    def _compute(self):
        for step in ORDER:
            g = self.latest.get(step)
            if g is None:
                self.info[step] = {"status": "pending", "final": False, "stale": [], "rec": None}
                continue
            status, reasons = g["status"], []
            if status in FINAL:
                if status == "skipped" and g.get("size") == "lite" and self.mode == "full":
                    reasons.append("reopened: skipped in lite, and the mode is full now")
                if step == "3" and self.pivot_pending():
                    reasons.append("reopened by the PIVOT verdict at step 4")
                for name, digest in files_field(g.get("in", "")):
                    current = h12_of(self.run, name)
                    if current != digest:
                        reasons.append("%s changed (%s -> %s)" % (name, digest, current))
                if g.get("idea") and self.pick and g["idea"] != self.pick:
                    reasons.append("idea %s is no longer the pick (now %s)" % (g["idea"], self.pick))
                for need in NEEDS[step]:
                    info = self.info[need]
                    if not info["final"]:
                        reasons.append("needs step %s, which is %s" % (need, info["status"]))
                    elif info["rec"]["_index"] > g["_index"]:
                        reasons.append("step %s was recorded again after this step" % need)
            final = status in FINAL and not reasons
            shown = "stale" if (status in FINAL and reasons) else status
            self.info[step] = {"status": shown, "final": final, "stale": reasons, "rec": g}
        g4 = self.latest.get("4")
        self.closed = bool(g4 and self.info["4"]["final"] and g4.get("verdict") == "KILL")

    def verdict4(self):
        """The final step-4 verdict; SKIPPED when the user skipped the demand gate."""
        g4 = self.latest.get("4")
        if not (g4 and self.info["4"]["final"]):
            return ""
        return "SKIPPED" if g4["status"] == "skipped" else g4.get("verdict", "")

    def needs_hold(self, step):
        problems = []
        for need in NEEDS[step]:
            info = self.info[need]
            if not info["final"]:
                problems.append("step %s is %s; step %s needs it final" % (need, info["status"], step))
        if step == "7a" and self.info["4"]["final"] and self.verdict4() not in VERDICTS_FOR_PLAN:
            problems.append("step 4 verdict is %s; step 7a needs GO, NARROW or DEFER, or a skip in the user's words"
                            % (self.verdict4() or "none"))
        if self.closed and ORDER.index(step) > ORDER.index("4"):
            problems.append("the run is closed by the KILL verdict at step 4")
        if ORDER.index(step) >= ORDER.index("4") and not self.pick:
            problems.append("no pick yet: record step 3 with pick= first")
        return problems

    def runnable(self):
        if self.closed:
            return []
        return [s for s in ORDER if not self.info[s]["final"] and self.info[s]["status"] != "waiting"
                and not self.needs_hold(s)]

    def next_step(self):
        if self.closed:
            return "closed", "KILL at step 4"
        runnable = self.runnable()
        if runnable:
            return runnable[0], "runnable now: " + ", ".join(runnable)
        waiting = [s for s in ORDER if self.info[s]["status"] == "waiting"]
        if waiting:
            return "waiting", "on step %s (%s)" % (waiting[0], "demand test in the field" if waiting[0] == "4" else "outside world")
        if all(self.info[s]["final"] for s in ORDER):
            return "done", "step 8 recorded"
        return "blocked", "; ".join(p for s in ORDER for p in self.needs_hold(s))[:300]

    def degradations(self):
        rows = []
        for step in ORDER:
            g = self.latest.get(step)
            if not g:
                continue
            for item in [x for x in g.get("degraded", "").split(",") if x]:
                tool, _, fallback = item.partition(":")
                rows.append((step, tool, fallback or "-", g.get("at", "")))
            if step == "7j" and g.get("review") in ("USER-OVERRIDE", "DEGRADED-REVIEW") and g["status"] in FINAL:
                rows.append((step, "final review", g["review"], g.get("at", "")))
        return rows

    def prereg_ref(self, step="4"):
        """(value, date) of the pre-registration that binds `step`.

        Step 4: the first step-4 record with prereg= for the current pick (fixed for that pick).
        Step 7h: the first 7h record with prereg= in the current spike cycle. A cycle ends with a
        final or failed 7h record, and the next running record starts a new one, so `rerun=7h` may
        pre-register a new spike; within a cycle the first prereg= is fixed. A passed record that
        accepts a change continues the last cycle."""
        if step == "4":
            for g in self.gates:
                if g["step"] == "4" and g.get("prereg") and g.get("idea", self.pick) == self.pick:
                    return g["prereg"], g.get("at", "")[:10]
            return None, None
        ref, closed = (None, None), True
        for g in self.gates:
            if g["step"] != step:
                continue
            if closed and g["status"] not in FINAL:
                # running, waiting or failed after a closed cycle: a new spike starts here
                ref = (g["prereg"], g.get("at", "")[:10]) if g.get("prereg") else (None, None)
            elif g.get("prereg") and ref[0] is None:
                ref = (g["prereg"], g.get("at", "")[:10])
            closed = g["status"] in FINAL or g["status"] == "failed"
        return ref

    def cycle_open(self, step):
        """True when the latest record of `step` is neither final nor failed (a cycle is in progress)."""
        g = self.latest.get(step)
        return bool(g and g["status"] not in FINAL and g["status"] != "failed")


# --------------------------------------------------------------------------------------
# Regenerating STATE.md (under a lock; temp file plus rename)
# --------------------------------------------------------------------------------------
class Lock:
    def __init__(self, run):
        self.path = os.path.join(run, ".state.lock")

    def __enter__(self):
        folder = os.path.dirname(self.path)
        if not os.path.isfile(os.path.join(folder, "STATE.md")):
            fail("no STATE.md in %s: check the run folder, or run `state.py init` first" % folder)
        self.handle = open(self.path, "a")
        fcntl.flock(self.handle, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.handle, fcntl.LOCK_UN)
        self.handle.close()


def steps_table(model):
    rows = ["| Step | Name | Status | Verdict | By | When | Took | Degraded | Note |",
            "|---|---|---|---|---|---|---|---|---|"]
    for step in ORDER:
        info, g = model.info[step], model.info[step]["rec"] or {}
        verdict = g.get("verdict") or g.get("review") or (("pick " + g["pick"]) if g.get("pick") else "")
        note = g.get("note", "")
        if info["stale"]:
            note = "STALE: " + "; ".join(info["stale"]) + (" | " + note if note else "")
        cells = [step, NAMES[step], info["status"], verdict, g.get("by", ""), g.get("at", ""),
                 g.get("took", ""), g.get("degraded", ""), note]
        rows.append("| " + " | ".join(c.replace("|", "\\|") for c in cells) + " |")
    return rows


def degradations_table(model):
    rows = model.degradations()
    if not rows:
        return ["none"]
    out = ["| Step | Tool | Fallback | When |", "|---|---|---|---|"]
    out += ["| %s | %s | %s | %s |" % r for r in rows]
    return out


def regenerate(run):
    """Rewrite the sections state.py owns; every other line comes back unchanged."""
    model = Model(run)
    lines = model.text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.strip() == LOG_START)
    head, tail = lines[:start], lines[start + 1:]
    gate_lines = [l for l in tail if l.startswith("GATE ")]
    after_end, seen_end = [], False
    for l in tail:
        if l.strip() == LOG_END:
            seen_end = True
            continue
        if seen_end and not l.startswith("GATE "):
            after_end.append(l)
    nxt, why = model.next_step()
    until = model.head.get("until", "none")
    until_note = ""
    if until in NAMES and model.info[until]["final"]:
        until_note = " · until %s reached: stop" % until
    pick_line = "- Pick: %s  <!-- state.py -->" % (
        "%s (runners-up %s)" % (model.pick, ", ".join(model.runners) or "none") if model.pick else "none yet")
    next_line = "- Next: %s (%s)%s  <!-- state.py -->" % (nxt, why, until_note)
    out, i, have_pick, have_next = [], 0, False, False
    while i < len(head):
        line = head[i]
        if line.startswith("- Pick:"):
            out.append(pick_line); have_pick = True; i += 1; continue
        if line.startswith("- Next:"):
            out.append(next_line); have_next = True; i += 1; continue
        if line.startswith("## Steps") or line.startswith("## Degradations"):
            out.append(line)
            out.append("")
            out.extend(steps_table(model) if line.startswith("## Steps") else degradations_table(model))
            out.append("")
            i += 1
            while i < len(head) and not head[i].startswith("## "):
                i += 1
            continue
        out.append(line)
        i += 1
    if not (have_pick and have_next):
        insert_at = next((k for k, l in enumerate(out) if not l.strip()), len(out))
        extra = ([] if have_pick else [pick_line]) + ([] if have_next else [next_line])
        out[insert_at:insert_at] = extra
    new_lines = out + [LOG_START] + gate_lines + [LOG_END] + [l for l in after_end if l.strip()]
    new_text = "\n".join(new_lines).rstrip("\n") + "\n"
    if new_text != model.text:
        fd, tmp = tempfile.mkstemp(prefix=".STATE.", dir=run)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(new_text)
        os.replace(tmp, state_path(run))
    return Model(run)


def append_line(run, line):
    """Append one gate line with O_APPEND; regenerate() then moves it inside the log markers."""
    path = state_path(run)
    with open(path, "rb") as handle:
        data = handle.read()
    prefix = "" if (not data or data.endswith(b"\n")) else "\n"
    fd = os.open(path, os.O_WRONLY | os.O_APPEND)
    try:
        os.write(fd, (prefix + line + "\n").encode("utf-8"))
    finally:
        os.close(fd)


# --------------------------------------------------------------------------------------
# Exit checks (section 6.6)
# --------------------------------------------------------------------------------------
def T(step, key, size):
    full, lite = THRESHOLDS[step][key]
    return full if size == "full" else lite


def pending_or_latest(model, step, pending):
    """The record whose fields an exit check reads: the pending one, else the latest final one.
    Standalone `check --exit` before any final record returns ({}, False): field checks are skipped."""
    if pending is not None:
        return pending, True
    g = model.latest.get(step)
    if g and g["status"] in FINAL:
        return g, True
    return {}, False


def exit_0(model, size, pending):
    problems = []
    text = model.text
    for label in ("- Brief:", "- Mode:", "- Consent:"):
        line = next((l for l in text.split("\n") if l.startswith(label)), None)
        if line is None:
            problems.append("STATE.md has no %s line" % label[2:])
        elif "TODO" in line:
            problems.append("STATE.md %s line still holds TODO" % label[2:-1])
    stage = model.head.get("stage", "")
    if stage not in STAGES and "TODO" not in stage:
        problems.append("STATE.md Stage is %r; use pre-product, users or paying" % stage)
    secs = sections(text)
    body = find_section(secs, "Constraints")
    if body is None:
        problems.append("STATE.md has no ## Constraints section")
    elif not [l for l in nonempty(body) if "TODO" not in l]:
        problems.append("STATE.md ## Constraints is empty; write one constraint per line, or 'none stated'")
    elif any("TODO" in l for l in body):
        problems.append("STATE.md ## Constraints still holds TODO")
    if not SLUG.match(model.head.get("slug", "")):
        problems.append("slug %r is not 2 to 8 lowercase kebab-case words" % model.head.get("slug", ""))
    rec, strict = pending_or_latest(model, "0", pending)
    if strict and not rec.get("quote"):
        problems.append("step 0 needs the user's quote (--quote)")
    return problems, []


def signal_rows(model):
    path = os.path.join(model.run, "evidence.md")
    text = read_text(path)
    secs = sections(text)
    body = find_section(secs, "Signals", prefix=False) or []
    header, rows = table_with(body, ["id", "type", "pain", "url", "published"])
    return text, secs, header, rows


def exit_1(model, size, pending):
    problems, warnings = [], []
    path = os.path.join(model.run, "evidence.md")
    if not os.path.isfile(path):
        return ["evidence.md is missing"], []
    text, secs, header, rows = signal_rows(model)
    for name in EVIDENCE_SECTIONS:
        if find_section(secs, name) is None:
            problems.append("evidence.md has no ## %s section" % name)
    if header is None:
        problems.append("evidence.md ## Signals has no table with ID, Type, Pain, Source type, URL and Published columns")
        rows = []
    t = lambda key: T("1", key, size)
    ci = {k: col(header or [], k, prefix=p) for k, p in
          [("id", False), ("type", False), ("pain", False), ("source type", True), ("url", False),
           ("published", False), ("checked", False)]}
    linked_dated, dated, recent, kinds, pains, workaround = 0, 0, 0, set(), set(), 0
    pain_sites = {}
    now = today()
    for row in rows:
        sid = cell(row, ci["id"]) or "?"
        kind = cell(row, ci["type"]).lower()
        pain = cell(row, ci["pain"])
        src = cell(row, ci["source type"]).lower()
        url = first_url(cell(row, ci["url"]))
        published = parse_date(cell(row, ci["published"]))
        if kind and kind not in SIGNAL_TYPES:
            problems.append("signal %s: type %r is not one of %s" % (sid, kind, ", ".join(sorted(SIGNAL_TYPES))))
        if src and src not in SOURCE_TYPES:
            problems.append("signal %s: source type %r is not one of %s" % (sid, src, ", ".join(sorted(SOURCE_TYPES))))
        if src in SOURCE_TYPES:
            kinds.add(src)
        for p in re.findall(r"P\d+", pain):
            pains.add(p)
        if kind in ("workaround", "spend"):
            workaround += 1
        if published and months_between(published, now) <= t("max_age_months"):
            dated += 1
            if months_between(published, now) < t("recent_window_months"):
                recent += 1
            if url:
                linked_dated += 1
                for p in re.findall(r"P\d+", pain):
                    pain_sites.setdefault(p, set()).add(site_of(url))
        if url and not parse_date(cell(row, ci["checked"])):
            warnings.append("signal %s has a link but no Checked date" % sid)
    if linked_dated < t("signals_linked_dated"):
        problems.append("evidence.md has %d signals with a link and a published date within %d months; needs %d"
                        % (linked_dated, t("max_age_months"), t("signals_linked_dated")))
    if len(kinds) < t("source_types"):
        problems.append("evidence.md has %d source types; needs %d" % (len(kinds), t("source_types")))
    if len(pains) < t("distinct_pains"):
        problems.append("evidence.md has %d distinct pains; needs %d" % (len(pains), t("distinct_pains")))
    two = sum(1 for sites in pain_sites.values() if len(sites) >= 2)
    if t("pains_two_domains") and two < t("pains_two_domains"):
        problems.append("evidence.md has %d pains backed by 2 different domains; needs %d" % (two, t("pains_two_domains")))
    if workaround < t("workaround_or_spend"):
        problems.append("evidence.md has %d workaround or spend signals; needs %d" % (workaround, t("workaround_or_spend")))
    if t("recent_share_pct") and dated and recent * 100 < t("recent_share_pct") * dated:
        problems.append("only %d of %d dated signals are within %d months; needs %d%%"
                        % (recent, dated, t("recent_window_months"), t("recent_share_pct")))
    basics = [l for l in (find_section(secs, "Four basics") or []) if re.match(r"^\s*([-*|]|\d+[.)])", l)]
    for label in FOUR_BASICS:
        line = next((l for l in basics if label in l.lower()), None)
        if line is None:
            problems.append("evidence.md ## Four basics has no '%s' line" % label)
        elif not (first_url(line) or "missing" in line.lower()):
            problems.append("evidence.md four basics '%s' has no link and is not marked missing" % label)
    size_kb = os.path.getsize(path) / 1024.0
    if size_kb >= t("max_kb"):
        problems.append("evidence.md is %.1f KB; keep it under %d KB" % (size_kb, t("max_kb")))
    elif size_kb > t("warn_kb"):
        warnings.append("evidence.md is %.1f KB; above %d KB it crowds every adhd branch" % (size_kb, t("warn_kb")))
    summary = find_section(secs, "Summary for judges") or []
    if len(" ".join(summary).split()) > 250:
        warnings.append("evidence.md ## Summary for judges is over 250 words")
    verifier = os.path.join(model.run, "raw", "evidence-verifier.md")
    if not os.path.isfile(verifier):
        problems.append("raw/evidence-verifier.md is missing")
    else:
        vtext = read_text(verifier)
        last = [l.strip() for l in vtext.split("\n") if l.strip()]
        if not last or last[-1] != "VERIFIER: PASS":
            problems.append("raw/evidence-verifier.md does not end with VERIFIER: PASS")
        if len(set(URL_RE.findall(vtext))) < t("verifier_links"):
            problems.append("raw/evidence-verifier.md records %d links opened; needs %d"
                            % (len(set(URL_RE.findall(vtext))), t("verifier_links")))
    return problems, warnings


def load_ideas(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_ideas(data):
    problems = []
    if not isinstance(data, list):
        return ["ideas.json is not a JSON array"]
    seen = set()
    for pos, item in enumerate(data):
        where = "item %d" % (pos + 1)
        if not isinstance(item, dict):
            problems.append("%s is not an object" % where)
            continue
        iid = item.get("id")
        if not isinstance(iid, str) or not IDEA_ID.match(iid):
            problems.append("%s: id %r does not match ^[A-Za-z0-9_-]{1,16}$" % (where, iid))
        else:
            where = iid
            if iid in seen:
                problems.append("%s: duplicate id" % iid)
            seen.add(iid)
        for key in ("title", "pitch", "frame"):
            if not isinstance(item.get(key), str) or not item.get(key).strip():
                problems.append("%s: %s is missing or empty" % (where, key))
        basis = item.get("basis")
        if not isinstance(basis, dict):
            problems.append("%s: basis is missing" % where)
        else:
            if basis.get("type") not in ("evidence", "prior-art", "argument"):
                problems.append("%s: basis.type %r is not evidence, prior-art or argument" % (where, basis.get("type")))
            if not isinstance(basis.get("text"), str):
                problems.append("%s: basis.text is not a string" % where)
            links = basis.get("links")
            if not isinstance(links, list) or not all(isinstance(x, str) for x in links):
                problems.append("%s: basis.links is not an array of strings" % where)
        scores = item.get("scores")
        if not isinstance(scores, dict):
            problems.append("%s: scores is missing" % where)
        else:
            values = {}
            for key in ("novelty", "viability", "fit", "weighted"):
                v = scores.get(key)
                if isinstance(v, bool) or not isinstance(v, (int, float)):
                    problems.append("%s: scores.%s is not a number" % (where, key))
                elif key != "weighted" and not 0 <= v <= 10:
                    problems.append("%s: scores.%s %s is outside 0 to 10" % (where, key, v))
                else:
                    values[key] = v
            if len(values) == 4:
                expect = 0.35 * values["novelty"] + 0.40 * values["viability"] + 0.25 * values["fit"]
                if abs(values["weighted"] - expect) > 0.01:
                    problems.append("%s: scores.weighted %s should be %.2f (0.35 novelty + 0.40 viability + 0.25 fit)"
                                    % (where, values["weighted"], expect))
        if not isinstance(item.get("cluster"), str):
            problems.append("%s: cluster is not a string" % where)
        if not isinstance(item.get("deepened"), bool):
            problems.append("%s: deepened is not true or false" % where)
        if "deepening" in item and not isinstance(item["deepening"], str):
            problems.append("%s: deepening is not a string" % where)
    return problems


def exit_2(model, size, pending):
    path = os.path.join(model.run, "ideas.json")
    if not os.path.isfile(path):
        return ["ideas.json is missing"], []
    try:
        data = load_ideas(path)
    except ValueError as err:
        return ["ideas.json does not parse: %s" % one_line(err)], []
    problems = validate_ideas(data)
    if problems:
        return problems, []
    t = lambda key: T("2", key, size)
    if len(data) < t("ideas"):
        problems.append("ideas.json holds %d ideas; needs %d" % (len(data), t("ideas")))
    frames = {i["frame"] for i in data if i.get("frame") != "user"}
    if len(frames) < t("frames"):
        problems.append("ideas.json ideas come from %d frames; needs %d" % (len(frames), t("frames")))
    if not os.path.isfile(os.path.join(model.run, "ideas.md")):
        problems.append("ideas.md is missing")
    idea = model.head.get("idea", "")
    if idea and idea.lower() not in ("none", "") and "TODO" not in idea:
        u = next((i for i in data if i.get("id") == "U01"), None)
        if u is None:
            problems.append("the Brief holds a user idea but ideas.json has no U01")
        elif u.get("frame") != "user":
            problems.append("U01 frame is %r; it must be 'user'" % u.get("frame"))
    return problems, []


def tournament_not_entered(run):
    path = os.path.join(run, "tournament.md")
    out = set()
    if os.path.isfile(path):
        text = read_text(path)
        for match in re.finditer(r"\*\*Not entered:\*\*\s*([A-Za-z0-9_-]{1,16})", text):
            out.add(match.group(1))
        for match in re.finditer(r"\*\*Merge:\*\*\s*\S+\s+absorbed\s+([A-Za-z0-9_,\s-]+?)\.", text):
            out.update(x.strip() for x in match.group(1).split(",") if x.strip())
    return out


def exit_3(model, size, pending):
    problems = []
    run = model.run
    try:
        ideas = load_ideas(os.path.join(run, "ideas.json"))
        ids = [i.get("id") for i in ideas if isinstance(i, dict)]
    except (OSError, ValueError):
        return ["ideas.json is missing or does not parse"], []
    pa_path = os.path.join(run, "prior-art.json")
    try:
        prior = load_ideas(pa_path)
        if not isinstance(prior, list):
            raise ValueError("not an array")
    except (OSError, ValueError) as err:
        return ["prior-art.json is missing or does not parse (%s)" % one_line(err)], []
    entries = {e.get("id"): e for e in prior if isinstance(e, dict)}
    merged = {m for e in prior if isinstance(e, dict) for m in (e.get("merged_from") or [])}
    outside = tournament_not_entered(run)
    for iid in ids:
        if iid not in entries and iid not in merged and iid not in outside:
            problems.append("prior-art.json has no entry for %s, and tournament.md does not list it as not entered" % iid)
    t = lambda key: T("3", key, size)
    for iid, e in entries.items():
        if e.get("entered_tournament") is False:
            continue
        products, papers = e.get("products") or [], e.get("papers") or []
        if len(products) > t("max_products"):
            problems.append("%s: prior-art lists %d products; at most %d" % (iid, len(products), t("max_products")))
        if any(not first_url((p or {}).get("url", "")) for p in products):
            problems.append("%s: a nearest product has no link" % iid)
        if len(papers) > t("max_papers"):
            problems.append("%s: prior-art lists %d papers; at most %d" % (iid, len(papers), t("max_papers")))
        if any(not (p or {}).get("url") for p in papers):
            problems.append("%s: a nearest paper has no link" % iid)
        if not str(e.get("difference") or "").strip():
            problems.append("%s: prior-art has no difference statement" % iid)
        nd = e.get("novelty_distance")
        if isinstance(nd, bool) or not isinstance(nd, (int, float)) or not 0 <= nd <= t("novelty_max"):
            problems.append("%s: novelty_distance %r is not 0 to %d" % (iid, nd, t("novelty_max")))
        feas = e.get("feasibility") or {}
        if not str(feas.get("key_risk") or "").strip() or not str(feas.get("cheapest_test") or "").strip():
            problems.append("%s: prior-art lacks a key risk or a cheapest test" % iid)
    for name in ("tournament.md", "shortlist.md"):
        if not os.path.isfile(os.path.join(run, name)):
            problems.append("%s is missing" % name)
    rec, strict = pending_or_latest(model, "3", pending)
    if not strict:
        return problems, ["pick=, runners= and the Human rank are checked when step 3 is recorded"]
    pick = rec.get("pick", "")
    if not pick:
        problems.append("the step 3 record needs pick=<id> (--set pick=...)")
    elif pick not in ids:
        problems.append("pick %s is not an idea in ideas.json" % pick)
    if "runners" not in rec:
        problems.append("the step 3 record needs runners=<id,id> or runners=none")
    else:
        for r in [x for x in rec.get("runners", "").split(",") if x and x != "none"]:
            if r not in ids:
                problems.append("runner-up %s is not an idea in ideas.json" % r)
            if r == pick:
                problems.append("runner-up %s is the pick" % r)
    if pick and os.path.isfile(os.path.join(run, "shortlist.md")):
        header, rows = table_with(read_text(os.path.join(run, "shortlist.md")).split("\n"), ["id", "human rank"])
        row = next((r for r in rows or [] if cell(r, col(header, "id")) == pick), None) if header else None
        if row is None:
            if not re.search(r"outside\b.*\bshortlist", rec.get("note", ""), re.I):
                problems.append("pick %s is not on the shortlist; put the reason in the note ('outside the shortlist: ...')" % pick)
        elif not cell(row, col(header, "human rank", prefix=True)):
            problems.append("shortlist.md gives pick %s no Human rank" % pick)
    return problems, []


def csv_rows(run):
    path = os.path.join(run, "raw", "purchase-intent.csv")
    if not os.path.isfile(path):
        return None, []
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        return reader.fieldnames or [], list(reader)


def exit_4(model, size, pending):
    problems = []
    run = model.run
    path = os.path.join(run, "demand.md")
    if not os.path.isfile(path):
        return ["demand.md is missing"], []
    text = read_text(path)
    lines = [l for l in text.split("\n") if l.startswith("DEMAND VERDICT:")]
    verdict = ""
    if len(lines) != 1:
        problems.append("demand.md has %d DEMAND VERDICT: lines; it needs exactly one" % len(lines))
    else:
        match = re.match(r"DEMAND VERDICT:\s*(GO|NARROW|PIVOT|KILL|DEFER)\b", lines[0])
        if not match:
            problems.append("the DEMAND VERDICT: line names no verdict (GO, NARROW, PIVOT, KILL or DEFER)")
        else:
            verdict = match.group(1)
    rec, strict = pending_or_latest(model, "4", pending)
    if verdict and rec.get("verdict") and rec["verdict"] != verdict:
        problems.append("the record says verdict=%s but demand.md says %s" % (rec["verdict"], verdict))
    secs = sections(text)
    stage_line = " ".join(find_section(secs, "Forcing questions") or [])
    match = re.search(r"Stage:\s*(pre-product|users|paying)", stage_line, re.I)
    stage = match.group(1).lower() if match else model.head.get("stage", "")
    if stage not in STAGES:
        problems.append("demand.md ## Forcing questions names no Stage: pre-product, users or paying")
    header, rows = table_with(find_section(secs, "Forcing questions"), ["q", "question", "answer", "tag"])
    tags = {}
    if header is None:
        problems.append("demand.md ## Forcing questions has no | Q | Question | Answer | Tag | Source | table")
    else:
        for row in rows:
            q = cell(row, col(header, "q")).upper()
            answer, tag = cell(row, col(header, "answer")), cell(row, col(header, "tag"))
            if not q:
                continue
            if not answer:
                problems.append("forcing question %s has no answer" % q)
            if not re.match(r"^\[(Evidence: .+|User-reported|Unknown)\]$", tag):
                problems.append("forcing question %s tag %r is not [Evidence: link], [User-reported] or [Unknown]" % (q, tag))
            tags[q] = tag
        for q in ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]:
            if q not in tags:
                problems.append("demand.md forcing questions lack %s" % q)
    if verdict == "GO" and stage in DECIDING:
        for q in DECIDING[stage]:
            if tags.get(q) == "[Unknown]":
                problems.append("deciding question %s is [Unknown], which blocks GO" % q)
    header, rows = table_with(find_section(secs, "Demand gaps"), ["gap", "status"])
    if header is None:
        problems.append("demand.md ## Demand gaps has no | Gap | Status | Link | table")
    else:
        found = {}
        for row in rows:
            gap = cell(row, col(header, "gap")).lower()
            status = cell(row, col(header, "status")).lower()
            for name in GAPS:
                if gap.startswith(name):
                    found[name] = status
        for name in GAPS:
            if name not in found:
                problems.append("demand.md demand gaps lack '%s'" % name)
            elif not found[name].startswith(GAP_STATUSES):
                problems.append("demand gap '%s' status %r is not closed, partly closed or open" % (name, found[name]))
    header, rows = table_with(find_section(secs, "Kill assumptions"), ["claim", "kill criterion", "cheapest test"])
    good = 0
    if header is not None:
        good = sum(1 for r in rows if cell(r, col(header, "claim")) and cell(r, col(header, "kill criterion", True))
                   and cell(r, col(header, "cheapest test", True)))
    if good < T("4", "kill_assumptions", size):
        problems.append("demand.md has %d kill assumptions with a kill criterion and a cheapest test; needs %d"
                        % (good, T("4", "kill_assumptions", size)))
    for name in ("Pre-mortem", "Outside read"):
        body = find_section(secs, name)
        if body is None or not nonempty(body):
            problems.append("demand.md ## %s is missing or empty (write 'skipped: <reason>' when it did not run)" % name)
    body = find_section(secs, "Evidence against")
    if body is None or not nonempty(body):
        problems.append("demand.md ## Evidence against is missing or empty; list what argues against demand, with links")
    if verdict == "NARROW":
        segment = label_value(text.split("\n"), "Segment")
        ppath = os.path.join(run, "raw", "prereg.md")
        named = ""
        if os.path.isfile(ppath):
            named = " ".join(nonempty(find_section(sections(read_text(ppath)), "Segments for NARROW") or []))
        if not segment:
            problems.append("NARROW needs a 'Segment: <name>' line in demand.md that names a segment from the pre-registration")
        elif not named:
            problems.append("NARROW needs raw/prereg.md with a filled ## Segments for NARROW section")
        else:
            seg = segment.strip().strip("*`").strip().rstrip(".").strip()
            if seg.lower() not in named.lower():
                problems.append("demand.md Segment %r is not named in raw/prereg.md ## Segments for NARROW" % seg)
    prereg_value, prereg_date = model.prereg_ref("4")
    fields, rows = csv_rows(run)
    if prereg_value:
        name, _, digest = prereg_value.rpartition("#")
        current = h12_of(run, name)
        if current != digest:
            problems.append("raw/prereg.md changed after pre-registration (%s -> %s)" % (digest, current))
    completed = 0
    if fields is not None:
        intents = [f for f in fields if f.startswith("intent_")]
        for col_name in ("respondent", "date", "screener_pass"):
            if col_name not in fields:
                problems.append("raw/purchase-intent.csv has no %s column" % col_name)
        if not intents:
            problems.append("raw/purchase-intent.csv has no intent_<id> column")
        for row in rows:
            rid = (row.get("respondent") or "?").strip()
            if any("@" in (v or "") for v in row.values() if isinstance(v, str)):
                problems.append("raw/purchase-intent.csv row %s holds an email address; keep names and emails out" % rid)
            raw_date = (row.get("date") or "").strip()
            try:
                d = datetime.date.fromisoformat(raw_date)
            except ValueError:
                problems.append("raw/purchase-intent.csv row %s date %r is not YYYY-MM-DD" % (rid, raw_date))
                continue
            if prereg_date and raw_date < prereg_date:
                problems.append("raw/purchase-intent.csv row %s is dated %s, before the pre-registration (%s)"
                                % (rid, raw_date, prereg_date))
            passed = (row.get("screener_pass") or "").strip().lower() in ("yes", "y", "true", "1", "pass")
            scored = intents and all((row.get(k) or "").strip() in ("1", "2", "3", "4", "5") for k in intents)
            if passed and scored and d:
                completed += 1
    if verdict in ("GO", "NARROW"):
        body, capture = [], False
        for line in text.split("\n"):
            if re.match(r"^#{2,4} .*paying customers", line, re.I):
                capture = True
                continue
            if capture and re.match(r"^#{2,4} ", line):
                capture = False
            if capture:
                body.append(line)
        paying = len(set(URL_RE.findall("\n".join(body))))
        enough_test = completed >= T("4", "completed_rows", size) and prereg_value
        enough_paying = stage == "paying" and paying >= T("4", "paying_customers", size)
        if not (enough_test or enough_paying):
            if not prereg_value:
                problems.append("%s needs a pre-registration (state.py prereg, then a waiting record with prereg=)" % verdict)
            problems.append("%s needs %d completed rows in raw/purchase-intent.csv (has %d), or %d linked paying customers at stage paying (has %d)"
                            % (verdict, T("4", "completed_rows", size), completed, T("4", "paying_customers", size), paying))
        test_section = " ".join(find_section(secs, "Purchase-intent test") or [])
        if enough_test and "precision" not in test_section.lower():
            problems.append("demand.md ## Purchase-intent test has no precision note")
    if strict and verdict == "DEFER" and not rec.get("quote"):
        problems.append("DEFER needs the user's quoted words (--quote)")
    warnings = []
    if fields is not None and "channel" in fields:
        counts = {}
        for row in rows:
            counts[(row.get("channel") or "").strip().lower()] = counts.get((row.get("channel") or "").strip().lower(), 0) + 1
        for channel, n in sorted(counts.items()):
            if channel and n > 5:
                warnings.append("channel %r has %d respondents; the pre-registered cap is 5 per channel" % (channel, n))
    return problems, warnings


def exit_5(model, size, pending):
    problems = []
    run = model.run
    path = os.path.join(run, "competitor-landscape.md")
    if not os.path.isfile(path):
        return ["competitor-landscape.md is missing"], []
    text = read_text(path)
    secs = sections(text)
    header, rows = table_with(find_section(secs, "Comparison matrix"), MATRIX_COLUMNS)
    if header is None:
        problems.append("competitor-landscape.md ## Comparison matrix lacks a column: " + ", ".join(MATRIX_COLUMNS))
        rows = []
    rows = [r for r in rows if cell(r, col(header, "name"))] if header else []
    trail = find_section(secs, "Search trail") or []
    dated = sum(1 for l in trail if DATE_RE.search(l))
    need = T("5", "direct_rivals", size)
    if len(rows) < need and dated < T("5", "dated_searches", size):
        problems.append("the matrix covers %d rivals; needs %d, or a ## Search trail with %d dated searches (has %d)"
                        % (len(rows), need, T("5", "dated_searches", size), dated))
    for r in rows:
        name = cell(r, col(header, "name"))
        joined = " ".join(r)
        refs = re.findall(r"teardown-[A-Za-z0-9.-]+?\.md", joined)
        if "not assessed" in joined.lower():
            continue
        if not refs:
            problems.append("rival %s has no teardown status (teardown-<domain>.md or 'not assessed: <reason>')" % name)
        for ref in refs:
            if not os.path.isfile(os.path.join(run, "competitors", ref)):
                problems.append("rival %s cites competitors/%s, which does not exist" % (name, ref))
    if find_section(secs, "Contradictions with demand.md") is None:
        problems.append("competitor-landscape.md has no ## Contradictions with demand.md section")
    rec, _ = pending_or_latest(model, "5", pending)
    problems += verifier_critical(run, "raw/competitors-verifier.md", rec)
    return problems, []


def verifier_critical(run, rel, rec):
    path = os.path.join(run, rel)
    if not os.path.isfile(path):
        return ["%s is missing" % rel]
    match = re.search(r"Critical issues:\**\s*(\d+)", read_text(path), re.I)
    if not match:
        return ["%s states no 'Critical issues: <n>' count" % rel]
    if int(match.group(1)) > 0 and not rec.get("quote"):
        return ["%s reports %s critical issues; fix them, or pass the user's waiver quote" % (rel, match.group(1))]
    return []


def exit_6(model, size, pending):
    problems = []
    run = model.run
    path = os.path.join(run, "sota.md")
    if not os.path.isfile(path):
        return ["sota.md is missing"], []
    text = read_text(path)
    secs = sections(text)
    for name in SOTA_SECTIONS:
        if find_section(secs, name) is None:
            problems.append("sota.md has no ## %s section" % name)
    if not re.search(r"^## Citation check: \d+ cited, \d+ resolved.*?, \d+ dropped", text, re.M):
        problems.append("sota.md has no '## Citation check: <n> cited, <n> resolved (...), <n> dropped' line")
    for name, pattern in (("Technical pack", r"\b\d{4}-\d{2}(?:-\d{2})?\b"), ("Academic pack", r"\b(?:19|20)\d{2}\b")):
        for header, rows in tables(find_section(secs, name) or []):
            for r in rows:
                if not re.search(pattern, " ".join(r)):
                    problems.append("sota.md %s row '%s' has no date" % (name, one_line(" ".join(r))[:60]))
    academic = find_section(secs, "Academic pack") or []
    if not nonempty(academic):
        problems.append("sota.md ## Academic pack is empty; write the pack or an 'N/A: <reason>' line")
    rec, _ = pending_or_latest(model, "6", pending)
    problems += verifier_critical(run, "raw/sota-verifier.md", rec)
    return problems, []


def plan_sections(run):
    path = os.path.join(run, "PLAN.md")
    if not os.path.isfile(path):
        return None, None
    text = read_text(path)
    return text, sections(text)


def exit_7a(model, size, pending):
    path = os.path.join(model.run, "work", "decision-map.md")
    if not os.path.isfile(path):
        return ["work/decision-map.md is missing"], []
    text = read_text(path)
    if re.search(r"accept all remaining recommendations", text, re.I):
        return [], []
    open_items, inside = [], False
    for line in text.split("\n"):
        if re.match(r"^#{2,4}\s+Load-bearing(?!\s+layers)", line, re.I):
            inside = True
            continue
        if re.match(r"^#{2,4}\s", line):
            inside = False
        if inside and re.match(r"^\s*[-*]\s*\[ \]", line):
            open_items.append(one_line(line)[:80])
    return ["decision map item still open: %s" % x for x in open_items], []


def exit_7b(model, size, pending):
    problems = []
    text, secs = plan_sections(model.run)
    if text is None:
        return ["PLAN.md is missing"], []
    body = secs.get(PLAN_HEADINGS[2][3:], [])
    items = [l for l in body if re.match(r"^\s*[-*]\s*\[[ xX]\]\s*F\d+", l)
             and re.search(r"done when:\s*\S", l, re.I)]
    if len(items) < T("7b", "finish_items", size):
        problems.append("PLAN.md section 3 has %d finish-list items with 'Done when:'; needs %d"
                        % (len(items), T("7b", "finish_items", size)))
    golden = os.path.join(model.run, "golden")
    count = 0
    if os.path.isdir(golden):
        for root, dirs, files in os.walk(golden):
            count += sum(1 for f in files if not f.startswith("."))
    if count < T("7b", "golden_files", size):
        problems.append("golden/ holds %d files; needs %d" % (count, T("7b", "golden_files", size)))
    return problems, []


def log_section(run, name):
    path = os.path.join(run, "PLAN-REVIEW-LOG.md")
    if not os.path.isfile(path):
        return None
    return find_section(sections(read_text(path)), name)


def exit_7c(model, size, pending):
    body = log_section(model.run, "Design It Twice")
    if body is None or not nonempty(body):
        return ["PLAN-REVIEW-LOG.md has no filled ## Design It Twice section"], []
    return [], []


def selection_problems(lines, where):
    problems = ["%s lacks '%s:'" % (where, label) for label in SELECTION_LABELS if label_value(lines, label) is None]
    finalists = label_value(lines, "Finalists")
    if finalists is not None and not re.search(r"\bwildcard\b", finalists, re.I):
        problems.append("%s 'Finalists:' names no wildcard (mark exactly one finalist as the wildcard)" % where)
    return problems


def exit_7d(model, size, pending):
    problems = []
    path = os.path.join(model.run, "work", "decision-map.md")
    layers, inside = [], False
    if os.path.isfile(path):
        for line in read_text(path).split("\n"):
            if re.match(r"^#{2,4}\s+Load-bearing layers", line, re.I):
                inside = True
                continue
            if re.match(r"^#{2,4}\s", line):
                inside = False
            match = re.match(r"^\s*[-*]\s*(?:\[[ xX]\]\s*)?`?([a-z0-9][a-z0-9-]*)`?", line) if inside else None
            if match:
                layers.append(match.group(1))
    if not layers:
        return ["work/decision-map.md has no '### Load-bearing layers' list"], []
    for layer in layers:
        rel = "work/selection/%s.md" % layer
        full = os.path.join(model.run, rel)
        if not os.path.isfile(full):
            problems.append("%s is missing" % rel)
        else:
            problems += selection_problems(read_text(full).split("\n"), rel)
    return problems, []


def exit_7e(model, size, pending):
    problems = []
    base = os.path.join(model.run, "work", "bakeoff")
    for name in ("brief.md", "key.md"):
        if not os.path.isfile(os.path.join(base, name)):
            problems.append("work/bakeoff/%s is missing" % name)
    for order in ("judge-AB", "judge-BA"):
        found = False
        if os.path.isdir(base):
            for entry in sorted(os.listdir(base)):
                folder = os.path.join(base, entry)
                if entry.startswith(order) and os.path.isdir(folder):
                    for f in os.listdir(folder):
                        # Only a seat's answer file (.md) counts. council.sh also leaves prompt.txt, whose
                        # reply form would match, and the seats' logs; a seat whose status is not OK is ignored.
                        fp = os.path.join(folder, f)
                        if not (f.endswith(".md") and os.path.isfile(fp)):
                            continue
                        status = os.path.join(folder, f[:-3] + ".status")
                        if os.path.isfile(status) and not read_text(status).lstrip().startswith("OK"):
                            continue
                        if re.search(r"^\W*WINNER:\s*(A|B|TIE)\b", read_text(fp), re.M):
                            found = True
        if not found:
            problems.append("work/bakeoff/%s*/ holds no judge answer (a seat's .md file with an OK status) with a WINNER: line" % order)
    body = log_section(model.run, "Bake-off")
    if body is None or not nonempty(body):
        problems.append("PLAN-REVIEW-LOG.md has no filled ## Bake-off section")
    return problems, []


def plan_heading_problems(text):
    problems, pos = [], -1
    lines = [l.rstrip() for l in text.split("\n")]
    if not any(l.startswith("# PLAN — ") for l in lines):
        problems.append("PLAN.md has no '# PLAN — <product>: <wedge>' title")
    for heading in PLAN_HEADINGS:
        idx = next((i for i, l in enumerate(lines) if l == heading), None)
        if idx is None:
            problems.append("PLAN.md lacks the heading '%s'" % heading)
        elif idx < pos:
            problems.append("PLAN.md heading '%s' is out of order" % heading)
        else:
            pos = idx
    return problems


def exit_7f(model, size, pending):
    text, _ = plan_sections(model.run)
    if text is None:
        return ["PLAN.md is missing"], []
    return plan_heading_problems(text), []


def exit_7g(model, size, pending):
    body = log_section(model.run, "Senior review")
    if body is None:
        return ["PLAN-REVIEW-LOG.md has no ## Senior review section"], []
    header, rows = table_with(body, ["severity", "decision"])
    if header is None:
        if re.search(r"no blockers", " ".join(body), re.I):
            return [], []
        return ["## Senior review has no | ID | Severity | Finding | Decision | Reason | table (or a 'No blockers or majors' line)"], []
    problems = []
    for r in rows:
        sev = cell(r, col(header, "severity")).lower()
        dec = cell(r, col(header, "decision")).lower()
        if sev.startswith(("blocker", "major")) and not re.search(r"\b(accept|reject)", dec):
            problems.append("senior review finding %s (%s) has no accept or reject decision"
                            % (cell(r, col(header, "id")) or "?", sev))
    return problems, []


def spike_problem(secs):
    body = " ".join(secs.get(PLAN_HEADINGS[8][3:], []))
    if not re.search(r"Verdict:\**\s*(CONFIRMED|REFUTED|INCONCLUSIVE)\b|SKIPPED:\s*\S", body):
        return ["PLAN.md section 9 has no 'Verdict: CONFIRMED|REFUTED|INCONCLUSIVE' and no 'SKIPPED: <reason>'"]
    return []


def exit_7h(model, size, pending):
    text, secs = plan_sections(model.run)
    if text is None:
        return ["PLAN.md is missing"], []
    problems = spike_problem(secs)
    body = " ".join(secs.get(PLAN_HEADINGS[8][3:], []))
    if re.search(r"Verdict:\**\s*(CONFIRMED|REFUTED|INCONCLUSIVE)\b", body):
        value, _ = model.prereg_ref("7h")
        if not value:
            problems.append("PLAN.md section 9 has a spike Verdict, but no 7h record carries prereg=spike/prereg.md#<h12>"
                            " (state.py prereg <run> --spike, then a 7h running record, before the spike)")
        else:
            name, _, digest = value.rpartition("#")
            current = h12_of(model.run, name)
            if current != digest:
                problems.append("spike/prereg.md changed after pre-registration (%s -> %s)" % (digest, current))
    return problems, []


LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
HEX64_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])")
PENDING_RE = re.compile(r"^\s*pending\s+(?:step\s+)?(?:7[a-k]|8)\b", re.I)


def packet_problems(run, text):
    """D7: PLAN.md must stand alone inside the build packet. One problem line per offending line."""
    problems, fence, heading = [], False, ""
    for number, line in enumerate(text.split("\n"), 1):
        if line.startswith("## "):
            heading = line
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
        for bad in ("/Users/", "~/", "file://"):
            if bad in line:
                problems.append("PLAN.md line %d holds a local path (%s); link inside the build packet, or write $HOME"
                                " for a user's home folder" % (number, bad))
                break
        if re.match(r"^[\s*_`>#-]*VERDICT:", line):
            problems.append("PLAN.md line %d starts with VERDICT:; the review status lives in STATE.md and"
                            " PLAN-REVIEW-LOG.md" % number)
        if HEX64_RE.search(line):
            problems.append("PLAN.md line %d holds a 64-character hex hash; a hash inside PLAN.md changes PLAN.md's"
                            " own hash, so keep it in STATE.md and the review log" % number)
        if fence or line.lstrip().startswith(("```", "~~~")):
            continue
        prose = re.sub(r"`[^`]*`", "", line)
        if re.search(r"\bTODO\b|\bTBD\b|\?\?", prose):
            problems.append("PLAN.md line %d holds TODO, TBD or ??; settle it, or move it to section 14 as an open"
                            " question" % number)
        if PENDING_RE.match(prose) and heading != PLAN_HEADINGS[8]:
            problems.append("PLAN.md line %d still reads '%s'; fill the section" % (number, prose.strip()[:40]))
        for target in LINK_RE.findall(prose):
            t = target.strip()
            if t.startswith("#") or re.match(r"^[A-Za-z][A-Za-z0-9+.-]*:", t):
                continue
            path = unquote(t.split("#", 1)[0].split("?", 1)[0])
            while path.startswith("./"):
                path = path[2:]
            if not path.startswith(PACKET_PREFIXES):
                problems.append("PLAN.md line %d links %s, outside the build packet (golden/, spike/, PLAN-REVIEW-LOG.md,"
                                " builder-check.md, CONTEXT.md or a #anchor)" % (number, t))
            elif ".." in path.split("/") or not os.path.exists(os.path.join(run, path)):
                problems.append("PLAN.md line %d links %s, which does not exist in the run folder" % (number, t))
    return problems


def lint_plan(model):
    """The plan checks of check --exit 7i. Returns a list of problem lines."""
    text, secs = plan_sections(model.run)
    if text is None:
        return ["PLAN.md is missing"]
    problems = plan_heading_problems(text)
    problems += packet_problems(model.run, text)
    lines = text.split("\n")
    top = []
    for l in lines:
        if l.startswith("## "):
            break
        top.append(l)
    demand = next((l for l in top if l.startswith("> Demand:")), None)
    degraded = next((l for l in top if l.startswith("> Degraded:")), None)
    verdict = model.verdict4()
    expect = {"GO": "GO", "NARROW": "NARROW", "DEFER": "UNTESTED", "SKIPPED": "UNTESTED"}.get(verdict)
    if demand is None:
        problems.append("PLAN.md has no '> Demand:' banner line")
    elif expect and not demand[len("> Demand:"):].strip().startswith(expect):
        problems.append("PLAN.md banner says '%s' but the log's demand verdict is %s (banner must start with %s)"
                        % (one_line(demand)[:60], verdict, expect))
    logged = model.degradations()
    if degraded is None:
        problems.append("PLAN.md has no '> Degraded:' banner line")
    else:
        body = degraded[len("> Degraded:"):].strip().lower()
        if not logged and body != "none":
            problems.append("PLAN.md banner lists degradations, but the gate log records none (write 'none')")
        for step, tool, fallback, _ in logged:
            if tool.lower() not in body and fallback.lower() not in body:
                problems.append("PLAN.md banner omits the degradation %s:%s recorded at step %s" % (tool, fallback, step))
    header, rows = table_with(secs.get(PLAN_HEADINGS[4][3:], []), BUDGET_COLUMNS)
    if header is None:
        problems.append("PLAN.md section 5 has no | Budget | [LB] | Target | Ceiling | Source | Measured | How measured | Status | table")
    else:
        if not [r for r in rows if cell(r, col(header, "budget"))]:
            problems.append("PLAN.md section 5 budgets table has no rows; a plan needs numbers to build against")
        for r in rows:
            name = cell(r, col(header, "budget"))
            lb = cell(r, col(header, "[lb]")).lower().strip("*")
            status = cell(r, col(header, "status"))
            if lb not in ("", "no", "-", "n", "–", "—") and "NEEDS CLARIFICATION" in status.upper():
                problems.append("[LB] budget '%s' is NEEDS CLARIFICATION" % name)
            if status and not re.match(r"^(measured|estimated|needs clarification)", status, re.I):
                problems.append("budget '%s' status %r is not measured, estimated or NEEDS CLARIFICATION" % (name, status))
    sec6 = secs.get(PLAN_HEADINGS[5][3:], [])
    records = sections("\n".join(sec6), level=3)
    if not records:
        problems.append("PLAN.md section 6 has no ### record for a load-bearing layer")
    for title, body in records.items():
        problems += selection_problems(body, "PLAN.md section 6 record '%s'" % title)
    header, rows = table_with(secs.get(PLAN_HEADINGS[6][3:], []), AD_COLUMNS)
    if header is None:
        problems.append("PLAN.md section 7 has no | AD-n | Decision | Binds | Prevents | Rule | table")
    elif not [r for r in rows if cell(r, col(header, "decision"))]:
        problems.append("PLAN.md section 7 decisions table has no rows")
    sec8 = secs.get(PLAN_HEADINGS[7][3:], [])
    header, rows = table_with(sec8, COMPLEXITY_COLUMNS)
    if header is None:
        problems.append("PLAN.md section 8 has no | Added part | Simpler alternative | Rejected because | Evidence | table")
    else:
        for r in rows:
            if cell(r, col(header, "added part")) and not cell(r, col(header, "rejected because", True)):
                problems.append("complexity row '%s' gives no reason the simpler alternative lost" % cell(r, col(header, "added part")))
    if not re.search(r"^\W*Rejected simpler architecture:\**\s*\S", "\n".join(sec8), re.M):
        problems.append("PLAN.md section 8 has no 'Rejected simpler architecture:' paragraph")
    problems += spike_problem(secs)
    milestones = sections("\n".join(secs.get(PLAN_HEADINGS[9][3:], [])), level=3)
    ms = {t: b for t, b in milestones.items() if re.match(r"^M\d+", t)}
    if not ms:
        problems.append("PLAN.md section 10 has no '### M1: <name>' milestone")
    for title, body in ms.items():
        tag = title.split(":")[0].strip()
        for label in ("Deliverable", "Proof", "Done when"):
            if label_value(body, label) is None:
                problems.append("milestone %s has no %s line" % (tag, label))
    if verdict == "DEFER":
        m1 = next((b for t, b in ms.items() if t.startswith("M1")), [])
        if "demand test" not in (" ".join(m1) + " " + next((t for t in ms if t.startswith("M1")), "")).lower():
            problems.append("TEST BUILD: milestone M1 must be the demand test")
    if not re.search(r"PROOF_CMD:\s*\S", "\n".join(secs.get(PLAN_HEADINGS[10][3:], []))):
        problems.append("PLAN.md section 11 has no 'PROOF_CMD: <command>' line")
    return problems


def exit_7i(model, size, pending):
    problems = lint_plan(model)
    path = os.path.join(model.run, "builder-check.md")
    if not os.path.isfile(path):
        return problems + ["builder-check.md is missing"], []
    text = read_text(path)
    current = h12_of(model.run, "PLAN.md")
    if current not in text:
        problems.append("builder-check.md does not name the current PLAN.md hash %s" % current)
    match = re.search(r"High-cost open:\s*(\d+)", text)
    if not match:
        problems.append("builder-check.md has no 'High-cost open: <n>' line")
    elif int(match.group(1)) > T("7i", "high_cost_open", size):
        problems.append("builder-check.md says High-cost open: %s; needs %d" % (match.group(1), T("7i", "high_cost_open", size)))
    return problems, []


def approval_problems(model, rec, plan=None):
    plan = plan or os.path.join(model.run, "PLAN.md")
    approved = rec.get("approved", "")
    name, _, digest = approved.rpartition("#")
    if not approved:
        return ["no approved=PLAN.md#<sha256> recorded at step 7j"]
    if not os.path.isfile(plan):
        return ["%s is missing" % plan]
    current = path_hash(plan)
    if digest != current:
        return ["PLAN.md changed after approval (%s -> %s); run a delta round in the same Codex thread"
                % (digest[:12], current[:12])]
    return []


def exit_7j(model, size, pending):
    rec, _ = pending_or_latest(model, "7j", pending)
    problems = approval_problems(model, rec)
    digest = rec.get("approved", "").rpartition("#")[2]
    bpath, ppath = os.path.join(model.run, "builder-check.md"), os.path.join(model.run, "PLAN.md")
    if digest:
        btext = read_text(bpath) if os.path.isfile(bpath) else ""
        if digest[:12] not in btext:
            problems.append("builder-check.md does not name the approved PLAN.md hash %s; run the delta builder check"
                            % digest[:12])
        elif os.path.isfile(ppath) and not re.search(r"^Spec hash:\s*%s\b" % git_blob_hash(ppath), btext, re.M):
            problems.append("builder-check.md has no 'Spec hash: %s' line (git hash-object PLAN.md); end its last section"
                            " with it, so codex-build and to-tickets skip their own check" % git_blob_hash(ppath))
    review = rec.get("review", "")
    if review == "APPROVED":
        pass
    elif review in ("USER-OVERRIDE", "DEGRADED-REVIEW"):
        if not rec.get("quote"):
            problems.append("review=%s needs the user's quote" % review)
    else:
        problems.append("the 7j record needs review=APPROVED, USER-OVERRIDE or DEGRADED-REVIEW")
    return problems, []


def exit_7k(model, size, pending):
    rec, strict = pending_or_latest(model, "7k", pending)
    if not strict:
        return [], ["the sign-off quote is checked when step 7k is recorded"]
    return ([] if rec.get("quote") else ["sign-off needs the user's quote (--quote)"]), []


def exit_8(model, size, pending):
    rec, strict = pending_or_latest(model, "8", pending)
    problems = []
    for key in ("builder", "repo"):
        if strict and not rec.get(key):
            problems.append("the step 8 record needs %s= (--set %s=...)" % (key, key))
    repo = rec.get("repo", "")
    plan = None if repo in ("", "none") else os.path.join(repo, "PLAN.md")
    problems += check_for(model, "8", plan)
    return problems, []


EXIT = {"0": exit_0, "1": exit_1, "2": exit_2, "3": exit_3, "4": exit_4, "5": exit_5, "6": exit_6,
        "7a": exit_7a, "7b": exit_7b, "7c": exit_7c, "7d": exit_7d, "7e": exit_7e, "7f": exit_7f,
        "7g": exit_7g, "7h": exit_7h, "7i": exit_7i, "7j": exit_7j, "7k": exit_7k, "8": exit_8}


def check_for(model, step, plan=None):
    problems = model.needs_hold(step)
    if step == "8":
        g = model.latest.get("7j")
        if not g or g["status"] not in FINAL:
            problems.append("step 7j has no final review record")
        else:
            problems += approval_problems(model, g, plan)
    return problems


# --------------------------------------------------------------------------------------
# explain: the checks and thresholds per step
# --------------------------------------------------------------------------------------
def pair(step, key, fmt="≥{}"):
    full, lite = THRESHOLDS[step][key]
    return "%s full / %s lite" % (fmt.format(full), fmt.format(lite) if lite else "not checked")


def explain_lines(step):
    th = THRESHOLDS.get(step, {})
    lines = []
    if step == "1":
        lines = [
            "signals with a link and a published date within %d months: %s" % (th["max_age_months"][0], pair("1", "signals_linked_dated")),
            "distinct source types: %s" % pair("1", "source_types"),
            "distinct pains: %s" % pair("1", "distinct_pains"),
            "pains backed by 2 different domains: %s" % pair("1", "pains_two_domains"),
            "workaround or spend signals: %s" % pair("1", "workaround_or_spend"),
            "share of dated signals within %d months: %s" % (th["recent_window_months"][0], pair("1", "recent_share_pct", "≥{}%")),
            "evidence.md size: under %d KB (warning above %d KB)" % (th["max_kb"][0], th["warn_kb"][0]),
            "raw/evidence-verifier.md: ends with VERIFIER: PASS and records ≥%d links opened" % th["verifier_links"][0],
        ]
    elif step == "2":
        lines = ["ideas in ideas.json: %s" % pair("2", "ideas"),
                 "frames the ideas come from: ≥%d" % th["frames"][0]]
    elif step == "3":
        lines = ["per entered idea: at most %d products with links and at most %d papers" % (th["max_products"][0], th["max_papers"][0]),
                 "novelty_distance: 0 to %d" % th["novelty_max"][0]]
    elif step == "4":
        lines = ["kill assumptions with a kill criterion and a cheapest test: ≥%d" % th["kill_assumptions"][0],
                 "GO or NARROW: ≥%d completed rows in raw/purchase-intent.csv, or ≥%d linked paying customers at stage paying"
                 % (th["completed_rows"][0], th["paying_customers"][0])]
    elif step == "5":
        lines = ["direct rivals in the matrix: %s, or a Search trail with ≥%d dated searches" % (pair("5", "direct_rivals"), th["dated_searches"][0]),
                 "critical issues in raw/competitors-verifier.md: %d, or the user's waiver quote" % th["critical_issues"][0]]
    elif step == "6":
        lines = ["critical issues in raw/sota-verifier.md: %d, or the user's waiver quote" % th["critical_issues"][0]]
    elif step == "7b":
        lines = ["finish-list items with a done-criterion: ≥%d" % th["finish_items"][0],
                 "files in golden/: ≥%d" % th["golden_files"][0]]
    elif step == "7i":
        lines = ["High-cost open in builder-check.md: %d" % th["high_cost_open"][0]]
    return lines


CHECKS = {
    "0": "STATE.md has the Brief, Mode (with Stage), Consent and Constraints parts with no TODO; the slug is valid; the quote is present.",
    "1": "evidence.md has its fixed sections (Evidence against among them) and a Signals table meeting the thresholds; the four basics are each linked or marked missing; raw/evidence-verifier.md passes. A thin result needs a waiver (waived, by=human, quote).",
    "2": "validate passes; enough ideas from enough frames; ideas.md exists; U01 with frame 'user' exists when the Brief holds an idea.",
    "3": "prior-art.json parses and covers every idea (or tournament.md lists it as not entered or merged); each entered entry has products, papers, a difference statement, novelty_distance, key risk and cheapest test; tournament.md and shortlist.md exist; the pick has a Human rank, or the note gives a reason for a pick from outside the shortlist; the record carries pick= and runners=.",
    "4": "demand.md has exactly one DEMAND VERDICT: line; every forcing question has an answer and a tag; the five gaps and the failure world each have a status; enough kill assumptions; Pre-mortem and Outside read sections (or a skip line); a filled Evidence against section; raw/prereg.md unchanged since prereg= and no result dated before it; GO and NARROW need the completed rows or the paying customers; NARROW needs a Segment: line naming a segment from the prereg's Segments for NARROW; DEFER needs a quote.",
    "5": "the comparison matrix has every column and enough rivals (or a Search trail); every rival has a teardown status; a Contradictions with demand.md section exists; the verifier reports no critical issue (or a waiver quote).",
    "6": "sota.md has its sections; every claim row has a date; a Citation check: line exists; the Academic pack holds the pack or an N/A: line; the verifier reports no critical issue (or a waiver quote).",
    "7a": "work/decision-map.md has no unchecked load-bearing item, or carries the escape-hatch line ('accept all remaining recommendations').",
    "7b": "PLAN.md section 3 has enough finish-list items (- [ ] F<n>: ... Done when: ...); golden/ holds enough files.",
    "7c": "PLAN-REVIEW-LOG.md has a filled ## Design It Twice section, or the step was skipped.",
    "7d": "each layer under '### Load-bearing layers' in work/decision-map.md has work/selection/<layer>.md with every record label, and its Finalists line names the wildcard.",
    "7e": "work/bakeoff/ holds brief.md, key.md and a judge answer (a seat's .md file with an OK status) with a WINNER: line in judge-AB*/ and judge-BA*/; PLAN-REVIEW-LOG.md has a filled ## Bake-off section; or the step was skipped.",
    "7f": "PLAN.md exists with its title and every heading, in order.",
    "7g": "PLAN-REVIEW-LOG.md ## Senior review records accept or reject for every blocker and major finding (or says 'No blockers or majors').",
    "7h": "PLAN.md section 9 has 'Verdict: CONFIRMED|REFUTED|INCONCLUSIVE' or 'SKIPPED: <reason>'; a Verdict needs a 7h running record with prereg=spike/prereg.md#<h12>, and spike/prereg.md unchanged since then.",
    "7i": "lint-plan passes (headings, banner, budgets, records, complexity, spike, milestones, PROOF_CMD, and no local paths, VERDICT: lines, 64-character hashes, TODO/TBD/??, leftover 'pending' lines or links outside the build packet); builder-check.md names the current PLAN.md hash and says High-cost open: 0.",
    "7j": "approved= equals the current PLAN.md hash, with review=APPROVED, or USER-OVERRIDE or DEGRADED-REVIEW with a quote; builder-check.md names the approved hash's first 12 characters (the delta builder check) and ends a section with 'Spec hash: <git hash-object PLAN.md>'.",
    "7k": "the user's quote is present.",
    "8": "check --for 8 --plan <repo>/PLAN.md passes; the record carries builder= and repo= (repo=none when nothing is copied).",
}


def explain(step):
    out = ["step %s — %s" % (step, NAMES[step]), "file: " + step_file(step)]
    needs = NEEDS[step]
    extra = " (with verdict GO, NARROW or DEFER at step 4, or step 4 skipped in the user's words)" if step == "7a" else ""
    out.append("needs: %s%s" % (", ".join(needs) if needs else "nothing", extra))
    ins, outs = DEFAULT_IO[step]
    out.append("default in=: %s" % (", ".join(ins) or "none"))
    out.append("default out=: %s" % (", ".join(outs) or "none"))
    rules = []
    if step in MANDATORY:
        rules.append("mandatory gate: every final status needs --by human and --quote")
    if step in ("3", "4", "7k", "8"):
        rules.append("a final record's quote may not repeat the kickoff answer")
    if step in HUMAN_SKIP:
        rules.append("skipped or waived needs --by human and --quote")
    if step == "7j":
        rules.append("a waived record needs review=USER-OVERRIDE or DEGRADED-REVIEW and a quote that is not the kickoff answer")
    if step in NO_SKIP:
        rules.append("cannot be skipped" + NO_SKIP[step])
    if step in PREREG_FILES:
        rules.append("prereg=%s#<h12> (from state.py prereg%s) is fixed once recorded" % (PREREG_FILES[step], " --spike" if step == "7h" else ""))
    rules.append("skipped or waived needs --note")
    out.append("rules: " + "; ".join(rules))
    out.append("exit check: " + CHECKS[step])
    lines = explain_lines(step)
    if lines:
        out.append("thresholds:")
        out += ["- " + l for l in lines]
    return out


# --------------------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------------------
def cmd_init(args):
    run = args.run
    if not SLUG.match(args.slug):
        fail("slug %r is not 2 to 8 lowercase kebab-case words" % args.slug)
    if args.until and args.until not in NAMES:
        fail("--until %r is not a step id (%s)" % (args.until, " ".join(ORDER)))
    os.makedirs(run, exist_ok=True)
    path = state_path(run)
    if os.path.exists(path):
        fail("STATE.md already exists in %s; resume the run instead of starting it again" % run)
    text = STATE_TEMPLATE.format(slug=args.slug, mode=args.mode, research=args.research, entry=args.entry,
                                 field=args.field, confirm=args.confirm, until=args.until or "none",
                                 confidential="yes" if args.confidential else "no", start=LOG_START, end=LOG_END)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    with Lock(run):
        regenerate(run)
    print("created %s (fill in Brief, Stage, Consent, Tools and Constraints, then record step 0)" % path)


def print_status(model):
    nxt, why = model.next_step()
    pick = "%s (runners-up %s)" % (model.pick, ", ".join(model.runners) or "none") if model.pick else "none yet"
    print("product-loop run %s · mode %s · pick %s" % (model.head.get("slug") or model.run, model.mode, pick))
    print("\n".join(steps_table(model)))
    stale = [(s, model.info[s]["stale"]) for s in ORDER if model.info[s]["stale"]]
    if stale:
        print("stale:")
        for s, reasons in stale:
            print("  %s: %s" % (s, "; ".join(reasons)))
            print("     clear it: re-run step %s, or record it again: state.py record <run> --step %s --status passed"
                  " --by human --quote \"<the user's words>\" --note \"accepted edit: <what changed>\"" % (s, s))
    g7j = model.latest.get("7j")
    if g7j and g7j["status"] in FINAL and g7j.get("approved"):
        drift = approval_problems(model, g7j)
        if drift:
            print("warning: %s; step 8 refuses until that round approves it (references/steps/7j-review.md)" % drift[0])
    waiting = [s for s in ORDER if model.info[s]["status"] == "waiting"]
    if waiting:
        g = model.latest[waiting[0]]
        print("waiting: %s%s" % (", ".join(waiting), (" (prereg %s)" % g["prereg"]) if g.get("prereg") else ""))
    runnable = model.runnable()
    print("runnable now: %s" % (", ".join(runnable) or "none"))
    until = model.head.get("until", "none")
    if until in NAMES and model.info[until]["final"]:
        print("until %s reached: stop here" % until)
    print("NEXT: %s (%s)%s" % (nxt, why, (" · file: " + step_file(nxt)) if nxt in STEP_FILES else ""))


def cmd_status(args):
    with Lock(args.run):
        model = regenerate(args.run)
    print_status(model)


def parse_sets(pairs):
    out = {}
    for item in pairs or []:
        key, sep, value = item.partition("=")
        if not sep or key not in SET_KEYS:
            fail("--set %r: use key=value with a key from %s" % (item, ", ".join(SET_KEYS)))
        out[key] = one_line(value)
    return out


def safe_names(value, run):
    names = [x.strip() for x in (value or "").split(",") if x.strip()]
    for n in names:
        if os.path.isabs(n) or ".." in n.split("/"):
            fail("%r: name files relative to the run folder" % n)
        if n.rstrip("/") == "STATE.md":
            fail("STATE.md is never hashed (it changes on every record)")
    return names


def build_record(model, args, sets):
    step, status, by = args.step, args.status, args.by
    rec = {"step": step, "status": status, "by": by, "at": now_stamp()}
    ins, outs = DEFAULT_IO[step]
    if args.ins is not None:
        ins = safe_names(args.ins, model.run)
    if args.outs is not None:
        outs = safe_names(args.outs, model.run)
    rec["in"] = ",".join("%s#%s" % (n, h12_of(model.run, n)) for n in ins)
    rec["out"] = ",".join("%s#%s" % (n, h12_of(model.run, n)) for n in outs)
    rec.update(sets)
    if ORDER.index(step) >= ORDER.index("4"):
        if not model.pick:
            fail("no pick yet: record step 3 with pick= first")
        if sets.get("idea") and sets["idea"] != model.pick:
            fail("idea=%s must equal the current pick %s" % (sets["idea"], model.pick))
        rec["idea"] = model.pick
    rec.setdefault("size", model.mode)
    if rec["size"] not in ("full", "lite"):
        fail("size=%r: use full or lite" % rec["size"])
    if args.quote:
        rec["quote"] = one_line(args.quote)
    rec["note"] = one_line(args.note or "")
    return rec


def validate_record(model, rec):
    problems = []
    step, status, by = rec["step"], rec["status"], rec["by"]
    final = status in FINAL
    if step in MANDATORY and final:
        if by != "human":
            problems.append("step %s is a mandatory gate: a %s record needs --by human (not %s)" % (step, status, by))
        if not rec.get("quote"):
            problems.append("step %s is a mandatory gate: a %s record needs the user's fresh words in --quote" % (step, status))
    if status in ("skipped", "waived"):
        if not rec.get("note"):
            problems.append("a %s record needs --note with the reason" % status)
        if step in HUMAN_SKIP:
            if by != "human":
                problems.append("step %s can be %s only --by human" % (step, status))
            if not rec.get("quote"):
                problems.append("step %s can be %s only with the user's words in --quote" % (step, status))
    if by == "human" and not rec.get("quote") and final and step not in MANDATORY:
        problems.append("--by human needs the user's words in --quote")
    if rec.get("thread") and not UUID.match(rec["thread"]):
        problems.append("thread=%r is not a UUID" % rec["thread"])
    if rec.get("round") and not re.match(r"^[1-9]\d*$", rec["round"]):
        problems.append("round=%r is not a positive whole number" % rec["round"])
    if rec.get("took") and not re.match(r"^\d+(\.\d+)?$", rec["took"]):
        problems.append("took=%r is not a number of minutes" % rec["took"])
    if rec.get("review") and rec["review"] not in REVIEWS:
        problems.append("review=%r: use APPROVED, USER-OVERRIDE or DEGRADED-REVIEW" % rec["review"])
    if rec.get("pick") and step != "3":
        problems.append("pick= belongs on a step 3 record")
    if rec.get("pick") and not IDEA_ID.match(rec["pick"]):
        problems.append("pick=%r is not an idea id" % rec["pick"])
    if step == "3" and final and status != "skipped" and not rec.get("pick"):
        problems.append("a final step 3 record needs pick=<id> and runners=<id,id|none>")
    if status == "skipped" and step in NO_SKIP:
        problems.append("step %s cannot be skipped%s" % (step, NO_SKIP[step]))
    if (step in ("3", "4", "7k", "8") and final) or (step == "7j" and status == "waived"):
        kickoff = {squash(g["quote"]) for g in model.gates if g["step"] == "0" and g.get("quote")}
        if rec.get("quote") and squash(rec["quote"]) in kickoff:
            problems.append("step %s needs the user's answer to this gate's question; the quote repeats the kickoff answer" % step)
    if step == "4":
        v = rec.get("verdict", "")
        if v and v not in STEP4_VERDICTS:
            problems.append("verdict=%r: use GO, NARROW, PIVOT, KILL, DEFER or INCONCLUSIVE" % v)
        if final and status != "skipped" and v not in STEP4_FINAL_VERDICTS:
            problems.append("a final step 4 record needs verdict=GO, NARROW, PIVOT, KILL or DEFER")
        if status == "waiting":
            first, _ = model.prereg_ref("4")
            if not rec.get("prereg") and not first:
                problems.append("a waiting step 4 record needs prereg= (print it with state.py prereg)")
            if rec.get("prereg") and first and rec["prereg"] != first:
                problems.append("the pre-registration is fixed at %s for this pick; extend the test without editing raw/prereg.md" % first)
            if not rec.get("prereg") and first:
                rec["prereg"] = first
    if step == "7h" and rec.get("prereg"):
        first, _ = model.prereg_ref("7h")
        if status != "running":
            problems.append("prereg= goes on the 7h running record that starts the spike, before any result")
        elif model.cycle_open("7h") and first and rec["prereg"] != first:
            problems.append("the spike pre-registration is fixed at %s until this spike ends; leave spike/prereg.md as it was" % first)
    if rec.get("prereg"):
        want = PREREG_FILES.get(step)
        if want is None:
            problems.append("prereg= belongs on a step 4 or 7h record")
        elif not re.match(r"^%s#[0-9a-f]{12}$" % re.escape(want), rec["prereg"]):
            problems.append("prereg=%r is not %s#<h12>" % (rec["prereg"], want))
    if step == "7j" and status == "waived":
        if rec.get("review") not in ("USER-OVERRIDE", "DEGRADED-REVIEW"):
            problems.append("a waived 7j record needs review=USER-OVERRIDE or review=DEGRADED-REVIEW")
        plan = os.path.join(model.run, "PLAN.md")
        if not rec.get("approved") and os.path.isfile(plan):
            rec["approved"] = "PLAN.md#" + path_hash(plan)   # the accepted version is the current one
        problems += approval_problems(model, rec)
    if step == "8" and final and status != "skipped":
        for key in ("builder", "repo"):
            if not rec.get(key):
                problems.append("a final step 8 record needs %s=" % key)
    if status != "failed":
        problems += check_for(model, step) if step != "8" else model.needs_hold(step)
    return problems


CARRY = {"3": ("pick", "runners"), "7j": ("approved", "review", "thread", "round"), "8": ("builder", "repo")}


def carry_7j(model, rec):
    """A passed re-record that accepts a change keeps the fields of the step's last final record:
    the pick and runners-up at 3, the approval at 7j, the builder and repository at 8."""
    prev = model.latest.get(rec["step"])
    if rec["step"] == "3" and model.pivot_pending():
        return                                   # a PIVOT needs a new pick, never the old one
    if rec["step"] in CARRY and rec["status"] == "passed" and prev and prev["status"] in FINAL:
        for key in CARRY[rec["step"]]:
            if key not in rec and prev.get(key):
                rec[key] = prev[key]


def auto_took(model, rec):
    if "took" in rec or rec["status"] in ("running",):
        return
    prev = model.latest.get(rec["step"])
    if prev and prev["status"] == "running" and prev.get("at"):
        try:
            start = datetime.datetime.strptime(prev["at"], "%Y-%m-%dT%H:%M")
            end = datetime.datetime.strptime(rec["at"], "%Y-%m-%dT%H:%M")
            rec["took"] = str(max(0, int((end - start).total_seconds() // 60)))
        except ValueError:
            pass


def squote(value):
    return "'" + one_line(value).replace("'", "'\"'\"'") + "'"


def record_line(rec):
    order = ["step", "status", "by", "at", "in", "out", "idea", "pick", "runners", "verdict", "size", "prereg",
             "approved", "review", "thread", "round", "builder", "repo", "degraded", "took", "quote", "note"]
    parts = []
    for key in order:
        if key in ("quote", "note"):
            if key == "note" or rec.get(key):
                parts.append("%s=%s" % (key, squote(rec.get(key, ""))))
        elif key in ("in", "out"):
            parts.append("%s=%s" % (key, fmt_value(rec.get(key, ""))))
        elif rec.get(key):
            parts.append("%s=%s" % (key, fmt_value(rec[key])))
    return "GATE " + " ".join(parts)


def do_record(run, rec_builder):
    with Lock(run):
        model = Model(run)
        rec = rec_builder(model)
        if rec["step"] == "4" and rec["status"] in FINAL and not rec.get("verdict"):
            dpath = os.path.join(run, "demand.md")
            if os.path.isfile(dpath):
                m = re.search(r"^DEMAND VERDICT:\s*(GO|NARROW|PIVOT|KILL|DEFER)\b", read_text(dpath), re.M)
                if m:
                    rec["verdict"] = m.group(1)
        carry_7j(model, rec)
        auto_took(model, rec)
        problems = validate_record(model, rec)
        if problems:
            raise Refusal(["refused: " + p for p in problems])
        warnings = []
        if rec["status"] == "passed":
            probs, warnings = EXIT[rec["step"]](model, rec.get("size", model.mode), rec)
            if probs:
                raise Refusal(["refused: exit check %s: %s" % (rec["step"], p) for p in probs])
        append_line(run, record_line(rec))
        model = regenerate(run)
    for w in warnings:
        print("warning: " + w)
    nxt, why = model.next_step()
    print("recorded step %s %s · NEXT: %s (%s)" % (rec["step"], rec["status"], nxt, why))
    return rec


def cmd_record(args):
    sets = parse_sets(args.set)
    do_record(args.run, lambda model: build_record(model, args, sets))


def cmd_check(args):
    model = Model(args.run)
    if (args.for_step is None) == (args.exit_step is None):
        print("usage: check <run> --for ID [--plan PATH] | --exit ID", file=sys.stderr)
        sys.exit(2)
    if args.for_step is not None:
        step = args.for_step
        problems = check_for(model, step, args.plan)
        warnings = []
        if step == "8" and args.plan and os.path.isfile(os.path.join(args.run, "PLAN.md")) and os.path.isfile(args.plan):
            if path_hash(args.plan) != path_hash(os.path.join(args.run, "PLAN.md")):
                warnings.append("the run folder's PLAN.md differs from %s" % args.plan)
        label = "entry"
    else:
        step = args.exit_step
        problems, warnings = EXIT[step](model, model.mode, None)
        label = "exit"
    for w in warnings:
        print("warning: " + w)
    if problems:
        raise Refusal(["FAIL %s %s: %s" % (label, step, p) for p in problems])
    print("OK: %s checks for step %s pass" % (label, step))


def cmd_explain(args):
    steps = ORDER if args.step == "all" else [args.step]
    for step in steps:
        print("\n".join(explain(step)))
        if len(steps) > 1:
            print()


def cmd_validate(args):
    path = args.file if os.path.isabs(args.file) else os.path.join(args.run, args.file)
    try:
        data = load_ideas(path)
    except OSError:
        fail("%s is missing" % path)
    except ValueError as err:
        fail("%s does not parse: %s" % (path, one_line(err)))
    problems = validate_ideas(data)
    if problems:
        raise Refusal(["invalid: " + p for p in problems])
    print("OK: %s holds %d ideas in the shared contract shape" % (path, len(data)))


def cmd_hash(args):
    path = args.file if os.path.isabs(args.file) else os.path.join(args.run, args.file)
    if not os.path.exists(path):
        fail("%s is missing" % path)
    digest = path_hash(path)
    print("%s %s %s" % (digest, digest[:12], args.file))


def cmd_approve(args):
    if not UUID.match(args.thread):
        fail("thread %r is not a UUID" % args.thread)
    if not re.match(r"^[0-9a-f]{12,64}$", args.expect):
        fail("--expect must be the PLAN.md sha256 (at least 12 hex characters) printed when the round launched")
    plan = os.path.join(args.run, "PLAN.md")
    if not os.path.isfile(plan):
        fail("PLAN.md is missing")
    current = path_hash(plan)
    if not current.startswith(args.expect):
        fail("PLAN.md changed since round %s launched (expected %s, now %s); run a delta round"
             % (args.round, args.expect[:12], current[:12]))

    def builder(model):
        ns = argparse.Namespace(step="7j", status="passed", by="codex", ins=None, outs=None, quote=None,
                                note=args.note or "APPROVED by Codex in round %s" % args.round)
        sets = {"approved": "PLAN.md#" + current, "review": "APPROVED", "thread": args.thread,
                "round": str(args.round)}
        if args.took:
            sets["took"] = args.took
        return build_record(model, ns, sets)

    do_record(args.run, builder)
    hist = os.path.join(args.run, ".history")
    os.makedirs(hist, exist_ok=True)
    snap = os.path.join(hist, "PLAN-approved-%s.md" % current[:12])
    shutil.copyfile(plan, snap)
    print("approved PLAN.md#%s (round %s, thread %s); snapshot %s" % (current, args.round, args.thread, snap))


def cmd_prereg(args):
    if args.spike:
        rel, names = PREREG_FILES["7h"], SPIKE_PREREG_SECTIONS
        title = (r"^# Spike pre-registration: .+ — \d{4}-\d{2}-\d{2} \d{2}:\d{2}",
                 "'# Spike pre-registration: <question> — YYYY-MM-DD HH:MM'")
        missing = "spike/prereg.md is missing; write it from templates/spike-prereg.md before the spike runs"
    else:
        rel, names = PREREG_FILES["4"], PREREG_SECTIONS
        title = (r"^# Pre-registration: \S+ demand test — \d{4}-\d{2}-\d{2} \d{2}:\d{2}",
                 "'# Pre-registration: <pick id> demand test — YYYY-MM-DD HH:MM'")
        missing = "raw/prereg.md is missing; write it from purchase-intent.md before any outreach"
    path = os.path.join(args.run, rel)
    if not os.path.isfile(path):
        fail(missing)
    text = read_text(path)
    problems = []
    if not re.search(title[0], text, re.M):
        problems.append("%s title is not %s" % (rel, title[1]))
    secs = sections(text)
    for name in names:
        body = find_section(secs, name)
        if body is None or not nonempty(body):
            problems.append("%s has no filled ## %s section" % (rel, name))
    if problems:
        raise Refusal(problems)
    print("prereg=%s#%s at=%s" % (rel, h12_of(args.run, rel), now_stamp()))


def cmd_lint_plan(args):
    model = Model(args.run)
    problems = lint_plan(model)
    if problems:
        raise Refusal(["lint: " + p for p in problems])
    print("OK: PLAN.md passes lint-plan")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="state.py", description="product-loop run state and gate log")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("init")
    p.add_argument("run")
    p.add_argument("--slug", required=True)
    p.add_argument("--mode", choices=["full", "lite"], required=True)
    p.add_argument("--entry", choices=["problem", "idea"], required=True)
    p.add_argument("--research", choices=["light", "standard", "deep"], required=True)
    p.add_argument("--field", choices=["open", "solo"], default="open")
    p.add_argument("--confirm", choices=["gates", "each"], default="gates")
    p.add_argument("--until")
    p.add_argument("--confidential", action="store_true")
    p.set_defaults(func=cmd_init)
    p = sub.add_parser("status")
    p.add_argument("run")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("record")
    p.add_argument("run")
    p.add_argument("--step", required=True, choices=ORDER)
    p.add_argument("--status", required=True, choices=STATUSES)
    p.add_argument("--by", required=True, choices=BY_VALUES)
    p.add_argument("--in", dest="ins")
    p.add_argument("--out", dest="outs")
    p.add_argument("--set", action="append")
    p.add_argument("--quote")
    p.add_argument("--note", required=True)
    p.set_defaults(func=cmd_record)
    p = sub.add_parser("check")
    p.add_argument("run")
    p.add_argument("--for", dest="for_step", choices=ORDER)
    p.add_argument("--exit", dest="exit_step", choices=ORDER)
    p.add_argument("--plan")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("explain")
    p.add_argument("step", choices=ORDER + ["all"])
    p.set_defaults(func=cmd_explain)
    p = sub.add_parser("validate")
    p.add_argument("run")
    p.add_argument("file")
    p.set_defaults(func=cmd_validate)
    p = sub.add_parser("hash")
    p.add_argument("run")
    p.add_argument("file")
    p.set_defaults(func=cmd_hash)
    p = sub.add_parser("approve")
    p.add_argument("run")
    p.add_argument("--round", required=True, type=int)
    p.add_argument("--thread", required=True)
    p.add_argument("--expect", required=True)
    p.add_argument("--took")
    p.add_argument("--note")
    p.set_defaults(func=cmd_approve)
    p = sub.add_parser("prereg")
    p.add_argument("run")
    p.add_argument("--spike", action="store_true", help="validate spike/prereg.md (step 7h) instead of raw/prereg.md")
    p.set_defaults(func=cmd_prereg)
    p = sub.add_parser("lint-plan")
    p.add_argument("run")
    p.set_defaults(func=cmd_lint_plan)
    args = parser.parse_args(argv)
    try:
        args.func(args)
    except Refusal as err:
        for line in err.lines:
            print(line)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
