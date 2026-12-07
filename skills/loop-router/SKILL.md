---
name: loop-router
description: Choose whether an agent task benefits from a loop, which architecture fits, and when to combine them. Use for loop selection, substantial tasks needing repeated implementation or review, stalled retries, or improving a reusable skill or workflow. Skip routine edits and ordinary questions unless explicitly invoked.
---

# Loop Router

Choose the least expensive process that can produce credible evidence of success. A loop earns its place when feedback can change the next action enough to justify the extra work. **No loop** is a normal result.

Select the process for the user's current task, then carry out the work already requested. If the user asks only for a recommendation or plan, return that decision without starting implementation. If invoked without a new task, use the active task from the conversation; ask for a task only when none is identifiable. Respect a process the user explicitly chose; suggest a change only when the evidence warrants it.

## Assess the task

Use the request and relevant artifacts to answer these questions. Inspect only enough context to decide; ask about missing product intent only when it changes the next consequential action.

- **Target:** One deliverable, a reusable skill, or the process coordinating several steps?
- **Evidence:** What observable behavior, source, test, benchmark, rubric, or human preference distinguishes an improvement from churn? Are the checks relevant and executable?
- **Difficulty:** Is another attempt likely to help? Which concrete failure would independent review catch? Can review dimensions be separated?
- **Payoff:** Will lessons help future cases, or is this a one-off? Is the bottleneck in a component or in coordination?
- **Constraints:** Scope, remaining time, user limits, available tools, permitted delegation, and any existing workflow that already owns retries.

Separate objective checks from judgment. A model's confidence or a rising score alone is weak evidence. When the desired outcome is still undefined, start with bounded discovery, an example, or a prototype to establish a useful target; adding reviewers does not resolve missing user intent.

## Select an architecture

| Architecture | Use when | Feedback and stopping evidence |
| --- | --- | --- |
| **No loop** | A direct pass and appropriate check are enough; further iteration would mostly add overhead. | Deliver and check once. Ordinary local corrections need no orchestration. |
| **Stateless / fixed-goal** | A bounded task has credible acceptance checks and may need several corrective attempts. | Implement → run checks → fix observed failures; finish when the required behavior and checks pass. |
| **Verification** | Acceptance needs an evaluator beyond the implementer's own check: behavior review, a benchmark, or a grounded rubric. | Implement → evaluate → fix supported findings; finish when gates and the declared quality bar pass. |
| **Multi-agent review** | At least two distinct, consequential review dimensions benefit from independent attention. | Specialists inspect the same artifact → coordinator resolves findings → builder fixes them → affected specialists recheck. |
| **Learning** | The target is a reusable skill, prompt, or component, with representative cases on which improvements can be compared. | Baseline → candidate change → compare outcomes → retain supported improvement and record a scoped lesson. |
| **Workflow improvement** | Repeated runs show a bottleneck in ordering, routing, handoffs, or verification across a process. | Run process → measure quality and overhead → change one process variable → compare subsequent runs. |

“Stateless” here means a fixed procedure without persistent learned changes to that procedure. Working files and a run record still have state. Objective acceptance checks do not make the model deterministic or prove every requirement is covered.

Use the fixed-goal cycle directly when sufficient. Before using **verification or multi-agent review**, read [references/review.md](references/review.md). Before **learning or workflow improvement**, read [references/improvement.md](references/improvement.md).

## Combine only complementary mechanisms

Identify a primary architecture, then add a mechanism only for a named gap it closes. One coordinator owns the acceptance criteria, total budget, and completion decision. Existing task workflows keep their own state and execution machinery; adapt their review stage instead of wrapping them in another orchestrator.

- **Fixed-goal + verification:** Cheap checks during implementation; one independent acceptance review at the end or after a meaningful milestone. Example: a feature whose unit tests miss the user journey.
- **Verification + multi-agent review:** Specialists supply evidence inside the verification stage. They do not each start their own repair loop. Example: a broad change needing both compatibility and authorization review.
- **Learning + verification:** Evaluate skill revisions against frozen cases and quality gates. Add specialists only if distinct evaluation dimensions justify them.
- **Workflow improvement around a delivery loop:** Keep ordinary delivery checks inside each work unit. Assess process changes between comparable units or runs, after a measured coordination problem appears.

