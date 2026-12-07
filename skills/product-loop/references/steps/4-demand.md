# Step 4 — Demand gate

_Read when 4 runs, runs again, or is imported._

**Goal.** A verdict on the pick from real target users, under a decision rule written down and hashed before any answer arrived: GO, NARROW, PIVOT, KILL or DEFER. `demand.md` holds the case.

**Runner and fallback.** product-loop writes `demand.md`. strategy-red-team and pre-mortem run in fresh subagents; without them, the same subagents use the inline methods below (`degraded=redteam:inline`). blind-council gives the outside read. The user runs the 15-person test.

**Order of work.** Forcing questions, demand gaps, red team, pre-mortem, outside read, test design and pre-registration, waiting (steps 5 and 6 run meanwhile), scoring, verdict.

## 1. Forcing questions

Written in our own words, inspired by gstack's office-hours startup diagnostic, with no text copied: https://github.com/garrytan/gstack/blob/HEAD/office-hours/sections/phase-2a-startup-diagnostic.md

| # | Question | Deciding at stage |
|---|---|---|
| Q1 | Who, by name or role, has this problem today and has already spent money, hours or reputation on it? What exactly did they do? | pre-product |
| Q2 | What do they use instead, what does it cost them each month in money and time, and why have they not switched? | pre-product, users |
| Q3 | Which narrow group feels it worst, small enough that you could list twenty of them? What makes it worse for them? | pre-product |
| Q4 | What is the smallest thing one of them would pay for this month, and what will you leave out to ship it? | users, paying |
| Q5 | What have you seen a real user do, not say, that surprised you or changed the plan? | users, paying |
| Q6 | Why will this matter more in three years rather than less? Which trend carries it, and which platform move could erase it? | paying |

How to ask:
- Ask the three deciding questions for the Stage one at a time, ending your turn after each.
- Show your draft answer from the evidence first, for the user to correct.
- Push back once when an answer names a category instead of a person, or a statement instead of an action.
- Give no praise. Restate each answer in the user's words.
- Tag every answer with one of the tags state.py checks: `[Evidence: <link>]` when a link or a record backs it; `[User-reported]` for the user's own report; `[Unknown]` for belief only, or "I don't know".
- The other three questions get your evidence-backed draft, or the answer "not asked at this stage", tagged `[Unknown]`.
- A deciding question tagged `[Unknown]` blocks GO until the test, or new evidence, settles it.

## 2. Demand gaps

Adapted in our own words from Compound Engineering's product pressure test: https://github.com/EveryInc/compound-engineering-plugin/blob/HEAD/skills/ce-brainstorm/references/product-pressure-test.md

| Gap | Question |
|---|---|
| Evidence | What have would-be users already done: searched, paid, built, complained in public? |
| Specificity | Who, and when, precisely enough to recruit 15 of them this week? |
| Counterfactual | What does today's workaround cost, and what does switching cost? |
| Attachment | What is the smallest version that still delivers the value, and which parts of the idea are kept without evidence? |
| Durability | What could erase the need within 2 to 3 years: a platform adding it for free, cheaper AI, a new rule? |
| Failure world | What would have to be true for this to fail, even if it is built well? |

Give each gap a status, `closed`, `partly closed` or `open`, with links. An open gap becomes a red-team claim or a question in the pre-registration.

## 3. Red team

1. Write `raw/demand-brief.md`: the pick's card, the forcing answers, the gaps, and the evidence summary.
2. A fresh subagent reads `~/.claude/skills/strategy-red-team/SKILL.md` when it exists and applies it to `raw/demand-brief.md` as the plan under review. Without the skill, it uses this inline method:
   - list the load-bearing claims;
   - steelman each claim, then attack the steelman;
   - write each failure as "fails if ...";
   - rank the failures by impact × likelihood × cheapness to test;
   - for each, give the evidence to get this week, a kill criterion and the cheapest test;
   - say what holds up.
3. It saves the result as `raw/redteam.md`. Copy the top 3 to 5 failures into `## Kill assumptions` (`| Claim | Kill criterion | Cheapest test |`).

## 4. Pre-mortem

It runs in full mode. In lite it runs only when its trigger fires: the red team found no cheap test for a top kill assumption.

1. A fresh subagent reads `~/.claude/skills/pre-mortem/SKILL.md` when it exists and applies it to `raw/demand-brief.md`, saving the result as `raw/premortem.md` (if the skill also wrote a `PreMortem-*.md` file, move it there). Without the skill, the inline method: assume the product failed 14 days after launch; sort the risks into Tigers (real problems), Paper Tigers (overblown worries) and Elephants (unspoken worries); mark each Tiger launch-blocking, fast-follow or track; give each launch-blocking Tiger an action plan.
2. Summarize it under `## Pre-mortem`. When it does not run, write `skipped: <reason>` there.

## 5. Outside read

It runs in full mode when the Consent line allows cross-lab CLIs. In lite, offer it once.

