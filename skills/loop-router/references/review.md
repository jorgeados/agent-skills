# Verification and specialist review

## Verification

Separate producing the artifact from evaluating it. A review pass can be sequential; an independent context is useful when implementation assumptions could bias evaluation. Prefer existing meaningful tests, source checks, benchmarks, and acceptance examples over an invented numeric score.

Before implementation, define:

- Required behaviors and hard gates, each with a concrete check or evidence source.
- Any judgment dimensions and what acceptable performance looks like on each.
- What cannot be verified here and whether that missing evidence prevents acceptance.

Use a score only when it helps compare candidates. Fix the rubric, examples, and threshold before comparing; require hard gates separately. A high aggregate cannot compensate for a broken required behavior. For subjective work, identify which judgments belong to the user and bring a concrete candidate to that decision. Do not optimize taste indefinitely.

The evaluator receives the request, acceptance criteria, artifact or diff, relevant context, and verification evidence. Keep the builder's self-assessment out of an independent evaluator's initial prompt where practical. The evaluator inspects the artifact and reports evidence; it does not edit it. If read-only tool permissions exist, use them. Otherwise state the reviewer role boundary without claiming sandbox enforcement.

A useful finding includes a location or example, the requirement affected, the consequence, evidence, and a proposed check. Distinguish blocking defects, justified improvements, and preference. The builder addresses supported findings within scope and the evaluator rechecks changed areas. Rejected findings get a reason; resolving a debate is not a majority vote.

## Multi-agent review

Use separate reviewers when their scopes are both consequential and meaningfully different. Choose scopes from the task: for example behavior and compatibility, authorization boundaries, domain accuracy, accessibility, or source reliability. Do not instantiate a fixed panel for every task.

If native delegation is available and permitted, delegate those bounded review scopes to separate agents. Give each the same artifact snapshot and acceptance contract plus its own focus. Keep file writes with the coordinator or a single builder. Concurrent reviewers read a stable version; re-review when subsequent edits invalidate their findings. If delegation is unavailable or restricted, inspect the dimensions sequentially and call them review passes, not independent agents.

Collect all findings before adjudicating. Merge duplicates, resolve contradictory recommendations against requirements and evidence, and prioritize by impact. Specialists supply review evidence inside one parent cycle. Give them the parent budget and no authority to recursively recruit reviewers or restart repairs.

On later rounds, call back only the specialists affected by the fixes, unless the edits span their boundaries. A missing required reviewer is incomplete evidence, not an automatic pass. More agents or more agreement do not establish correctness.

## Short role briefs

Adapt only when delegation is justified:

**Reviewer:** “Review [artifact/version] against [requirements] with focus on [dimension]. Inspect the supplied files and evidence without editing. Return supported findings with location, impact, and verification steps. State evidence gaps. Work within [budget]. Do not delegate.”

**Builder:** “Address the coordinator's accepted findings in [scope]. Preserve the acceptance contract. Verify the required behavior and return the changes, evidence, and remaining failures. Use [remaining budget]; do not start another orchestration layer.”
