#!/usr/bin/env python3
"""Score product-loop's 15-person purchase-intent test. Standard library only; writes nothing.

    python3 -I ~/.claude/skills/product-loop/scripts/score_intent.py <run>

Reads <run>/raw/purchase-intent.csv, the pick and runners-up from <run>/STATE.md, and the
Segments for NARROW and Thresholds sections of <run>/raw/prereg.md. Prints Markdown tables to
paste into demand.md's Purchase-intent test section, an EARLY STOP line when its condition holds,
and the house-default rule's result when the prereg says "Rule: house default".
The method and the rule are in references/purchase-intent.md.

Exit codes: 0 OK; 1 a malformed CSV (one line per problem); 2 a usage error.
"""
import csv
import datetime
import math
import os
import re
import sys

REQUIRED = ["respondent", "date", "screener_pass", "segment", "commitment", "alternative", "other_pain"]
EXPECTED = ["channel", "card_order", "max_price", "commitment_type", "why"]
LEVELS = ["none", "weak", "medium", "strong"]
PASS_VALUES = {"yes", "y", "true", "1", "pass"}
EMPTY_ANSWERS = {"", "none", "nothing", "n/a", "na", "-", "no"}
# Two-sided 95% t critical values by degrees of freedom; above 120 the normal value 1.96 is used.
T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228,
       11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093,
       20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060, 26: 2.056, 27: 2.052, 28: 2.048,
       29: 2.045, 30: 2.042, 40: 2.021, 60: 2.000, 120: 1.980}
GO_MEAN, GO_COMMITS, BEAT_MARGIN = 3.5, 2, 0.5
KILL_MEAN, MIN_READ, MIN_SEGMENT, EARLY_N, SAME_ANSWER = 2.5, 12, 5, 8, 5


class Usage(Exception):
    pass


def t95(df):
    """The tabled value at or below df, so an untabled df gets the wider (conservative) interval."""
    for k in sorted(T95, reverse=True):
        if df >= k:
            return T95[k]
    return float("nan")


def mean_ci(values):
    n = len(values)
    if n == 0:
        return None, None, None
    m = sum(values) / n
    if n < 2:
        return m, None, None
    sd = math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1))
    half = t95(n - 1) * sd / math.sqrt(n)
    return m, max(1.0, m - half), min(5.0, m + half)   # intent is on a 1 to 5 scale


def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def fmt_mean(values):
    m, lo, hi = mean_ci(values)
    if m is None:
        return "-"
    if lo is None:
        return "%.2f" % m
    return "%.2f (%.2f–%.2f)" % (m, lo, hi)


def fmt_share(k, n):
    if n == 0:
        return "-"
    lo, hi = wilson(k, n)
    return "%.1f%% (%.1f%%–%.1f%%)" % (100.0 * k / n, 100.0 * lo, 100.0 * hi)


def norm_answer(text):
    return re.sub(r"[\s.,;:!?]+$", "", " ".join((text or "").lower().split()))


def sections(text):
    out, current = {}, None
    for line in text.split("\n"):
        m = re.match(r"^## (.*)$", line)
        if m:
            current = re.sub(r"<!--.*?-->", "", m.group(1)).strip().lower()
            out[current] = []
        elif current is not None:
            out[current].append(line)
    return out


def read_pick(run):
    path = os.path.join(run, "STATE.md")
    if not os.path.isfile(path):
        raise Usage("no STATE.md in %s" % run)
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"^- Pick:\s*([A-Za-z0-9_-]+)\s*\(runners-up\s*([^)]*)\)", line)
        if m:
            runners = [x.strip() for x in m.group(2).split(",") if x.strip() and x.strip() != "none"]
            return m.group(1), runners
    raise Usage("STATE.md names no pick; record step 3 with pick= first")


