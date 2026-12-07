# Step 7d — Technology selection

_Read when 7d runs, runs again, or is imported._

Adapted in our own words from BMAD's selection method (MIT): https://github.com/bmad-code-org/BMAD-METHOD/tree/main/skills/bmad-deep-recon

**Goal.** For each load-bearing layer, a pick chosen from a fresh field that includes a wildcard, scored against hard requirements and weighted preferences, with its runner-up, its exit cost and its sensitivity: `work/selection/<layer>.md`, PLAN.md section 6, and the section 5 budgets table.

**Runner and fallback.** product-loop, with one technical-pack researcher per layer (fresh subagents, `references/research-packs.md`).

## Procedure

1. **Requirements.**
   - HARD requirements pass or fail: [LB] ceilings, HARD constraints, compliance, platform, licence, team skills.
   - Weighted preferences sum to 100. The defaults are in `references/templates/selection-record.md`: fit to [LB] budgets 25, build speed for the chosen builder 20, cost at launch and at 12-month scale 15, ecosystem health and five-year regret 15, lock-in and exit cost 15, operational burden 10.
   - Ask the user to confirm the weights and the [LB] marks in one batch, and end your turn.
2. **Field.** For each layer under `### Load-bearing layers` in the decision map:
   - build a long list from sources no more than 6 months old: sota.md's candidate finalists, and the Stack implications section of competitor-landscape.md;
   - screen it by the HARD requirements;
   - keep 3 to 5 finalists: the leader, 1 or 2 challengers, and exactly one wildcard.
3. **Score.** Each matrix cell gets a score from 1 to 5 with a dated citation. A vendor's number needs an independent second source. A cell that separates the top two finalists needs two sources. Mark contested cells.
4. **Cost and lock-in.** Record the total cost at the 12-month scale from section 5; the pricing history (Wayback Machine); the exit path (export format, open standard, self-hosting); a migration estimate in builder-days; and the licence.
5. **Sensitivity.** Change the two heaviest weights by 20% in each direction. A leader that loses its lead is **fragile**, which triggers steps 7e and 7h in lite mode.
6. **Record.** Write `work/selection/<layer>.md` from `references/templates/selection-record.md`, with every label, and copy its labels into PLAN.md section 6 under `### <layer>`. Cosmetic layers get one line each above the first record: `- <layer>: <default> — <reason>`. Copy each scored matrix into Appendix A.
7. **Budgets table** in section 5: `| Budget | [LB] | Target | Ceiling | Source | Measured | How measured | Status |`.
   - Always consider: magic-moment latency at p50 and p95; throughput at 12 months; data volume; cost per active user per month as a share of the price; client limits; availability; privacy and residency.
   - A number without a source is a question for the user.
8. Delete the `pending` lines of sections 5 and 6 and Appendix A.

## Done when

`state.py check <run> --exit 7d` passes: each layer has its record with every label, and its Finalists line names the wildcard.

## Checkpoint

The user confirms the weights and the [LB] marks.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7d --status passed --by claude \
  --note "<n> layers; fragile: <layers or none>"
```

**Research depth:** `light` 3 finalists; `standard` 3 to 5; `deep` 5, plus a deep dive on the wildcard.

**Cost:** full 20 to 60 min; lite 10 to 25 min. User time: 5 to 10 min.
