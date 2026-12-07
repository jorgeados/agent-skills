#!/usr/bin/env python3
"""check_teardown.py - check a teardown file against the tech-teardown contract.

Part of the tech-teardown skill (~/.claude/skills/tech-teardown/SKILL.md).
Checks the six headings and their order, the Evidence table (five fixed
columns, E-numbered signals, strength and date values; a pipe escaped as \\|
stays inside its cell), the ten layers of Stack by layer, that every cited
Evidence ID exists, that each inference states a confidence, the Tech stack
signals paragraph (one paragraph, at most 120 words, no Evidence IDs, ends
with the file path), and that no token value leaked in: a verification key
with its value, an MS=, SFMC- or pardot value, a value cut to six
characters and "..." by the scripts, or an API key.

Usage:   python3 -I -B check_teardown.py <teardown-file.md>
Output:  "PASS <file>: ..." when every check passes; otherwise
         "FAIL <file>: N problem(s)" and one " - <problem>" line per problem.
Exit:    0 when every check passes, 1 when any fails, 2 when the file
         cannot be read or the arguments are wrong.
"""

import re
import sys

SECTIONS = ["Summary", "Evidence", "Stack by layer", "Inferred architecture",
            "Tech stack signals", "Gaps and next checks"]
EVIDENCE_HEADER = ["Signal", "Finding", "Source URL or command", "Strength", "Date checked"]
LAYERS = ["frontend", "backend and languages", "data stores", "hosting and CDN", "auth", "payments",
          "analytics and monitoring", "AI and ML", "developer tooling", "email, support and business tools"]
VALUE = r"[^\s`'\"|<>(),;]"      # one character of a token value
SHORT = r"[^\s`'\"|<>(),;.=:]"     # the same, for the scripts' six-character cut
LEAKS = [
    # a verification key with its value: stripe-verification=6EC2FC..., linear-domain-verification=391958
    re.compile(r"[\w.-]*(?:verification|verify|validation|challenge)[\w.-]*=" + VALUE + "+", re.I),
    # key and value joined by _ or -: ZOOM_verify_rSExBw..., ahrefs-site-verification_774361...
    re.compile(r"(?:verification|verify|validation)[_-](?=" + VALUE + r"*?(?:\d|\.\.\.))" + VALUE + "{4,}", re.I),
    # Microsoft 365 tenant, Salesforce Marketing Cloud and Pardot values
    re.compile(r"\bMS=ms\d+|\bSFMC-" + VALUE + r"{4,}|\bpardot\d{3,}", re.I),
    # a value the scripts cut to six characters: =6EC2FC..., _qcd9zz..., :4fe563...
    re.compile(r"(?<=[=_])" + SHORT + r"{6}\.\.\.|(?<![\w+/^%~-])(?=[\w+/^%~-]{0,5}\d)[\w+/^%~-]{6}\.\.\."),
    # API keys and secrets
    re.compile(r"(?:token|secret|apikey|api_key|password)[\w-]*\s*[=:]\s*(?=[A-Za-z0-9+/_-]*\d)[A-Za-z0-9+/_-]{8,}"
               r"|\b(?:sk|pk|rk|ghp|gho|xox[abp])[-_][A-Za-z0-9]{12,}", re.I),
]