def read_prereg(run):
    path = os.path.join(run, "raw", "prereg.md")
    if not os.path.isfile(path):
        raise Usage("raw/prereg.md is missing; the test needs its pre-registration")
    secs = sections(open(path, encoding="utf-8", errors="replace").read())
    house = any(re.match(r"^\s*(?:[-*]\s*)?Rule:\s*house default\b", l, re.I)
                for l in secs.get("thresholds", []))
    segments = []
    for line in secs.get("segments for narrow", []):
        m = re.match(r"^\s*[-*]\s+(.+?)\s*(?:\(.*)?$", line)
        if m and not line.strip().startswith("<!--"):
            name = m.group(1).strip().strip("*`").strip()
            if name and not name.startswith("<"):
                segments.append(name)
    return house, segments


def load_rows(run, pick):
    path = os.path.join(run, "raw", "purchase-intent.csv")
    if not os.path.isfile(path):
        raise Usage("raw/purchase-intent.csv is missing; the user saves the results there")
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fields = [f.strip() for f in (reader.fieldnames or [])]
        raw = list(reader)
    problems, warnings = [], []
    for name in REQUIRED:
        if name not in fields:
            problems.append("raw/purchase-intent.csv has no %s column" % name)
    for name in EXPECTED:
        if name not in fields:
            warnings.append("raw/purchase-intent.csv has no %s column (not needed for scoring)" % name)
    cards = [f[len("intent_"):] for f in fields if f.startswith("intent_") and len(f) > len("intent_")]
    if pick not in cards:
        problems.append("raw/purchase-intent.csv has no intent_%s column for the pick" % pick)
    rows, seen = [], set()
    for number, row in enumerate(raw, start=2):
        row = {(k or "").strip(): (v or "").strip() for k, v in row.items() if k is not None}
        rid = row.get("respondent") or "line %d" % number
        if any("@" in v for v in row.values()):
            problems.append("row %s holds an @; keep names, emails and handles out of the CSV" % rid)
        if not row.get("respondent"):
            problems.append("line %d has no respondent id" % number)
        elif rid in seen:
            problems.append("respondent %s appears twice" % rid)
        seen.add(rid)
        try:
            datetime.date.fromisoformat(row.get("date", ""))
        except ValueError:
            problems.append("row %s date %r is not YYYY-MM-DD" % (rid, row.get("date", "")))
        intents = {}
        for c in cards:
            v = row.get("intent_" + c, "")
            if v == "":
                continue
            if v not in ("1", "2", "3", "4", "5"):
                problems.append("row %s intent_%s %r is not 1 to 5" % (rid, c, v))
            else:
                intents[c] = int(v)
        commitment = row.get("commitment", "").lower()
        if commitment and commitment not in LEVELS:
            problems.append("row %s commitment %r is not none, weak, medium or strong" % (rid, commitment))
        rows.append({"id": rid, "qualified": row.get("screener_pass", "").lower() in PASS_VALUES,
                     "segment": " ".join(row.get("segment", "").lower().split()), "intents": intents,
                     "commitment": commitment or "none", "alternative": norm_answer(row.get("alternative")),
                     "other_pain": norm_answer(row.get("other_pain"))})
    return rows, cards, problems, warnings


def answer_tally(rows, key):
    """Identical coded answers (alternative or other_pain), counted; empty answers and 'none' are left out."""
    tally = {}
    for r in rows:
        if r[key] not in EMPTY_ANSWERS:
            tally[r[key]] = tally.get(r[key], 0) + 1
    return tally


def card_stats(rows, card):
    vals = [r["intents"][card] for r in rows if card in r["intents"]]
    return vals, sum(1 for v in vals if v >= 4)


def bar(rows, pick, controls):
    """(meets the GO bar, pick mean, medium-or-strong count, best control, its margin over the pick)."""
    pv, _ = card_stats(rows, pick)
    pm = sum(pv) / len(pv) if pv else 0.0
    commits = sum(1 for r in rows if r["commitment"] in ("medium", "strong"))
    best, margin = None, None
    for c in controls:
        cv, _ = card_stats(rows, c)
        if cv:
            cm = sum(cv) / len(cv)
            if margin is None or cm - pm > margin:
                best, margin = c, cm - pm
    ok = bool(pv) and pm >= GO_MEAN and commits >= GO_COMMITS and not (margin is not None and margin >= BEAT_MARGIN)
    return ok, pm, commits, best, margin


