# Using product-loop

product-loop takes a problem, or a rough idea for an app, startup or product, to a build plan that real target users have tested, that was researched against today's rivals and technology, that Codex approved byte for byte, and that a builder with no context can build from. It runs in **Claude Code**. Claude leads; Codex, a fresh headless Claude and (once its sign-in works) Gemini act as outside judges. For technical work whose demand nobody doubts, use `/claudex-loop` instead.

## Start in a project folder

In Terminal, or Cursor's integrated terminal, change into the folder where the run should live, and start Claude Code:

```bash
cd /absolute/path/to/your/project
claude
```

Then type the commands below **inside Claude Code**, not in the shell. Each run gets its own folder, `./product-loop/<slug>/`, and its state lives in `./product-loop/<slug>/STATE.md`.

## Example commands

```text
/product-loop Student renters lose deposit money to disputed cleaning deductions. I want something renters would pay for.
/product-loop mode=lite I have an idea: a phone checklist that timestamps move-out photos for renters.
/product-loop until=demand entry=idea A shared grocery list that splits the bill by item for flatmates.
/product-loop field=solo confidential=yes My idea: <one sentence>. Check it against what exists, then test demand.
/product-loop resume
/product-loop status
/product-loop rerun=competitors
/product-loop skip=spike reason="the only budget is already measured"
/product-loop import=~/notes/interviews.md as=evidence.md
```

- `mode=full` or `mode=lite` sets the size of every step. Claude recommends one at kickoff from a five-point stakes test; you decide.
- `until=demand` stops after the demand test: a validate-first run.
- `field=solo` checks your one idea against existing products and papers instead of generating challengers.
- `confidential=yes` keeps your idea's wording out of every search, and asks before any idea or plan text goes to OpenAI or Google.

## Where you are asked something

Five mandatory points, which only your own words can close:

1. **Kickoff** (step 0): one batch about the problem, the stage, the constraints, consent, the mode and the builder.
2. **The pick** (step 3): you rerank the shortlist and choose the idea to test.
3. **The demand verdict** (step 4): GO, NARROW, PIVOT, KILL or DEFER, after you see the test result.
4. **Sign-off** (step 7k) of the exact PLAN.md the review approved.
5. **Hand-off** (step 8): which builder and which repository.

Optional points: approving the test's pre-registration; the forcing questions; the interview's load-bearing questions; the scene for the magic moment; the interface; the selection weights; a bake-off lab split; the senior review's open questions; and the builder's open questions. A later gate never accepts your kickoff answer as its own: it needs your answer to its question.

## Your part in the demand test

Claude drafts the screener, the concept cards and the outreach messages, and writes the pre-registration. You approve the pre-registration, send the messages to about 15 people in the target segment through at least two channels, collect their answers, and save them as `./product-loop/<slug>/raw/purchase-intent.csv` (the columns are in `references/purchase-intent.md`). Expect 2 to 4 hours of outreach over 3 to 10 days. While the test runs, the loop goes on with the competitor and state-of-the-art research. Claude never contacts a respondent, publishes a page or takes a payment.

## Cost and time

Estimates; nobody has timed a full run. Each gate line's `took=` records the real minutes.