1. Write `raw/outside-read-question.md`, blinded as blind-council's SKILL.md describes: the evidence summary and the pick's concept card with its price, and nothing that says who wrote them or that several models will read them. It asks for the single premise most likely to be false, the observation this week that would settle it, and the cheapest 48-hour test.
2. Write your own answers, one conclusion per line, to `raw/outside-read-own.md` before any seat runs.
3. Start it in the background from the main session:

   ```bash
   ~/.claude/skills/blind-council/scripts/council.sh --mode independent --seats codex,claude \
     --question <run>/raw/outside-read-question.md --outdir <run>/raw/outside-read
   ```

   Add `gemini` to `--seats` unless this session already saw `b.status`, the gemini seat's status file, report UNAVAILABLE or FAILED: a seat that cannot run fails fast and the others still answer. Write the gemini seat's status on the Tools line. A repeat run needs a new, empty outdir.
   If the script exits with code 3, its blinding check found a word that could show who wrote the question or that other reviewers exist, and nothing was sent. Reword the line it names. A word that is content, such as a product's name or a quoted customer sentence, stays with `--lint-allow <word>`.
4. Read each seat's status and answer: `a.status` and `a.md` for codex, `b.*` for gemini, `c.*` for claude. Build blind-council's agreement matrix with your conclusions as the rows, and put it under `## Outside read`. Weigh the claude seat least: it shares the author's lab.
5. When the outside read does not run, write `skipped: <reason>` under `## Outside read`.

## 6. Test design

1. Follow `references/purchase-intent.md`.
2. Draft the screener, the concept cards (the pick and its controls) and the outreach messages.
3. Write `raw/prereg.md` from `references/templates/prereg.md`, with the screener and every card pasted in verbatim, so the wording and the prices being tested sit inside the hash.
4. Show the user the prereg text and the outreach drafts, and ask for approval. This is a checkpoint; end your turn.
5. Run `state.py prereg <run>`. It prints `prereg=raw/prereg.md#<h12> at=...`.
6. Record step 4 `waiting` with that `prereg=` value (below). From now on the file is frozen: an edit fails the exit check.

## 7. While the test runs

The user sends the outreach and collects the answers; never contact a respondent. NEXT moves to step 5, then step 6. At the stop date, or when the user returns with results, continue here.

## 8. Scoring

1. The user saves `raw/purchase-intent.csv` (columns in `references/purchase-intent.md`).
2. Run `python3 -I ~/.claude/skills/product-loop/scripts/score_intent.py <run>`. Exit 1 lists malformed rows: have the user fix them, then run it again.
3. Paste its tables and its precision line under `## Purchase-intent test`.
4. Re-tag the deciding answers the test settled, citing respondent ids.

## 9. Verdict

1. Write the `DEMAND VERDICT:` line.
2. Show the result of the pre-registered rule: score_intent.py's RULE line, or your reading of an edited rule.
3. Ask the user for the verdict and end your turn. The user decides, in their own words.

| Verdict | Condition | Effect |
|---|---|---|
| GO | The pre-registered rule is met, and no deciding question is `[Unknown]` | 7a may start |
| NARROW | The rule is met only in a segment named in the prereg; demand.md's Decision section carries `Segment: <name>` | Narrow the Brief and the Constraints to that segment; 7a may start |
| PIVOT | A runner-up meets the bar while the pick misses it, or the respondents point elsewhere | Record step 3 again with the new pick; steps 4 to 8 go stale. Move `raw/prereg.md` and `raw/purchase-intent.csv` into `.history/` before the new test |
| KILL | The rule's kill line is met, and nothing else meets the bar | The run closes. A cheap kill is a success |
| DEFER | The user, in their own words, goes on before the results | 7a may start; the PLAN.md banner says UNTESTED; milestone M1 is the demand test |
| INCONCLUSIVE | Fewer than 12 qualified completes by the stop date, or anything the rule does not cover | Not final: extend once with the same prereg, or the user chooses DEFER, PIVOT or KILL |

At stage `paying`, behaviour can replace stated intent: at least 3 linked paying customers for the narrow wedge, as the prereg defines them, under `### Paying customers`.

## Done when

`state.py check <run> --exit 4` passes for the final record (`state.py explain 4`).

## Checkpoints

The prereg approval, and the verdict (mandatory). The verdict's quote is the user's answer to the verdict question.

## Record

```bash
# start
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 4 --status running --by claude --note "forcing questions"
# test pre-registered and in the field
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 4 --status waiting --by claude \
  --set prereg=raw/prereg.md#<h12> --note "in the field until <stop date>"
# INCONCLUSIVE, extended once with the same prereg
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 4 --status waiting --by claude \
  --set verdict=INCONCLUSIVE --note "extended to <date>"
# verdict
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 4 --status passed --by human \
  --quote "<the user's words>" --set verdict=<GO|NARROW|PIVOT|KILL|DEFER> --note "<rule result>" [--set degraded=redteam:inline]
# skipped in the user's words, such as for a personal tool: the plan's banner then reads "UNTESTED (skipped: <reason>)"
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 4 --status skipped --by human \
  --quote "<the user's words>" --note "<reason>"
```

**Cost:** full 30 to 60 min of agent time, then 3 to 10 days in the field. User time: 45 to 90 min, plus 2 to 4 h of outreach.