def main(argv):
    if len(argv) != 1 or argv[0] in ("-h", "--help"):
        print(__doc__.strip().split("\n\n")[1].strip(), file=sys.stderr)
        return 2
    run = argv[0].rstrip("/")
    try:
        if not os.path.isdir(run):
            raise Usage("run folder %s not found" % run)
        pick, runners = read_pick(run)
        house, segments = read_prereg(run)
        rows, cards, problems, warnings = load_rows(run, pick)
    except Usage as err:
        print("usage error: %s" % err, file=sys.stderr)
        return 2
    if problems:
        for p in problems:
            print(p)
        return 1
    controls = [c for c in cards if c != pick]
    q = [r for r in rows if r["qualified"]]
    complete = [r for r in q if all(c in r["intents"] for c in cards)]
    out = ["### Purchase-intent results",
           "Scored by score_intent.py on %s. Pick %s; controls %s. Qualified respondents: %d of %d rows; complete (every card rated): %d."
           % (datetime.date.today().isoformat(), pick, ", ".join(controls) or "none", len(q), len(rows), len(complete)), "",
           "| Card | Role | Qualified n | Mean intent (95% CI) | Top-2-box n | Top-2-box share (Wilson 95% CI) |",
           "|---|---|---|---|---|---|"]
    for c in [pick] + controls:
        vals, top = card_stats(q, c)
        role = "pick" if c == pick else ("control (runner-up)" if c in runners else "control")
        out.append("| %s | %s | %d | %s | %d | %s |" % (c, role, len(vals), fmt_mean(vals), top, fmt_share(top, len(vals))))
    counts = {lvl: sum(1 for r in q if r["commitment"] == lvl) for lvl in LEVELS}
    ms = counts["medium"] + counts["strong"]
    out += ["", "Commitments (one ask, for the pick): none %d · weak %d · medium %d · strong %d · medium or strong %d of %d"
            % (counts["none"], counts["weak"], counts["medium"], counts["strong"], ms, len(q))]
    if controls:
        out += ["", "#### Pick against each control", "",
                "| Control | Paired n | Mean difference, pick minus control | Pick higher | Pick lower | Tied |", "|---|---|---|---|---|---|"]
        for c in controls:
            pairs = [(r["intents"][pick], r["intents"][c]) for r in q if pick in r["intents"] and c in r["intents"]]
            diffs = [a - b for a, b in pairs]
            out.append("| %s | %d | %s | %d | %d | %d |" % (
                c, len(pairs), ("%+.2f" % (sum(diffs) / len(diffs))) if diffs else "-",
                sum(1 for d in diffs if d > 0), sum(1 for d in diffs if d < 0), sum(1 for d in diffs if d == 0)))
    seg_ok = []
    if segments:
        out += ["", "#### Segments named in the prereg", "",
                "| Segment | Qualified n | Pick mean (95% CI) | Medium or strong commitments | Best control, margin over the pick | Meets the GO bar |",
                "|---|---|---|---|---|---|"]
        for s in segments:
            rs = [r for r in q if r["segment"] == " ".join(s.lower().split())]
            ok, pm, commits, best, margin = bar(rs, pick, controls)
            counts_ok = len(rs) >= MIN_SEGMENT
            meets = ok and counts_ok
            if meets:
                seg_ok.append(s)
            pv, _ = card_stats(rs, pick)
            out.append("| %s | %d | %s | %d | %s | %s |" % (
                s, len(rs), fmt_mean(pv), commits, ("%s, %+.2f" % (best, margin)) if best else "-",
                "yes" if meets else ("no (fewer than %d respondents)" % MIN_SEGMENT if not counts_ok else "no")))
    most = []
    for key in ("alternative", "other_pain"):
        tally = answer_tally(q, key)
        if tally and max(tally.values()) >= 2:
            answer = max(sorted(tally), key=lambda a: tally[a])
            most.append("Most repeated %s: \"%s\" (%d qualified respondents)" % (key.replace("_", " "), answer, tally[answer]))
    if most:
        out += [""] + most
    pv, top = card_stats(q, pick)
    m, lo, hi = mean_ci(pv)
    if m is not None and lo is not None:
        slo, shi = wilson(top, len(pv))
        out += ["", "Precision: with %d qualified respondents, the pick's mean is %.2f with a 95%% interval of %.2f to %.2f, and its top-2-box share of %d of %d has a Wilson 95%% interval of %.1f%% to %.1f%%. Read the verdict from the side-by-side comparison and the commitments, not from one absolute number."
                % (len(pv), m, lo, hi, top, len(pv), 100 * slo, 100 * shi)]
    any_commit = sum(1 for r in q if r["commitment"] in ("weak", "medium", "strong"))
    if len(pv) >= EARLY_N and top == 0 and any_commit == 0:
        out += ["", "EARLY STOP: %d qualified responses, none rated the pick 4 or 5, and nobody accepted any commitment. "
                "Stop the test and recommend KILL or PIVOT. If the true share of 4-or-5 answers were 30%%, this would "
                "happen about 6%% of the time (0.7^8 ≈ 0.058)." % len(pv)]
    out.append("")
    if not house:
        out.append("RULE: apply the pre-registered rule by hand")
    else:
        out += rule_lines(q, complete, pick, controls, seg_ok)
    for w in warnings:
        print("warning: " + w, file=sys.stderr)
    print("\n".join(out))
    return 0


