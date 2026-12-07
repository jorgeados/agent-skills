# Step 7g — Senior review

_Read when 7g runs, runs again, or is imported._

**Goal.** PLAN.md v2: the plan reviewed, in an isolated context, by a senior engineer who researched what is true now, with every blocker and major finding accepted or rejected for a stated reason.

**Runner and fallback.** junior-to-senior, through the Skill tool, with its Phase 1d isolation (the review runs in a subagent that never saw the reasoning behind the plan). Without it, a fresh subagent reviews `work/plan-v1.md` against `references/research-packs.md`'s technical pack and returns blockers, majors, minors and open questions.

## Procedure

1. Freeze a copy: `cp <run>/PLAN.md <run>/work/plan-v1.md`.
2. Invoke junior-to-senior on `work/plan-v1.md`. On a greenfield run, its "code research" reads the run files instead of a codebase: `sota.md`, `work/selection/` and `competitor-landscape.md`.
3. Save its review, the Promoted Plan, the delta and the open questions to `work/senior-review.md`.
4. Merge v2 into PLAN.md under the template's headings. Show the user the delta; never replace the plan silently.
5. Log `## Senior review` in PLAN-REVIEW-LOG.md as the table `| ID | Severity | Finding | Decision | Reason |`. Every blocker and major finding is accepted or rejected, with a reason. When the review found none, write the line `No blockers or majors.`
6. Send the open product questions to the user in one message, and end your turn.
7. A changed load-bearing pick updates its selection record. A changed architecture: offer `rerun=bakeoff`.

## Done when

`state.py check <run> --exit 7g` passes: every blocker and major in the log's table has accept or reject.

## Checkpoint

The open product questions, in one message.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7g --status passed --by claude \
  --note "v2: <n> blockers, <n> majors; <n> accepted"
```

**Cost:** 20 to 50 min of agent time; 5 to 10 min of the user's.
