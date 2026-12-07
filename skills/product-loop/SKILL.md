---
name: product-loop
description: Product loop that takes a problem or a rough idea for a new app, startup or product to a demand-tested, researched and cross-model-reviewed build plan, then hands it to the build skills. Use on /product-loop, to resume a ./product-loop/ run, when someone asks what to build for a problem, or wants to build a new product whose demand is unproven. Technical work with settled demand goes to claudex-loop; business documents alone go to startup-design.
---

# Product Loop — problem or idea to a demand-tested build plan

product-loop is the product sibling of claudex-loop. It takes a problem, or a rough idea for an app, startup or product, to a build plan that meets four conditions: real target users were asked whether they would buy it, under a decision rule written down before any answer arrived; it was researched against today's rivals and today's technology; a model from another lab approved the exact bytes that will be built; and a builder with no session context can build from it. Then it hands the plan to the build skills. claudex-loop stays the skill for technical plans whose demand nobody doubts. Four mechanisms carry the loop:

1. **Gate log.** Every step ends in one gate line in `STATE.md`. Only `scripts/state.py` writes gate lines: it runs the step's exit check before it records a pass, refuses a skip that has no reason, and refuses to close a mandatory gate without the user's words.
2. **Independent judges.** Whoever made a thing never judges it. Fresh verifiers check the research; fresh Claude and Codex judges rank the ideas; two labs draft architectures and a third judges them; Codex reviews the plan; a builder with no context reads the spec.
3. **Pre-registration.** The demand test and the spike are each written down and hashed before any data arrives. A later edit fails the step.
4. **Approved bytes.** The final approval is the sha256 of one exact PLAN.md. Hand-off refuses a copy with a different hash.

| Word | Meaning |
|---|---|
| run | one idea's folder, `./product-loop/<slug>/` under the current folder; `<run>` is its absolute path |
| `state.py` | `python3 -I ~/.claude/skills/product-loop/scripts/state.py`, the only writer of the gate log |
| gate | one recorded step outcome in STATE.md's gate log |
| mandatory gate | a gate that only the user's own words can close: steps 0, 3, 4, 7k and 8 |
| pick | the idea chosen at step 3; the runners-up are the next 1 or 2 |
| U01 | the user's own idea. Steps 1 and 2 never see it. From step 3 on, judges compare it with the other ideas without knowing who wrote it |
| stale | a final step whose inputs changed after it was recorded; state.py computes this and never writes it |
| prereg | a file written and hashed before any data arrives |
| degraded | a step that ran on a fallback because a tool was missing; the PLAN.md banner lists every degraded step |
| [LB] | load-bearing: a budget or choice that decides a selection or the magic moment |
| approved hash | the sha256 of the PLAN.md the final review approved |
| build packet | the files copied into the build repository at hand-off |
| fresh subagent | an Agent-tool subagent (`model: "opus"`) that receives only its brief, writes one file, and returns at most 150 words plus that file's path |

## Route first

Use this only when the skill fired without being typed.

| The person wants | Skill |
|---|---|
| A buildable plan for a new product, app or startup, from a problem or an idea, with demand still unproven | product-loop |
| A plan for technical work whose demand is settled: a feature in an existing product, a refactor, a migration, an internal tool | claudex-loop |
| Business documents only: lean canvas, positioning, financials, brand, go-to-market, market size | startup-design |
| Only ideas | adhd |
| A ranking of ideas they already have | idea-tournament |
| One competitor's stack | tech-teardown |
| A Codex review of a plan that already exists | codex-review |

**Pre-flight.** Run it only when the invocation contains none of `/product-loop`, `run=` or `resume`. The first test that fails routes the request elsewhere, with one line saying where and why.

1. **Product test.** Is a demand question open: who wants it, would they pay or switch, which idea? If not, invoke claudex-loop.
2. **Deliverable test.** Does the person want a build plan? Business documents only go to startup-design.
3. **Scope test.** Only ideas go to adhd. Only a ranking goes to idea-tournament. One rival's stack goes to tech-teardown.
4. **Size test.** A change to a few files, or a personal tool built in a day, gets plain plan mode or claudex-loop. Continue in lite mode only if the person insists.

