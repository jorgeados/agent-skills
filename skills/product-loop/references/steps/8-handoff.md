# Step 8 — Hand-off

_Read when 8 runs, runs again, or is imported._

**Goal.** The build packet, carrying the approved bytes of PLAN.md, in the build repository, and the build started with the user's chosen builder.

**Runner and fallback.** codex-build or cursor-build, which product-loop starts with the Skill tool; `/to-tickets` and `/implement`, which only the user can type, because they carry `disable-model-invocation`.

## Procedure

1. **Entry check.** `state.py check <run> --for 8` passes. After a DEFER verdict, the user re-confirms, in their own words, that they will build a product whose demand is untested.
2. **Ask** (mandatory gate) which builder and which repository, and end your turn. Recommend:
   - release 1 of under about one week, as one work order: codex-build with `SPEC_FILE=PLAN.md`;
   - anything larger: `/to-tickets PLAN.md`, then build each ticket with codex-build, cursor-build or `/implement`;
   - `/to-spec` only when the user wants a spec in the issue tracker. It re-synthesizes a spec from the conversation, so the approval does not cover its output.
3. **Repository.** An existing path, or a new folder with `git init` on the user's yes.
4. **Build packet.** Copy PLAN.md, builder-check.md, PLAN-REVIEW-LOG.md and `golden/`, plus `spike/` and CONTEXT.md when they exist, to the repository root. On request, copy them to `docs/plan/` instead; then `SPEC_FILE` and `repo=` point there.
5. **Hash check:** `state.py check <run> --for 8 --plan <packet>/PLAN.md` must pass: the copy is byte-for-byte the approved plan, after normalization.
6. **Commit** the packet only on the user's yes. codex-build needs a clean working tree.
7. **Start the build.**
   - codex-build: from the repository root, invoke it with the Skill tool and args `SPEC_FILE=PLAN.md LOG_FILE=PLAN-REVIEW-LOG.md`. Its builder check skips, because builder-check.md ends with the `Spec hash:` of this exact PLAN.md, and PLAN-REVIEW-LOG.md shows Codex approved it after every builder-check answer.
   - cursor-build: it takes an existing plan by path and has no builder check of its own. From the repository root, invoke it with args `Build from <repo>/PLAN.md. It is frozen and approved; follow it exactly and report any deviation.`
   - The ticket route: print the lines the user types: `/setup-matt-pocock-skills` (once per repository, when no issue tracker is configured), `/to-tickets PLAN.md`, then `/implement`.
8. **Offer once:** start the build as a cloud session nested under this one. Take the repository and environment names from `list_start_targets`. The brief names the branch to check out, the steps, and what done looks like. Where that tool is missing, leave out this offer.
9. **Offer once:** startup-design in its Fast Track mode, with `evidence.md`, `demand.md` and `competitor-landscape.md` as its research inputs, for the business documents.
10. **Remind** the user that the build is done only when last-20-percent's walk (its audit mode) delivers the magic moment.

## Done when

`state.py check <run> --exit 8` passes: the record carries `builder=` and `repo=`, and the copy in the repository matches the approved hash.

## Checkpoint

Mandatory: the builder and the repository, in the user's own words. "Stop here" is recorded as `skipped`, with the user's words.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 8 --status passed --by human \
  --quote "<the user's words>" --set builder=<codex-build|cursor-build|tickets|implement> --set repo=<absolute repo path> \
  --note "packet copied; build started with <builder>"
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 8 --status skipped --by human \
  --quote "<the user's words>" --note "stopped before the build"
```

**Cost:** about 10 to 15 min with step 7k; 10 min of the user's.
