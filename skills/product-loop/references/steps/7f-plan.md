# Step 7f — Plan v1

_Read when 7f runs, runs again, or is imported._

**Goal.** PLAN.md v1: every section filled from the run's records, so that a builder with no session context could start from it.

**Runner and fallback.** product-loop and `references/templates/PLAN.md`.

## Procedure

Fill every section that still reads `pending`, except section 9, and delete each `pending` line as you fill it:

1. **Banner**, final from now until 7j:
   - `> Demand: GO|NARROW|UNTESTED (<the result in one line>)`. A DEFER verdict writes `UNTESTED`.
   - `> Degraded: none`, or every row of STATE.md's Degradations table.
2. **Section 6** from the selection records.
3. **Section 7** from the bake-off decision, or from steps 7c and 7d when 7e was skipped: modules and interfaces, data model, request path with latency per hop, failure handling, security and privacy, observability. Then the table `| AD-n | Decision | Binds | Prevents | Rule |`, one row per decision two separately built parts could otherwise make incompatibly. (AD-n with Binds, Prevents and Rule is adapted from BMAD's architecture spine template, MIT: https://github.com/bmad-code-org/BMAD-METHOD/blob/main/skills/bmad-architecture/assets/spine-template.md)
4. **Section 8:** the complexity table, one row per part added beyond the simplest design, then a paragraph starting `Rejected simpler architecture:` that names the simplest design that could work and the HARD requirement or [LB] budget it fails. (Budgets, NEEDS CLARIFICATION and complexity tracking are adapted from GitHub Spec Kit's plan template, MIT: https://github.com/github/spec-kit/blob/main/templates/plan-template.md)
5. **Section 10:** tracer-bullet milestones, golden artifacts first. M1 tests the riskiest demand assumption or delivers the magic moment; after a DEFER verdict, M1 is the demand test. Each milestone is `### M<n>: <name>` with `- Deliverable:`, `- Proof:` and `- Done when:` lines.
6. **Section 11:** the acceptance checks and one `PROOF_CMD: <command>` line.
7. **Sections 12 to 16** and **Appendix C**. Section 16 starts as the builder notes known so far; step 7i adds the builder check's answers. Appendix B reads `skipped: <reason>` when 7e was skipped.
8. **Build-packet rules.** At hand-off, PLAN.md, builder-check.md, PLAN-REVIEW-LOG.md, `golden/`, `spike/` and CONTEXT.md are copied into the build repository, and nothing else. So:
   - relative links point only to `golden/`, `spike/`, `PLAN-REVIEW-LOG.md`, `builder-check.md`, `CONTEXT.md`, or a `#anchor`; other run files are named in plain text;
   - no local paths (`/Users/`, `~/`, `file://`); write `$HOME` for a user's home folder;
   - no `VERDICT:` lines and no 64-character hashes: the review status and the approved hash live in STATE.md and the log, because either would change PLAN.md's own hash;
   - no `TODO`, `TBD` or `??` outside code: settle each, or move it to section 14 as an open question.
9. Run `state.py lint-plan <run>`. Before step 7h, only the section 9 spike line may fail.

## Done when

`state.py check <run> --exit 7f` passes (the title and every heading, in order), and lint-plan reports nothing but the section 9 spike line.

## Checkpoint

None.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7f --status passed --by claude --note "PLAN.md v1"
```

**Cost:** 10 to 20 min.
