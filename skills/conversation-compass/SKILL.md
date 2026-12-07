---
name: conversation-compass
description: Reorient a long, tangled, or hard-to-follow conversation with a plain-language recap, a compact timeline of key events and decisions, the current state, and concrete next actions. Use when the user says they are lost, asks where things stand or what happens next, when several threads, decisions, assumptions, or blockers have accumulated, or before a context reset or handoff. Do not use for short exchanges or ordinary document summaries.
---

# Conversation Compass

Turn conversation history into an accurate orientation aid. Help the user understand the situation and continue moving; do not merely compress the transcript.

## Decide When to Use It

Use the skill when the user explicitly asks for a recap, checkpoint, handoff, timeline, current status, or next steps, including phrases such as "I'm lost," "where are we?", "what happened?", or "what should happen next?"

Invoke it implicitly only when the conversation is clearly difficult to track, for example:

- several active threads or topic pivots have accumulated;
- decisions, assumptions, and unresolved questions are spread across many turns;
- completed work and planned work are becoming easy to confuse;
- a context reset, task handoff, or continuation in another session is approaching.

Do not interrupt a short or straightforward exchange. Do not repeat a compass when nothing material has changed. If the user is in the middle of making a decision, wait until an orientation aid would help rather than disrupt.

## Choose the Depth

Use **Quick Compass** by default for an in-session orientation or status request. Keep it compact enough to scan in under a minute.

Use **Full Checkpoint** when the user requests a handoff, wants to save the state, is approaching a context boundary, or needs enough detail for another person or agent to continue reliably.

## Build the Compass

1. Identify the user's current goal in plain language. If the goal changed, state the latest goal and note the pivot in the timeline.
2. Extract meaningful turning points only: requests, discoveries, decisions, reversals, completed work, blockers, and the current position. Do not summarize every message.
3. Separate verified outcomes from work that is merely proposed, attempted, or assumed.
4. Preserve uncertainty. Label assumptions, conflicts, and missing information instead of resolving them by invention.
5. Convert the remaining work into ordered actions:
   - **Do now:** the first executable action.
   - **Do next:** the following one to three actions or dependencies.
   - **Later:** useful but non-blocking work that can wait.
6. Name the owner or dependency when it is known. If progress requires the user's input, ask one concise blocking question after the compass.

Never invent timestamps. Use actual dates or times only when they appear in the conversation or tool evidence; otherwise use relative sequence such as "Earlier," "Then," and "Now."

## Quick Compass Format

Adapt the headings to the situation, but preserve these ideas:

```markdown
## In plain language
<What the conversation is trying to accomplish and what matters now.>

## Key timeline
- Earlier: <important starting point or request>
- Then: <turning points, discoveries, and decisions in order>
- Now: <current position>

## Current state
- Done: <verified completed outcomes>
- In progress: <active work>
- Waiting on: <dependencies, if any>

## What to do next
1. Do now: <first concrete action>
2. Do next: <subsequent action>
3. Later: <optional or deferred action>

## Blockers or decisions needed
<None, or the smallest set of unresolved items.>
```

Omit empty fields and combine sections when that makes the answer easier to scan. Prefer roughly three to seven timeline entries.

## Full Checkpoint Format

Include everything from Quick Compass, plus:

- the original goal and any later goal changes;
- a fuller chronological sequence of important attempts and results;
- decisions and the reasons behind them;
- assumptions that remain unverified;
- relevant files, links, commands, artifacts, identifiers, or locations needed to continue;
- clear acceptance criteria or a definition of done, when known.

The checkpoint must stand alone for a reader who has not seen the conversation. Still exclude chatter and low-value implementation detail.

## Boundaries

- Use only conversation history and available evidence. Do not claim a result was verified unless it was.
- Explain domain-specific language briefly when plain language is possible.
- Do not commit code, delete or move data, end the task, start a new task, or contact anyone as part of making a compass.
- Do not write a checkpoint to disk unless the user asks to save, export, archive, or place it in a named destination such as Obsidian.
- When saving is requested, create a standalone Markdown note using the Full Checkpoint format and report its exact location.
- If the next action is already clear and needs no user choice, finish with that action rather than an unnecessary question.