| Step | Calls (full) | Agent time, full | Agent time, lite | Your time |
|---|---|---|---|---|
| 0 Kickoff | probes, one batch | 5 min | 5 min | 5–10 min |
| 1 Evidence | last30days, 2–3 researchers, verifier | 15–35 min | 8–15 min | 0–10 min |
| 2 Ideas | adhd: 8 Agent calls (16 at worst), more than 200,000 output tokens | 10–20 min | 4–8 min | 0 |
| 3 Tournament | 16 ideas: 112–152 agents, 36–58 Codex calls (about 0.5–0.8 M Codex tokens) | 30–90 min | about 10 ideas: 15–40 min; solo: 5–10 min | 10–20 min |
| 4 Demand | 2–3 fresh subagents, 1 council run, scoring | 30–60 min, then 3–10 days in the field | 20–40 min, then the test | 45–90 min, plus 2–4 h of outreach |
| 5 Competitors | 3 wave agents, 3 teardowns (2–6 min of script each), verifier | 25–60 min | 10–25 min | 5 min |
| 6 State of the art | 2–4 researchers, verifier (NotebookLM adds 15–30 min) | 20–60 min | 5–20 min | 5 min |
| 7a Interview | main session | 30–90 min | 20–40 min | 20–60 min |
| 7b Experience | last-20-percent | 15–30 min | 10–20 min | 10–15 min |
| 7c Interface | 3–4 subagents | 10–25 min | skipped unless triggered | 5–10 min |
| 7d Selection | 1 researcher per layer (2–5) | 20–60 min | 10–25 min | 5–10 min |
| 7e Bake-off | 1 council run (2 drafts), 2 or 4 judge verdicts, 1 checker | 25–60 min | skipped unless triggered | 0–15 min |
| 7f Plan v1 | main session | 10–20 min | 10–15 min | 0 |
| 7g Senior review | junior-to-senior | 20–50 min | 10–20 min | 5–10 min |
| 7h Spike | throwaway code and a measurement | 30–120 min | skipped unless triggered | 0–20 min |
| 7i Builder check | 1 subagent (+1 Codex once) | 10–30 min | 5–15 min | 5–15 min |
| 7j Final review | 2–5 Codex rounds at xhigh, about 5–25 min each | 20 min–2 h | at most 3 rounds: 15–75 min | 0 unless deadlock |
| 7k, 8 Sign-off, hand-off | gates, packet copy | 10–15 min | 10–15 min | 10 min |
| **Total** | about 3–6 M Claude tokens and 1–3 M Codex tokens | **about 6–11 h over 2–4 sessions, plus the test's days** | **about 2.5–5 h** | **about 3–5 h (lite 1.5–3 h), plus the test** |

No paid service is called. last30days may use hosted keys you already configured.

## Session breaks

A run spans sessions. Claude offers a fresh session after step 3, while the demand test is in the field, and after the builder check. To continue in a new session, from the same folder:

```text
/product-loop resume
```

Claude reads `STATE.md`, probes the tools again, runs `state.py status`, and continues at NEXT. `claude --continue` also works for the latest session.

## Hand-off

At step 8 Claude copies the build packet (PLAN.md, builder-check.md, PLAN-REVIEW-LOG.md, `golden/`, and `spike/` and CONTEXT.md when they exist) into the build repository and checks that its PLAN.md has the approved hash. Then:

- **codex-build:** Claude starts it for you with `SPEC_FILE=PLAN.md LOG_FILE=PLAN-REVIEW-LOG.md`. Its own builder check skips, because builder-check.md already names this exact PLAN.md.
- **cursor-build:** Claude starts it for you on `<repo>/PLAN.md` as a frozen, approved plan.
- **Tickets:** these skills only start when you type them. In the build repository, inside Claude Code:

```text
/setup-matt-pocock-skills
/to-tickets PLAN.md
/implement
```

`/setup-matt-pocock-skills` is needed once per repository, when no issue tracker is configured. The build is done only when last-20-percent's walk delivers the magic moment.

## Troubleshooting

- **The Gemini seat reports UNAVAILABLE.** The seat needs `GEMINI_API_KEY`, your own key from Google AI Studio, in the environment; `~/.claude/skills/blind-council/references/setup.md` has the details. Until then, product-loop uses crossed Codex and Claude judges and lists `gemini:cross` in the PLAN.md banner.
- **OpenAlex shows no tools.** It needs sign-in: type `/mcp` in Claude Code and authorize OpenAlex. Until then, citations are checked by opening each page.
- **last30days returns little.** Ask Claude to run last30days's doctor health check, which names broken or missing sources; step 1's researchers carry the load meanwhile.
- **state.py refuses a record.** Each refusal names what is missing; the rules are in `references/state-format.md`.

## Does it earn its cost?

The report behind this skill proposes one check. Take three real product briefs. Run each through plain Claude, through `/adhd` alone, and through `/product-loop`. Have raters who do not know which output came from where score the results, and show each version's top pick to about 15 target users for a purchase-intent score. Keep the extra steps only if they win on both measures.
