# PLAN — <product>: <wedge>
> Demand: <GO, NARROW or UNTESTED> (<the result in one line: top-2-box n of N, commitments, segment>)
> Degraded: <none, or every degraded step from STATE.md's Degradations table>

<!-- Step 7a writes this skeleton. Each later sub-step fills its sections and deletes their "pending <id>" lines. state.py lint-plan checks the headings, their order, the tables, and the build-packet rules in references/steps/7f-plan.md. PLAN.md never holds a review status or a hash, because either would change its own approved hash. -->

## 1 Goal and non-goals
pending 7a

<!-- Goal: one paragraph on what release 1 does for the tested segment. Non-goals: what it deliberately does not do. -->

## 2 Users, problem and evidence
pending 7a

<!-- The segment that was tested, its problem in users' words, and the evidence behind it, citing Appendix C ids. -->

## 3 Magic moment and finish list
pending 7b

<!-- The scene: a named person from the tested segment, a real task from the evidence, what they see. Then the finish list, one item per line: - [ ] F<n>: <item>. Done when: <check> -->

## 4 Release-1 scope
pending 7a

<!-- In: what ships. Out: what does not. Deferred: each deferred item with the trigger that brings it back. -->

## 5 Budgets
pending 7d

| Budget | [LB] | Target | Ceiling | Source | Measured | How measured | Status |
|---|---|---|---|---|---|---|---|

<!-- One row per budget; mark [LB] yes when the budget decides a selection or the magic moment. Status is measured, estimated or NEEDS CLARIFICATION, and an [LB] budget is never NEEDS CLARIFICATION. After the table, the scale lines: users, data and requests at launch and at 12 months. -->

## 6 Technology decisions
pending 7d

<!-- Cosmetic layers first, one line each: - <layer>: <default> — <reason>. Then one level-3 record per load-bearing layer, headed with its slug, holding every label of templates/selection-record.md. -->

## 7 Architecture
pending 7f

<!-- Modules and interfaces (the core interface from 7c: types, invariants, error modes and a usage example on the magic-moment path), data model, request path with latency per hop, failure handling, security and privacy, observability. Then the decisions table. -->

| AD-n | Decision | Binds | Prevents | Rule |
|---|---|---|---|---|

## 8 Complexity tracking
pending 7f

| Added part | Simpler alternative | Rejected because | Evidence |
|---|---|---|---|

Rejected simpler architecture: <the simplest design that could work, and the HARD requirement or [LB] budget it fails>

## 9 Spike results
pending 7h

<!-- After 7h: the question, the number measured against the pass line, and the line Verdict: CONFIRMED, REFUTED or INCONCLUSIVE. When 7h is skipped: SKIPPED: <reason> -->

## 10 Milestones
pending 7f

<!-- Tracer-bullet milestones, golden artifacts first. M1 tests the riskiest demand assumption or delivers the magic moment; after a DEFER verdict, M1 is the demand test. -->

### M1: <name>
- Deliverable: <what exists at the end>
- Proof: <the command or walk that shows it works>
- Done when: <the check>

## 11 Acceptance and proof
pending 7f

PROOF_CMD: <the exact command a builder runs to prove release 1 works>

## 12 Toolchain
pending 7f

<!-- Languages, frameworks, versions, test runner, and any installed skill the builder must load. -->

## 13 Assumptions
pending 7a

<!-- The confirmed assumptions ledger from work/decision-map.md, each with its source. -->

## 14 Risks and open questions
pending 7f

<!-- Kill assumptions still open, technical risks, and questions, each with a recommended answer. -->

## 15 Out of scope
pending 7f

## 16 Builder notes
pending 7f

<!-- Decisions a builder needs that fit nowhere else. Step 7i adds the builder check's answers here. -->

## Appendix A Selection matrices
pending 7d

<!-- The scored matrix of each load-bearing layer, copied from work/selection/. -->

## Appendix B Bake-off summary and grafts
pending 7e

<!-- The winner, how the judges voted, and each graft accepted or rejected with its reason. When 7e is skipped: skipped: <reason> -->

## Appendix C Evidence index
pending 7f

| ID | URL | Publisher | Published | Checked |
|---|---|---|---|---|
