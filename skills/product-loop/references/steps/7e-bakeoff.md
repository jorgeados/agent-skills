# Step 7e — Bake-off

_Read when 7e runs, runs again, or is imported._

Adapted in our own words from Compound Engineering's ce-bakeoff and its judging guide: https://github.com/EveryInc/compound-engineering-plugin/blob/HEAD/skills/ce-bakeoff/SKILL.md

**Goal.** Two competing architectures, drafted by two labs from the same brief, judged blind by seats that did not write them; the winner, plus any accepted grafts, becomes the plan's architecture. Claude drafts one design, Codex the other, and a third lab judges when its seat works.

**Runner and fallback.** blind-council's `council.sh` (drafts and judges), `scripts/blind.py`, and fresh subagents for the synthesis check. Fallbacks are under Degraded paths.

## Procedure

`council.sh` below means `~/.claude/skills/blind-council/scripts/council.sh`. Start every council run in the background from the main session. Each run needs a new, empty outdir. The script names each seat's files there by letter: `a` for codex, `b` for gemini, `c` for claude.

The script checks the wording of its input before it sends anything and exits with code 3 on a lab or model name, on first person, and on words that reveal other reviewers. In a bake-off, vendor and model names are design content, so every run below passes `--lint-allow attribution`; the judge runs pass `--lint-allow attribution,first-person`, because a design may say "I". If a run still exits with code 3, reword the line it names.

1. **Brief.** Write `work/bakeoff/brief.md` from Part 1 of `references/templates/bakeoff-brief.md`, and `work/bakeoff/headings.txt` from its Part 3. The brief holds the problem and the pick's card; the finish list and a summary of the golden artifacts; the section 5 budgets and the HARD requirements; the finalists per layer with their evidence, but **no picks and no scores**; the core interface and the constraints; the required headings and the 1,500-word cap. Redact secrets. In confidential mode, ask before the send.
2. **Drafts.** Both seats get the same prompt and no file access:

   ```bash
   ~/.claude/skills/blind-council/scripts/council.sh --mode independent --seats codex,claude \
     --lint-allow attribution --question <run>/work/bakeoff/brief.md --outdir <run>/work/bakeoff/drafts
   ```

   A seat whose status is not OK gets one rerun alone (`--seats <seat>`, outdir `work/bakeoff/drafts-<seat>-2`).
3. **Blind** each draft:

   ```bash
   python3 -I ~/.claude/skills/product-loop/scripts/blind.py <run>/work/bakeoff/drafts/<letter>.md \
     <run>/work/bakeoff/blinded/<seat>.md --headings <run>/work/bakeoff/headings.txt
   ```

   `<letter>` is the seat's file letter (`a` for codex, `c` for claude). The blinded copy takes the seat's name (`codex.md`, `claude.md`), so that it cannot be mistaken for the labels A and B of step 4.

   Exit 2 means a required heading is missing: rerun that seat once. Read each `.removed.txt` sidecar and confirm nothing substantive went.
4. **Label.** `shasum -a 256 <run>/work/bakeoff/blinded/*.md`. The blinded draft with the lower hash becomes A; the other becomes B. Write the mapping to `work/bakeoff/key.md`. No judge ever sees it, and you read it only after every verdict is in.
5. **Judge files.** Write `work/bakeoff/judge-AB.md` (A shown first) and `work/bakeoff/judge-BA.md` (B shown first), each laid out as Part 2 of the template: the brief's facts, both designs, the rubric and the reply form. The labels stay the same in both orders.
6. **Judge chain.**
   - **Gemini first**, unless this session already saw `b.status`, the gemini seat's status file, report UNAVAILABLE or FAILED: run `--seats gemini` on `judge-AB.md` with outdir `work/bakeoff/judge-AB-gemini`. When its status is OK, run it on `judge-BA.md` with outdir `work/bakeoff/judge-BA-gemini`. If the same design wins in both orders, it wins. If the orders disagree, or the seat is not OK, run the crossed pair.
   - **Crossed pair** (the path when the gemini seat is unavailable): run `--seats codex,claude` on each judge file, with outdirs `work/bakeoff/judge-AB-crossed` and `work/bakeoff/judge-BA-crossed`. That gives four verdicts. Read `key.md` only after all four arrive.
     - The same design wins all four: it wins.
     - Each seat prefers its own lab's draft: this is a **lab split**, and the user decides.
     - A seat that names different winners in the two orders counts as a tie.
     - Anything else goes to the user.
   - **The user decides** from a six-row comparison: HARD requirements, budgets, magic-moment fit, simplicity, running cost and reversal cost, with each judge's concerns. Before recommending, say which draft came from Claude's own lab. End your turn and wait.
   - A HARD-requirement failure overrides every score.
7. **Grafts.** Apply the judges' grafts that keep every HARD requirement and budget. Log each graft as accepted or rejected, with a reason.
8. **Synthesis check.** A fresh subagent gets the brief, the winning design, the graft list and the merged architecture. It checks four things: the HARD requirements, the [LB] budgets, each graft's fit, and that nothing outside the graft list slipped in. It writes `work/bakeoff/synthesis-check.md`, ending with `PASS` or `FAIL`. Fix a FAIL before you go on.
9. **Records.** Update every selection record the winner overrides; the bake-off is the evidence. Write the log section `## Bake-off` (seats and statuses, the key after the verdicts, each WINNER line by order, the decision, the grafts) and Appendix B, and delete Appendix B's `pending` line.

## Degraded paths

- **Gemini unavailable:** the crossed pair runs; record `degraded=gemini:cross`.
- **Codex CLI missing:** two fresh subagents draft with opposed emphases: the fewest moving parts, against the most headroom on the [LB] budgets. The judge is the gemini seat, else a fresh Claude subagent, and the result is labelled same-family in the log and in Appendix B. Save each judge's reply as `work/bakeoff/judge-AB-<who>/<who>.md` and `work/bakeoff/judge-BA-<who>/<who>.md`.

## Done when

`state.py check <run> --exit 7e` passes: brief.md and key.md exist, judge-AB and judge-BA each hold a seat answer with an OK status and a `WINNER:` line, and the `## Bake-off` log section is filled.

## Checkpoint

The user decides a lab split, or any result that is not unanimous.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7e --status passed --by claude \
  --note "winner <A|B> (<lab>), <n> grafts" [--quote "<the user's words, when the user decided>"] [--set degraded=gemini:cross]
# lite mode, no trigger fired:
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7e --status skipped --by claude \
  --set size=lite --note "lite: no trigger fired"
```

**Cost:** 25 to 60 min: 1 council run with 2 drafts, then 2 judge runs on Gemini or 4 verdicts on the crossed pair, and 1 checker.