## Host

When Codex or Cursor loads this skill through the skill links, write the kickoff brief (the problem, the idea and the constraints), then tell the user to run `/product-loop` inside `claude`. The host never plays Claude's role, and never presents a same-model review as a cross-model one.

## Arguments and commands

Step ids accept a number or the alias in the Steps table, such as `demand` for 4. state.py takes ids only, so map an alias to its id before any state.py call.

| Argument or command | Effect |
|---|---|
| `/product-loop <problem or idea>` | New run at step 0 |
| `resume`, `run=<dir>` | Continue at NEXT |
| `status` | Print the steps table and NEXT; run nothing |
| `mode=full\|lite` | Size of every step (Modes). "go lite from here" or "go full from here" rewrites the Mode line and adds a Decisions line; going full reopens lite skips |
| `research=light\|standard\|deep` | Research depth for steps 1, 5, 6 and 7d (their step files) |
| `entry=problem\|idea` | With `idea`, the problem behind the idea goes in the Brief and the idea in the withheld Idea slot |
| `field=open\|solo` | With an idea: `open` (default) generates challengers and judges U01 against them; `solo` checks U01 alone against prior art |
| `stage=pre-product\|users\|paying` | Selects the deciding forcing questions; at `paying`, observed behaviour can replace stated intent |
| `until=<id>` | Stop after a step. `until=demand` is a validate-first run |
| `rerun=<id>` | Archive the step's outputs to `.history/<id>-<YYYYMMDD-HHMM>/`, record it `running`, run it; later steps go stale |
| `skip=<id> reason="..."` | Record `skipped` with the reason. Steps 2, 4 and 7i also need the user's words; a skipped 7i moves the builder check into 7j. Steps 0, 1, 3 and 7j cannot be skipped: a thin step 1 is waived, and 7j closes as USER-OVERRIDE or DEGRADED-REVIEW, in the user's words |
| `import=<path> as=<contract file>` | Copy a file in, then record its step passed with the note "imported from <path>" once its exit check passes |
| `pivot`, `kill` | Step 4 verdicts (`references/steps/4-demand.md`) |
| `confidential=yes` | Searches use the problem's wording, never the idea's. Every send of idea or plan text to another lab needs a yes |
| `builder=codex-build\|cursor-build\|claude\|ask` | Builder preference for step 8 |
| `confirm=gates\|each` | `gates` (default): no pause between steps; a checkpoint that asks the user something still ends the turn. `each`: also stop after every step |
| `rounds=<n>` | Maximum number of rounds in the step 7j review loop |

## The loop

1. **Find the run.** `run=` wins. With `resume`, list runs with `find ./product-loop -maxdepth 2 -name STATE.md`. With several, show each slug with its Next line and ask which one. With none, start at step 0.
2. **Probe the tools** at every start and every resume (`references/tools.md`), and rewrite the Tools line.
3. **Read the state.** Run `state.py status <run>`. Take NEXT, stale steps and waiting steps from its output, never from memory.
4. **Apply a command** if the user gave one: rerun, skip, import, mode switch, pivot or kill (`references/state-format.md`).
5. **Run NEXT.** Open its step file (`status` prints the path beside NEXT); print the file's one-line cost; record the step running (`state.py record <run> --step <id> --status running --by claude --note "started"`; step 0 records nothing until its `init` has created STATE.md); follow the file to its Done-when line; ask its checkpoint question, if it has one; record the gate. Then run the new NEXT. With `confirm=each`, stop after every step. A `waiting` step continues when the user brings what it waits for, such as the test results: reopen its file where it stopped.
6. **Keep context small.** Carry forward only each step's gate line and a summary of at most five lines. Re-read everything else from the run folder.
7. **Stop cleanly** when NEXT is `done` or `closed`, when it is a waiting step, or when it passes `until=`. Print the steps table, the files this session wrote, and the resume line `/product-loop resume run=<run>`. Offer a fresh session at three points: after step 3; when step 4 is waiting and steps 5 and 6 are done; and after step 7i.

Done when NEXT is `done` or `closed`, or the run stopped at a waiting step or at `until=`, with the resume line printed.

## Steps