def rule_lines(q, complete, pick, controls, seg_ok):
    ok, pm, commits, best, margin = bar(q, pick, controls)
    lines = ["Checks against the house-default rule:",
             "- qualified complete respondents: %d (the rule reads at %d or more)" % (len(complete), MIN_READ),
             "- pick mean %.2f against the GO bar of %.1f and the KILL bar of %.1f" % (pm, GO_MEAN, KILL_MEAN),
             "- medium or strong commitments: %d (GO needs %d)" % (commits, GO_COMMITS),
             "- best control: %s" % (("%s, %+.2f against the pick (a control beats the pick at +%.1f or more)" % (best, margin, BEAT_MARGIN))
                                      if best else "none")]
    winners = []
    for c in controls:
        cv, _ = card_stats(q, c)
        if cv and sum(cv) / len(cv) >= GO_MEAN and sum(cv) / len(cv) - pm >= BEAT_MARGIN:
            winners.append(c)
    repeated = []
    for key in ("alternative", "other_pain"):
        repeated += ["%s \"%s\" (%d)" % (key.replace("_", " "), a, n)
                     for a, n in sorted(answer_tally(q, key).items()) if n >= SAME_ANSWER]
    lines.append("- segments that meet the GO bar: %s" % (", ".join(seg_ok) or "none"))
    lines.append("- controls that meet the bar and beat the pick by %.1f or more: %s" % (BEAT_MARGIN, ", ".join(winners) or "none"))
    lines.append("- answers repeated by %d or more qualified respondents: %s" % (SAME_ANSWER, "; ".join(repeated) or "none"))
    if len(complete) < MIN_READ:
        verdict, why = "INCONCLUSIVE", "fewer than %d qualified complete respondents" % MIN_READ
    elif ok:
        verdict, why = "GO", "the pick meets the GO bar overall"
    elif seg_ok:
        verdict, why = "NARROW", "GO is missed overall, but %s meets the GO bar" % " and ".join(seg_ok)
    elif winners or repeated:
        verdict, why = "PIVOT", ("control %s meets the bar and beats the pick" % ", ".join(winners)) if winners else \
            "%d or more qualified respondents point to the same alternative or other pain" % SAME_ANSWER
    elif pm < KILL_MEAN and commits == 0:
        verdict, why = "KILL", "the pick's mean is below %.1f, nobody accepted a medium or strong commitment, and no control or named segment meets the bar" % KILL_MEAN
    else:
        verdict, why = "INCONCLUSIVE", "the result meets none of the rule's verdicts"
    return lines + ["", "RULE (house default): %s — %s. The user decides the verdict in their own words." % (verdict, why)]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
