---
name: codex-rethink-grill
description: Pause an active grilling/interview session and have Codex independently derive what IT would ask next — a blind second interviewer, not an answer. Codex never sees the current question or the interviewer's recommendation, so its question is unanchored. Use when the user says things like "rethink the question", "what would Codex ask here", "unbiased second interviewer", or "codex rethink" mid-interview.
---

Pause the interview on the exact question you're on. This skill does NOT get Codex's answer to
your question — it tests whether your question is even the right one. Codex acts as a **blind
second interviewer**: same evidence, no sight of your framing, and must produce the question(s)
IT would ask next plus its recommended answers. Do not advance the interview and do not let
Codex take it over.

## Step 1: Assemble a BLINDED context packet and show it to the user first

Before calling Codex, build this packet and show it in chat for confirmation:

1. **The goal** — what the overall grilling session is trying to decide, in one paragraph.
2. **Decisions already made** — the resolved prior answers (the design-tree branches already
   closed), stated as neutral facts, with the user's actual choices.
3. **Evidence gathered** — the relevant verified facts, measurements, file paths, and
   constraints pulled so far. If none, say so explicitly.
4. **Open territory** — a neutral, one-line statement of what area the interview has reached
   (e.g. "the next branch concerns market sizing / go-to-market / pricing"), WITHOUT revealing
   the specific question you were about to ask.

**CRITICAL — what the packet must NOT contain (this is the whole point):**
- your current pending question,
- your recommended answer or any hint of your position,
- language that telegraphs your framing (if your question assumes a dichotomy, do not bake
  that dichotomy into the packet).

State explicitly in chat, above the packet: "Blinded — my pending question and recommendation
are withheld so Codex can't anchor on them."

Wait for the user to confirm or amend the packet before sending anything to Codex.

## Step 2: Send to Codex via one-shot `codex exec`

Once confirmed, send the packet as a single prompt via `codex exec` (non-interactive, one-shot —
not a session handoff). Append this instruction to the packet verbatim:

> You are a second interviewer running a relentless design-grilling session with this founder.
> You have the state above. Do NOT summarise it back. Produce:
> 1. The ONE question you would ask next — the highest-consequence unresolved decision — stated
>    in full, with your recommended answer and why.
> 2. Two runner-up questions you considered, one line each, with a one-line reason they lost.
> 3. Any question you believe the interview SHOULD have already asked but appears not to have —
>    if none, say none.
> Be concrete and opinionated. Do not hedge into "it depends" without saying what it depends on
> and how to resolve it.

## Step 3: Report back and compare

Only after Codex replies, reveal both threads side by side:

- **Codex's next question + recommendation, verbatim.**
- **Your own pending question + recommendation** (now un-withheld).
- **The comparison, specifically:** same branch of the design tree or different? If different,
  what does Codex's choice imply your framing missed or over-weighted? If the same branch but
  differently framed, what does the framing difference change about the answer?
- Codex's "should have already asked" items, and your honest assessment of each (gap / already
  covered / irrelevant).

Then let the user pick which question the interview resumes with — theirs to choose, not yours.
Resume the interview from that question, incorporating whatever the user decides.