Every step file lives in `references/steps/`; `state.py explain <id>` names it and prints the step's exit check and thresholds.

| Id | Alias | Step | Runner | Writes | Gate |
|---|---|---|---|---|---|
| 0 | kickoff | Kickoff | product-loop; `state.py init` | STATE.md | **mandatory** |
| 1 | evidence | Problem evidence | last30days; 1 to 3 evidence researchers; fresh verifier | evidence.md, `raw/evidence-*` | machine check; a thin result is waived only in the user's words |
| 2 | ideas | Ideas | adhd with `run=`, then U01 | ideas.json, ideas.md | machine check; skipped in the user's words for `field=solo` |
| 3 | tournament | Prior art, tournament, rerank | idea-tournament with `run=`; the solo collision check for exactly one idea | prior-art.json/.md, tournament.md, shortlist.md | **mandatory** (pick) |
| 4 | demand | Demand gate | product-loop; strategy-red-team and pre-mortem in fresh subagents; model-council; the user's 15-person test | demand.md, `raw/prereg.md`, `raw/purchase-intent.csv` | **mandatory** (verdict); `waiting` allowed; a skip in the user's words leaves the plan UNTESTED |
| 5 | competitors | Competitors | startup-design's wave-2 briefs, read in place; tech-teardown with `run=`; fresh verifier | competitor-landscape.md, `competitors/` | optional |
| 6 | sota | State of the art | technical and academic researchers; fresh verifier | sota.md | optional |
| 7a | interview | Interview | claudex-loop's Phase 1 method, read in place | `work/decision-map.md`, PLAN.md skeleton | the user's answers |
| 7b | experience | Experience | last-20-percent in plan mode | PLAN §3, `golden/` | scene pick |
| 7c | interface | Core interface | codebase-design's Design It Twice | PLAN §7 interface; log section | the user confirms |
| 7d | selection | Technology selection | selection method; technical researchers | `work/selection/<layer>.md`, PLAN §5, §6 | the user confirms the weights |
| 7e | bakeoff | Bake-off | model-council drafts (codex and claude seats), blind.py, judge seats | `work/bakeoff/`, log | the user decides a lab split |
| 7f | plan | Plan v1 | product-loop and the template | PLAN.md | machine check |
| 7g | senior | Senior review | junior-to-senior, isolated | PLAN.md v2, log | open product questions |
| 7h | spike | Spike | prototype, or a measurement spike | `spike/`, PLAN §9, §5 | — |
| 7i | builder-check | Lint and builder check | `state.py lint-plan`; fresh reader(s) | builder-check.md, PLAN §16 | questions only the user can answer; skipping needs the user's words |
| 7j | review | Final review | product-loop's own Codex loop (`codex_round.sh`) | PLAN-REVIEW-LOG.md, approved hash | machine check; a deadlock or a degraded review needs the user's words |
| 7k | signoff | Sign-off | the user | — | **mandatory** |
| 8 | handoff | Hand-off | codex-build or cursor-build (started by product-loop); `/to-tickets`, `/implement` (typed by the user) | build packet in the repository | **mandatory** |

**Order, enforced by state.py.** Steps 1, 2 and 3 each need the step before. Steps 4, 5 and 6 each need step 3. Step 7a needs step 4 final with GO, NARROW or DEFER, plus steps 5 and 6 final. Each later sub-step needs the one before it. While step 4 waits for the test, NEXT moves to 5, then to 6, then to `waiting`.

## Gates

state.py enforces the gate rules; the full list, staleness, and the re-run, skip, import, pivot and kill procedures are in `references/state-format.md`. Each refusal exits with code 1 and prints one line per missing item: fix that item and run the command again.

At a mandatory gate, ask the gate's question and end your turn. Record as the quote only the words the user sends after that question.

Never optional: STATE.md and state.py (without python3, stop); step 0; step 1 at lite size at least, with a thin result waived only in the user's words; step 3, at least as the solo collision check, ending in the user's pick; the demand gate, skipped or deferred only in the user's words; the 7i builder check, skipped only in the user's words, which moves it into 7j; a 7j final review from another lab, or one labelled DEGRADED-REVIEW or USER-OVERRIDE in the user's words; the 7k sign-off; and the hash check at step 8.

