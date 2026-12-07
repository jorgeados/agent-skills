---
name: ask-codex-while-grill
description: Pause an active grilling/interview session to get Codex's second opinion on the current question only, via a one-shot `codex exec`. Use when the user says things like "ask Codex", "get a second opinion from Codex", or "pause the grill-me interview" mid-interview.
---

Pause the interview on the exact question you're on — this is a second opinion, not a handoff. Do not advance to the next question and do not let Codex take over the interview.

## Step 1: Assemble a context packet and show it to the user first

Before calling Codex, build this packet and show it in chat for confirmation:

1. **The question** — the exact question currently on the table, stated in full.
2. **Dependent prior answers** — only the 2–4 prior interview answers this decision actually depends on (not the whole transcript).
3. **Relevant codebase facts** — file paths, existing patterns, or constraints you've already pulled for this question. If none, say so explicitly.
4. **The decision** — what the user is trying to decide, and what "a good answer" would let them do next.
5. **Your own recommendation** — your current position, stated plainly, so Codex is reacting to a real stance rather than a neutral prompt.

Wait for the user to confirm or amend the packet before sending anything to Codex.

## Step 2: Send to Codex via one-shot `codex exec`

Once confirmed, send the packet as a single prompt via `codex exec` (non-interactive, one-shot — not a session handoff). Include all five elements from the packet verbatim so Codex has full context in one shot.

## Step 3: Report back

Report:
- Codex's answer, verbatim.
- Exactly where Codex agrees with your recommendation, and exactly where it diverges — be specific about the point of divergence, not just "it disagreed."

Then resume the interview from the same question, incorporating whatever the user decides.