Learning changes a component; workflow improvement changes the coordination. If both might help, isolate and evaluate one change before adding the other. A one-time lesson or routine bug fix does not justify either architecture. Avoid stacking all patterns merely because a task is large.

When an installed `claudex-loop` fits a task needing a requirements interview, cross-model plan review, and optional build, let it own those stages and its retry budget. Read its host guidance: the full workflow is Claude Code-led. For an already settled plan, consider the installed `codex-review` instead of repeating the interview. These integrations are optional; use them only when available and justified by the task.

## State a compact decision

For an explicit routing request, provide:

> **Choice:** Architecture or combination, with the primary loop identified.
> **Why:** Task evidence that justifies it and the nearest simpler alternative.
> **Run:** Sequence, implementer/evaluator ownership, concrete checks, and budget.
> **Stop or change:** Success gates, stall condition, and evidence that would justify switching.

Keep a no-loop decision to one or two sentences. On implicit activation, fold the choice and reason into the normal progress update, then continue; avoid a separate planning document unless the task needs it. For uncertain routing, choose the lighter provisional option and name the observation that would change it.

## Bound and operate the loop

Before execution, set a finite budget covering **all** work units, review calls, and experiments. Reuse user limits. If none exist, start with up to **3 work-and-check rounds for one bounded work unit**, at most **2 specialist reviewers per review stage**, and at most **2 candidate changes for an improvement experiment**. These are conservative planning defaults, not claims about an optimal number. For multiple units, declare the total before starting. Nested stages consume the parent budget; a new role or route does not reset it.

1. Establish the starting artifact and acceptance checks. Where useful, preserve an identifiable working version using the project's existing mechanism. Preserve unrelated edits; do not add automatic commits or rollback hooks merely for this skill.
2. Each round makes a specific change, collects fresh evidence, and identifies the next action. Change the next attempt based on the observed failure. Re-run affected checks and the required final gates; broaden review when the change creates new risk.
3. Keep acceptance requirements, test meaning, and scoring criteria stable during optimization. Correct a defective check from independent requirements evidence and disclose the correction; disabling failures or lowering thresholds is not success.
4. Two consecutive rounds without material progress, oscillating fixes, or exhausted budget end the current loop. Stop sooner when the verifier is unusable, required access is missing, or an action's outcome is uncertain and repeating it could duplicate an external effect. Preserve the best valid work and diagnose or report the specific gap. A voluntary planning budget may be revised openly for a justified new approach; user limits remain binding.
5. Declare completion only with evidence for the task's required outcomes. If the loop ends first, report what is complete, what remains, why iteration stopped, and the next useful action. Ending a loop is not completing the task; continue independent, authorized work where useful without concealing a restarted loop.

For a run likely to outlive the current context, use the project's existing task record or a small local record containing the decision, acceptance criteria, current artifact, remaining budget, per-round evidence, rejected attempts, and next action. A new session reloads and verifies that record before continuing. Simple work needs no ledger. Report observed time or usage when available; label estimates and never invent token costs.

## Fit the host

Operate through the current host's available tools and permissions. This skill is an instruction workflow; loading it does not install a background runner or ensure work survives a closed session. Use native agents only when available and permitted. Without them, use sequential review passes and describe the reduced independence honestly.

Keep external actions within the user's task authorization. Invoking this skill alone does not authorize publishing, sending messages, changing global skills, scheduling work, creating a native goal, or bypassing permissions. Reuse authorization already given for the actual task. Local lessons may be recorded when relevant; apply persistent skill or workflow changes only when those artifacts are within scope.

For host-specific invocation, installation, and capability fallbacks, read [references/platforms.md](references/platforms.md) only when needed. For validating changes to this router, use [references/evaluation.md](references/evaluation.md); those examples are not a checklist for ordinary tasks.
