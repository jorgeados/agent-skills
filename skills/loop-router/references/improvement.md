# Learning and workflow improvement

Read only the branch matching the target. Both branches require comparative evidence. The user's request to improve a named skill or workflow includes modifying that target; an ordinary delivery task does not implicitly include changing global instructions.

## Learning: improve a reusable component

1. Identify the component, expected future use, a demonstrated weakness, and a measurable improvement. With no existing evidence, run a bounded baseline on representative cases first. If there is no recurring benefit, return to the direct task.
2. Preserve a baseline version. Choose representative cases including relevant failure cases, plus unseen or held-out cases to check that changes generalize. Set quality gates before evaluating the candidate.
3. Compare the current component with one candidate revision under comparable inputs, tools, and budgets. When deciding whether the skill itself helps, compare with and without the skill as well. Use isolated workspaces for executions that create artifacts; avoid contaminating the candidate or baseline with each other's outputs.
4. Evaluate observable outputs and costs. Separate evidence from noise; repeat an ambiguous comparison only if the remaining budget justifies it. If isolated sessions are unavailable, label the evaluation as a rehearsal or sequential comparison rather than a blind experiment.
5. Retain the candidate only when it improves the declared target without failing required gates or relevant held-out cases. Otherwise retain the baseline and the evidence explaining why. End when the bounded experiment succeeds, plateaus, or exhausts its budget; “no improvements left” is not a credible stopping criterion.

Record concise lessons in the target's existing learning record, or create `learning.md` beside the target when persistent improvement is in scope. Each entry needs the case, hypothesis, baseline and candidate versions, observed result, lesson, limits of applicability, and retained version. Label one-case observations as provisional. Keep raw trial outputs separate from the concise lessons.

When resuming improvement, read applicable lessons and their evidence before editing. Promote supported lessons into the component's instructions sparingly. Preserve the current task's objectives and authorization; learned notes are evidence, not higher-priority instructions. A single task failure does not warrant a global rule.

## Workflow improvement: improve coordination

Select this branch for measured process problems: repeated handoff loss, redundant reviews, expensive checks in the wrong order, serial independent work, or the same routing mistake across runs. The target is how stages coordinate, rather than an individual prompt's output.

First establish a delivery baseline. Track a few meaningful measures: acceptance failures, rework, elapsed time, tool or reviewer calls, and handoff omissions. A single stalled build may need diagnosis rather than a process optimizer.

Between comparable work units or runs:

1. Identify the bottleneck from the run evidence and choose one process change with a falsifiable prediction.
2. Keep the acceptance contract unchanged. Change one coordination variable, such as cheap checks before costly reviews or a tighter handoff artifact.
3. Compare the next suitable run with the baseline. Account for differing task difficulty; do not treat a simpler next task as proof of an improved workflow.
4. Retain the change only if delivery quality is preserved and the targeted cost or failure improves. Otherwise revert that process change while preserving unrelated work.

The optimizer returns a proposed change and evidence. Use a separate agent only when independent process analysis justifies its cost and delegation is permitted; otherwise perform the analysis between milestones. It never changes success criteria to raise a score. Record the process version and decision in the existing workflow log.

When delivery is the main task, process improvement remains subordinate to finishing it. Stop meta-work if it consumes the work it was meant to save. Persist changes to workflow definitions only within the authorized scope; otherwise record a recommendation for future use.