def cells(line):
    """Table cells, split on pipes that are not escaped as \\|."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith("\\|"):
        s = s[:-1]
    return [c.strip() for c in re.split(r"(?<!\\)\|", s)]


def main():
    if len(sys.argv) != 2:
        print(next(ln for ln in __doc__.splitlines() if ln.startswith("Usage:")))
        sys.exit(2)
    try:
        text = open(sys.argv[1], encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as e:
        print(f"FAIL {sys.argv[1]}: cannot read the file ({e.__class__.__name__})")
        sys.exit(2)
    fails = []

    if not re.search(r"^# Tech teardown: .+\(.+\)\s*$", text, re.M):
        fails.append("title: first heading must read '# Tech teardown: <Company> (<domain>)'")

    found = re.findall(r"^## (.+?)\s*$", text, re.M)
    if found != SECTIONS:
        fails.append(f"headings: expected {SECTIONS}, found {found}")
    parts = dict(zip(found, re.split(r"^## .+$", text, flags=re.M)[1:]))

    # Evidence
    ev = parts.get("Evidence", "")
    rows = [ln for ln in ev.splitlines() if ln.strip().startswith("|")]
    ids = set()
    if not rows or cells(rows[0]) != EVIDENCE_HEADER:
        fails.append(f"evidence: header must be {EVIDENCE_HEADER}")
    for ln in rows[2:]:
        c = cells(ln)
        if len(c) != 5:
            fails.append(f"evidence: row needs 5 cells (write a pipe inside a cell as \\|): {ln[:80]}")
            m = re.match(r"(E\d+)\b", c[0])
            if m:
                ids.add(m.group(1))  # so one bad row does not also fail every citation of it
            continue
        m = re.match(r"(E\d+)\b", c[0])
        if not m:
            fails.append(f"evidence: Signal cell must start with an ID like E1: {c[0][:40]}")
        elif m.group(1) in ids:
            fails.append(f"evidence: duplicate ID {m.group(1)}")
        else:
            ids.add(m.group(1))
        if not c[2]:
            fails.append(f"evidence: {c[0][:12]} has no source URL or command")
        if c[3] not in ("strong", "medium", "weak"):
            fails.append(f"evidence: {c[0][:12]} strength must be strong, medium or weak, not '{c[3]}'")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", c[4]):
            fails.append(f"evidence: {c[0][:12]} date must be YYYY-MM-DD, not '{c[4]}'")
    if not ids:
        fails.append("evidence: no rows")

    # Stack by layer
    st = [cells(ln) for ln in parts.get("Stack by layer", "").splitlines() if ln.strip().startswith("|")]
    if not st or st[0] != ["Layer", "Technologies (strength; evidence)"]:
        fails.append("stack: header must be | Layer | Technologies (strength; evidence) |")
    layers = [r[0] for r in st[2:]]
    if layers != LAYERS:
        fails.append(f"stack: layers must be, in order, {LAYERS}; found {layers}")
    for r in st[2:]:
        if len(r) < 2 or not r[1]:
            fails.append(f"stack: layer '{r[0]}' is empty; write 'no public signal'")

    # Cited IDs exist
    for sec in ("Summary", "Stack by layer", "Inferred architecture", "Gaps and next checks"):
        for ref in sorted(set(re.findall(r"\bE\d+\b", parts.get(sec, ""))) - ids):
            fails.append(f"{sec.lower()}: cites {ref}, which is not in the Evidence table")

    # Inferences state a confidence
    inf = parts.get("Inferred architecture", "")
    items = re.findall(r"^\d+\.\s+(.+)$", inf, re.M)
    if not items:
        fails.append("inferred architecture: no numbered claims")
    for it in items:
        if not re.search(r"confidence:\s*(high|medium|low)\b", it, re.I):
            fails.append(f"inferred architecture: claim without 'confidence: high|medium|low': {it[:70]}")

    # Tech stack signals paragraph
    tss = parts.get("Tech stack signals", "").strip()
    paras = [p for p in re.split(r"\n\s*\n", tss) if p.strip()]
    if len(paras) != 1 or "\n" in paras[0].strip():
        fails.append("tech stack signals: must be one paragraph with no line breaks")
    words = len(tss.split())
    if words > 120:
        fails.append(f"tech stack signals: {words} words; the limit is 120")
    if not re.search(r"Full teardown: `?[^`\n]*?\.md`?\.?\s*$", tss):
        fails.append("tech stack signals: must end with 'Full teardown: <path>.'")
    for ref in sorted(set(re.findall(r"\bE\d+\b", tss))):
        fails.append(f"tech stack signals: cites {ref}; callers paste this paragraph into their own files, "
                     "so give strengths or confidences in brackets instead")

    # Gaps
    if not re.search(r"^- .+", parts.get("Gaps and next checks", ""), re.M):
        fails.append("gaps and next checks: needs at least one bullet")

    # Leaked values: name the vendor, never the value. Each leak is reported once.
    spans = []
    for rx in LEAKS:
        for m in rx.finditer(text):
            if not any(m.start() < e and s < m.end() for s, e in spans):
                spans.append(m.span())
                fails.append(f"secrets: token value in the file: {m.group(0)[:40]} (name the vendor instead)")

    if fails:
        print(f"FAIL {sys.argv[1]}: {len(fails)} problem(s)")
        for f in fails:
            print(" - " + f)
        sys.exit(1)
    print(f"PASS {sys.argv[1]}: 6 sections, {len(ids)} evidence rows, {len(items)} inferences, "
          f"{words}-word Tech stack signals paragraph")


if __name__ == "__main__":
    main()