## Modes

Recommend a mode at kickoff; the user decides. Recommend **full** when any one of these holds; otherwise recommend **lite**:

1. Release 1 needs more than about six weeks of work, or a team builds it.
2. Money moves through the product, or it holds health, financial, children's or other regulated data.
3. One choice is hard to reverse: a two-sided marketplace, a data or sync model that others build on, or a public API.
4. Six or more direct rivals are already known.
5. The core capability is research-grade.

Lite keeps every gate and every step; it shrinks sizes, and a named trigger restores a skipped sub-step. When a trigger fires, offer the sub-step in one line with its cost, and record the answer as a Decisions line.

| Step | Full | Lite | In lite, restored when |
|---|---|---|---|
| 1 | last30days, 2 to 3 researchers, verifier | last30days `--quick` or 1 researcher, verifier | never smaller |
| 2 | adhd 5 frames × 6 ideas | adhd 3 frames × 3 ideas | — |
| 3 | idea-tournament defaults; "keep 16" at its cost gate | `top=3 codex_every=0` | — |
| 4 | forcing questions, gaps, red team, pre-mortem, outside read, test | forcing questions, gaps, red team, test | pre-mortem: the red team found no cheap test for a top kill assumption. The test never shrinks |
| 5 | B1 to B3, 3 teardowns, verifier | B1 plus merged B2/B3, 1 teardown, verifier | a rival's architecture is its differentiator, or its stack would change a selection: one more teardown |
| 6 | technical pack, plus the academic pack (or `N/A: <reason>`), verifier | technical pack, verifier | a capability depends on a research-grade technique: academic pack, at most 10 papers |
| 7a | every load-bearing question; escape hatch offered past 8 | the ledger plus at most 5 load-bearing questions, then the escape hatch | — |
| 7b | scene, finish list, golden artifacts | scene, finish list, 1 golden artifact | — |
| 7c | on; skipped with a note only when the constraints dictate the interface | skipped | the product exposes an SDK, API or plugin surface, or one module carries the magic moment |
| 7d | every load-bearing layer, 3 to 5 finalists | at most 2 layers, 3 finalists | — |
| 7e | on | skipped | two finalists within 10% weighted score; a fragile layer; the red team ranks architecture as the top risk; sota.md finds no reference architecture; or the user asks |
| 7g | whole plan | sections 5 to 7 only | — |
| 7h | on | skipped (§9 of PLAN.md reads `SKIPPED: <reason>`) | an [LB] budget that decides a selection is still estimated, or the magic moment depends on an unverified capability |
| 7i | Claude reader, plus a Codex reader when the builder is codex-build | Claude reader | — |
| 7j | at most 5 rounds | at most 3 rounds | — |

## Rules

1. Read every step's inputs from the run folder.
2. state.py is the only writer of the gate log. Edit the Brief, Mode, Consent, Tools, Constraints and Decisions parts of STATE.md with the Edit tool.
3. Give each research, judging or checking subagent only its brief. In steps 1 and 2 the brief carries the problem: never the user's idea, never rival features.
4. Pass `model: "opus"` on every Agent call. Each research, judging or checking subagent writes one file and returns at most 150 words plus that file's path. A builder-check reader changes nothing and replies with its questions.
5. Run Codex read-only in every call product-loop makes; `codex_round.sh` enforces codex-review's read-only flags and idea-tournament's isolation flags (exec-policy rules, plugins, apps, image generation, hooks, the notify command, every MCP server and the skills list off; core environment variables only). Codex gets write access only inside codex-build, after hand-off.
6. Start council runs and Codex rounds from the main session with `run_in_background: true`. When one finishes, the first line of your next message is a plain banner, such as `CODEX FINISHED — round 2 (REVISE) — reading the verdict now`.
7. Keep secrets and paid lookups out of the run: redact keys and customer data before any other lab sees text; BuiltWith, Wappalyzer, Crunchbase, Apify actors and paid APIs stay out; the user runs any command that needs a key.
8. Claude drafts outreach; the user sends it. Claude never contacts a respondent.
9. Read and invoke sibling skills; leave their files unchanged.
10. A cheap kill is a success.

