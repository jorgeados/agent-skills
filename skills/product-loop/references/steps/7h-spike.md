# Step 7h — Spike

_Read when 7h runs, runs again, or is imported._

**Goal.** The plan's riskiest number or capability measured, not estimated, by a throwaway experiment whose pass line was written and hashed before it ran.

**Runner and fallback.** The prototype skill for a logic or UI question; otherwise a measurement spike written by product-loop.

## Procedure

1. **Choose.** Rank the candidates by impact × uncertainty:
   - an estimated [LB] budget that decides a selection;
   - an unverified capability on the magic-moment path;
   - a fragile or close-call layer;
   - the red team's top technical kill assumption;
   - an integration nobody has run.

   On a tie, choose what blocks the magic moment.
2. **Pre-register.** Write `spike/prereg.md` from `references/templates/spike-prereg.md`: the question and the decision it settles; the method and the command; the pass line, taken from section 5; the expected value; the time box (2 h in full, 1 h in lite). Then run `state.py prereg <run> --spike`, and record 7h `running` with the `prereg=spike/prereg.md#<h12>` it printed (below). From then on the file is frozen.
3. **Run.**
   - A logic or UI question goes to the prototype skill (its LOGIC or UI branch), with the prototype kept in `spike/`.
   - Anything else gets a measurement spike: a throwaway script in `spike/`, run by one command, that prints the measured number and stores nothing.
   - Stop at the time box.
4. **Keys and money.** A spike that needs a key or a paid call stops and asks. The user runs any command that needs a key, and keys never enter the run folder.
5. **Verdict.** Write `spike/RESULTS.md` and, in PLAN.md section 9, the number against the pass line and the line `Verdict: CONFIRMED`, `Verdict: REFUTED` or `Verdict: INCONCLUSIVE`. Put the measured value in the section 5 budgets table and delete section 9's `pending` line. Log `## Spike` in PLAN-REVIEW-LOG.md.
   - REFUTED: switch the layer to its runner-up, as its "Runner-up wins if" line says. Edit that layer's selection record, PLAN.md sections 5 and 6 and Appendix A in place, and log the switch under `## Spike` and as a Decisions line; steps 7i and 7j check the changed plan. Recording 7d again instead would make 7e to 7g stale and block this step. When the architecture changes too, offer `rerun=bakeoff`.
   - INCONCLUSIVE: the budget stays estimated and becomes M1's first check.

## Done when

`state.py check <run> --exit 7h` passes: section 9 holds a Verdict, a 7h running record carries the spike's `prereg=`, and `spike/prereg.md` is unchanged since then.

## Checkpoint

None, unless the spike needs a key or a paid call.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7h --status running --by claude \
  --set prereg=spike/prereg.md#<h12> --note "spike: <question>"
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7h --status passed --by claude \
  --note "<CONFIRMED|REFUTED|INCONCLUSIVE>: <number> against <pass line>"
# lite mode, no trigger fired (section 9 reads "SKIPPED: <reason>"):
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7h --status skipped --by claude \
  --set size=lite --note "lite: no [LB] budget left estimated"
```

**Cost:** 30 to 120 min of agent time; 0 to 20 min of the user's.
