# Step 7a — Interview

_Read when 7a runs, runs again, or is imported._

**Goal.** Every decision that is expensive to get wrong, answered by the user or locked at a recommendation; the decision map in `work/decision-map.md`; and the PLAN.md skeleton.

**Runner and fallback.** claudex-loop's Phase 1 method, read in place and never copied. When the pointer check fails, the 6-line fallback at the end of this file.

## Procedure

1. **Pointer check.** claudex-loop's SKILL.md contains `## PHASE 1` and `### Lock the plan` (`references/tools.md`, Pointer checks).
2. **Read the method in place:**

   ```bash
   sed -n '/^## PHASE 1/,/^### Lock the plan/p' ~/.claude/skills/claudex-loop/SKILL.md
   sed -n '/^### Skill inventory scan/,/^### Output: the Assumptions Ledger/p' ~/.claude/skills/claudex-loop/SKILL.md
   ```

   Follow both, with three changes:
   - the run files replace claudex-loop's Phase 0 recon;
   - stop where claudex-loop says "Lock the plan": product-loop writes PLAN.md from its own template;
   - claudex-loop's Codex review does not run here; step 7j reviews the final plan.
3. **Assumptions ledger.** Present it in one batch. Every entry cites a run file and section, such as `demand.md#Purchase-intent test`.
4. **Decision map.** Write `work/decision-map.md` from `references/templates/decision-map.md`, with three lists:
   - `### Load-bearing`: asked one at a time, in claudex-loop's four-line format (the question, why it matters, the recommendation, if we guess wrong);
   - `### Cosmetic`: one batch, each with its default;
   - `### Load-bearing layers`: the layer slugs step 7d selects for, such as `data-store`, `auth`, `sync`, `inference`, `hosting`, `client`, `payments` or `search`. In lite, list at most the 2 layers that matter most, and move the rest to Cosmetic with a default each: step 7d's exit check needs a selection record for every layer listed.

   The map always covers: the wedge scope; platforms and distribution; data ownership and privacy; money flow; what "v1 done" means; the build budget (time, team, and a ceiling on monthly running cost); and which budget targets become HARD requirements.
5. **Ask only what is open.** The run files already settle the segment, the price, the wedge, the rivals and the capability answers; log those in the ledger instead of asking. Check an item off (`- [x]`) when the user answers it.
6. **Escape hatch.** Offer it when more than 8 load-bearing questions remain (lite: after 5). When the user takes it, lock every open item at its recommendation, check it off with `(recommended)`, and add this line to the decision map: `Escape hatch: accept all remaining recommendations — "<the user's words>" (<YYYY-MM-DD>)`.
7. **Docs-aware mode.** Offer it once. On a yes, keep `<run>/CONTEXT.md` as a glossary only, as claudex-loop describes.
8. **PLAN.md skeleton.** Copy `references/templates/PLAN.md` to `<run>/PLAN.md`. Draft sections 1, 2, 4 and 13 and delete their `pending` lines; every other section keeps its `pending <step>` line. Copy `references/templates/PLAN-REVIEW-LOG.md` to `<run>/PLAN-REVIEW-LOG.md`.

## Fallback

When the pointer check fails, use this summary of the method and record `degraded=claudex-loop:inline`:
- an assumptions ledger, in one batch, each entry with its source;
- a decision map with two tiers: load-bearing and cosmetic;
- each load-bearing question in four lines: the question, why it matters, the recommendation, if we guess wrong;
- demote a question whose "if we guess wrong" line is weak to the cosmetic batch;
- the escape hatch;
- the docs-aware offer.

## Done when

`state.py check <run> --exit 7a` passes: no load-bearing item is unchecked, or the escape-hatch line is present.

## Checkpoint

The user's answers, one load-bearing question at a time.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7a --status passed --by claude \
  --note "interview closed: <n> load-bearing answered"
```

**Cost:** 30 to 90 min of agent time; 20 to 60 min of the user's.
