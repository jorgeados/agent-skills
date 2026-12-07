---
name: cursor-build
description: Claude Code plans, reviews, and steers implementation by Cursor Agent. Use when asked to have Claude supervise Cursor, delegate a build to Cursor, or use Cursor as the coding workhorse.
---

# Claude steers, Cursor builds

This workflow is Claude Code-led. Claude owns requirements, the plan, independent review, testing, and corrective feedback. Cursor Agent performs implementation and code corrections through its CLI, using the user's Cursor account and configured model. Codex is not part of this workflow. If loaded in another host, prepare the task brief for Claude Code rather than impersonating Claude.

## Work order and scope

Inspect the target repository and its instructions. Resolve consequential requirements and infer routine choices from the code. Reuse an existing concrete plan; otherwise write one using the repository's task-note convention, falling back to `.scratch/cursor-build/<task>/PLAN.md`.

The plan must state the goal, acceptance criteria, allowed paths, constraints, exclusions, and exact verification commands. Derive checks from the repository and include manual verification where automated checks cannot establish the requested behavior. Cursor's initial session does not inherit Claude's conversation or tools, so write all essential context into the work order.

Respect the user's authorization: a planning-only request ends with the plan; an authorized build can proceed without asking again simply because a plan was written. Record the repository root, starting commit, existing tracked diff, and untracked files before delegation. Preserve existing work. When unrelated changes prevent reliable attribution, use a separate checkout and ensure relevant uncommitted input is available there before starting. Leave the user's changes intact.

## Prerequisites

Find the Cursor Agent executable: `agent`, `cursor-agent`, or the corresponding absolute path under `~/.local/bin/`. The editor launcher named `cursor` alone is not proof that the agent CLI exists. Check the executable's `--version`, `--help`, and `status` once. Install only from Cursor's official CLI instructions when needed and authorized. If not authenticated, use `agent login` and have the user complete its normal browser sign-in; never request or copy secret values.

Use Cursor's configured model unless the user selects another. Report the actual model when observed in the run's initialization event; distinguish it from an unverified configuration assumption. Keep Claude as supervisor even if Cursor happens to use a Claude model internally.

## Delegate the build

Create a private unique run directory with `mktemp -d`. Persist its absolute path, the repository root, plan path, starting state, round budget, and process handle beside the plan. Write a complete `prompt.txt` in the run directory with:

- The task goal, absolute plan path, relevant source paths, and repository instructions.
- Allowed changes, pre-existing task inputs, exclusions, and acceptance criteria.
- Exact proof commands and the expected report: changed files, test results, failures, and deviations.
- A requirement to implement the agreed plan and report infeasible requirements for Claude to resolve, rather than redesigning the task.
- A prohibition on changing the supervisor's plan, committing, pushing, publishing, or delegating to another coding agent. Those decisions stay with Claude under the user's authorization.

Supply any necessary results from Claude-only tools as usable work-order input; do not forward secrets or assume those tools exist in Cursor's session.

Run from the target project using Claude's Bash tool. For long builds use its background execution and retain the job handle; otherwise allow sufficient runtime. The example variables below stand for recorded absolute values. Restore them in each new shell, or use their quoted literal paths. `CURSOR_BUILD_AGENT` is the resolved executable path.

```bash
"$CURSOR_BUILD_AGENT" --print --force --sandbox enabled --trust \
  --workspace "$CURSOR_BUILD_REPO" --output-format stream-json \
  "$(cat "$CURSOR_BUILD_RUN/prompt.txt")" < /dev/null \
  >"$CURSOR_BUILD_RUN/events-0.jsonl" \
  2>"$CURSOR_BUILD_RUN/stderr-0.txt"
```

`--force` enables headless edits and command execution; explicit deny rules still apply. `--sandbox enabled` retains the Cursor sandbox. `--trust` applies only to the task workspace the user authorized. On a sandbox, network, permissions, or authentication failure, report the exact restriction and address authorized setup through Claude's normal permissions. Keep the sandbox enabled; do not silently substitute another builder or claim an unsupported sandbox succeeded.

Capture the actual exit code. Parse the stream's `system`/`init` event for `session_id` and observed model. Persist the exact session ID, even if the build later fails. Treat success as a zero exit plus a terminal `result` event without an error indication; read its `result` text as the builder's report. Keep stderr and raw events for diagnostics rather than flooding the chat with them. Failed or interrupted builds may have partial edits: inspect the working state before deciding how to recover.

While a background run works, give brief progress updates and avoid concurrent edits to its source files. When it finishes, tell the user Cursor finished and Claude is starting independent verification.

## Claude verifies independently

Read the full actual change relative to the recorded starting state, including new files. Check every acceptance criterion, scope, correctness, and fit with surrounding code. Attribute pre-existing changes separately. Run the required verification commands yourself with Claude's tools and inspect actual results; Cursor's claims are advisory.

Append the round's report summary, findings, and independent check outcomes to a review log beside the plan. Completion requires an acceptable diff and the required independent checks. State any unverified behavior honestly.

## Steer corrections in the same Cursor session

Use up to two correction rounds by default, or the user's stated limit. Write each correction prompt to a fresh file specifying the concrete failure, affected paths, expected behavior, and proof required. Preserve the user's requirements; resolve any necessary design change with them before changing the plan.

Resume the captured session ID, not the latest session. Restore the recorded variables in the current shell and use fresh numbered output files each round:

```bash
"$CURSOR_BUILD_AGENT" --resume "$CURSOR_BUILD_SESSION" \
  --print --force --sandbox enabled --trust \
  --workspace "$CURSOR_BUILD_REPO" --output-format stream-json \
  "$(cat "$CURSOR_BUILD_RUN/fix-1.txt")" < /dev/null \
  >"$CURSOR_BUILD_RUN/events-1.jsonl" \
  2>"$CURSOR_BUILD_RUN/stderr-1.txt"
```

Capture exit status, require a successful terminal result, read the corrected diff, and rerun affected checks plus required final verification independently. Diagnose a failed resume before creating a replacement session; any replacement needs the complete work order and remaining findings.

When the correction budget is exhausted, report remaining issues and preserve the artifact. More rounds or Claude taking over implementation require the user's direction. Keep the construction work in Cursor rather than silently moving it back into Claude.

## Finish

Report the delivered behavior, independent verification, deviations, rounds used, and plan/log paths. Claude handles any separately authorized commit, push, or publication. Describe the division accurately: Claude spent tokens on planning, review, and steering; Cursor handled implementation. Do not promise a specific usage reduction or conflate Cursor CLI work with control of an already-open editor chat.

Inside Claude Code:

```text
/cursor-build Build <task>. You own the plan and review; use Cursor for implementation and send corrections back to it.
```

An existing plan can be supplied by path. A planning-only request stops before launching Cursor.