## Files

| Path in `<run>` | Written by | Step |
|---|---|---|
| `STATE.md` | state.py (gate log, Steps, Next, Pick, Degradations); Claude (Brief, Mode, Consent, Tools, Constraints, Decisions) | 0 on |
| `evidence.md` | product-loop | 1 |
| `ideas.json`, `ideas.md` | adhd, plus U01 appended by product-loop (or the solo collision check) | 2 or 3 |
| `prior-art.json`, `prior-art.md`, `tournament.md`, `shortlist.md` | idea-tournament (or the solo collision check) | 3 |
| `demand.md` | product-loop | 4 |
| `competitors/teardown-<domain>.md`, `competitors/raw/` | tech-teardown and the wave-2 agents | 5 |
| `competitor-landscape.md` | product-loop | 5 |
| `sota.md` | product-loop | 6 |
| `PLAN.md`, `PLAN-REVIEW-LOG.md` | product-loop, from 7a on | 7 |
| `builder-check.md` | product-loop, next to PLAN.md | 7i, 7j |
| `CONTEXT.md` | the interview's docs-aware mode (optional) | 7a |
| `golden/` | hand-made golden artifacts | 7b |
| `spike/` | `prereg.md`, throwaway code, `RESULTS.md` | 7h |
| `work/` | `decision-map.md`, `interface.md`, `selection/<layer>.md`, `plan-v1.md`, `senior-review.md`, `bakeoff/` | 7 |
| `raw/` | research, verifier, red-team, pre-mortem, council and test files | 1 to 6 |
| `.codex/` | `thread.txt` and each round's prompt, verdict, events and stderr | 7i, 7j |
| `.tournament/` | idea-tournament's audit trail | 3 |
| `.history/` | archives from re-runs and pivots; approved and builder-checked PLAN.md snapshots | any |

Templates for every file product-loop writes are in `references/templates/`; their headings are the ones state.py checks. Usage for the human is in `USAGE.md`.

## Sources

Each method is rewritten in our own words.

- Research packs, the firewall, freshness windows and the selection method: adapted from BMAD-METHOD's bmad-deep-recon (MIT) — https://github.com/bmad-code-org/BMAD-METHOD/tree/main/skills/bmad-deep-recon
- AD-n with Binds, Prevents and Rule: adapted from BMAD's architecture spine template (MIT) — https://github.com/bmad-code-org/BMAD-METHOD/blob/main/skills/bmad-architecture/assets/spine-template.md
- The bake-off: adapted from Compound Engineering's ce-bakeoff and its judging guide — https://github.com/EveryInc/compound-engineering-plugin/blob/HEAD/skills/ce-bakeoff/SKILL.md
- The demand gaps: adapted from Compound Engineering's product pressure test — https://github.com/EveryInc/compound-engineering-plugin/blob/HEAD/skills/ce-brainstorm/references/product-pressure-test.md
- The forcing questions: inspired by gstack's office-hours startup diagnostic, with no text copied — https://github.com/garrytan/gstack/blob/HEAD/office-hours/sections/phase-2a-startup-diagnostic.md
- Budgets, NEEDS CLARIFICATION and complexity tracking: adapted from GitHub Spec Kit's plan template (MIT) — https://github.com/github/spec-kit/blob/main/templates/plan-template.md
- The builder check: Superpowers, through codex-build's adapted brief (MIT) — https://github.com/obra/superpowers/blob/HEAD/skills/brainstorming/builder-check-prompt.md
- strategy-red-team and pre-mortem: Pawel Huryn's PM Skills, used as installed; the inline fallbacks restate the method — https://github.com/phuryn/pm-skills
- Verbalized sampling and persona frames: inside adhd — https://github.com/CHATS-lab/verbalized-sampling
- The 15-person purchase-intent measure: Kornish and Ulrich, via Girotra et al. — https://mackinstitute.wharton.upenn.edu/wp-content/uploads/2023/08/LLM-Ideas-Working-Paper.pdf
- Process sizing and gates on disk: Fontoura — https://felipefontoura.com/articles/spec-driven-development-tools-compared/
