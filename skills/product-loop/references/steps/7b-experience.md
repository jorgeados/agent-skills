# Step 7b — Experience

_Read when 7b runs, runs again, or is imported._

**Goal.** The magic moment specified as concretely as the plumbing: one scene, a finish list with done-criteria in PLAN.md section 3, and hand-made golden artifacts in `golden/`.

**Runner and fallback.** last-20-percent through the Skill tool, in plan mode, on `<run>/PLAN.md` (its Phases 1 to 4). Without it, apply the same four phases inline.

## Procedure

1. **Scene (Phase 1).** Write 2 or 3 candidate scenes. Each has a named person from the tested segment and a real task from the evidence. Recommend one; ask the user to pick and end your turn.
2. **Finish list (Phase 2).** The scene list minus the noun list is the finish list. Write it into section 3, one item per line: `- [ ] F<n>: <item>. Done when: <check>`.
3. **Golden artifacts (Phase 3).** Hand-make the best possible output in `golden/`, with real content from `evidence.md` and never placeholder text.
4. **Front-load (Phase 4).** Plan the golden artifacts into the first milestones; step 7f writes section 10 that way.
5. **Budgets.** Add each budget the scene implies, such as time to first value or answer latency, to the section 5 budgets table with `experience` as its source. Mark it `[LB]` when it decides a selection or the magic moment.
6. Delete section 3's `pending` line.

## Done when

`state.py check <run> --exit 7b` passes (`state.py explain 7b`).

## Checkpoint

The scene pick.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7b --status passed --by claude \
  --note "scene <name>; <n> finish items; <n> golden artifacts"
```

**Cost:** 15 to 30 min of agent time; 10 to 15 min of the user's.
