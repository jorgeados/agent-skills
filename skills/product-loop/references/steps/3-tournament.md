# Step 3 — Prior art, tournament and rerank

_Read when 3 runs, runs again, or is imported._

**Goal.** Each idea checked against its nearest real products and papers, the field ranked by fresh judges, and the user's own pick: the idea the run tests from step 4 on, with 1 or 2 runners-up.

**Runner and fallback.**
- Two or more ideas: idea-tournament, through the Skill tool (path A).
- `Field: solo`: the collision check below on U01 alone (path B), `degraded=idea-tournament:solo`.
- idea-tournament present but no Workflow tool: its own documented fallback, `degraded=idea-tournament:inline`.
- idea-tournament missing: path B on each of the top 5 to 10 ideas by weighted score, plus U01; then the user picks (C). Also `degraded=idea-tournament:inline`.

**After a PIVOT verdict at step 4**, the field and its prior art stand: skip A and B, and go to C with the existing `shortlist.md`. The user picks the new idea; add the line `Human rerank after PIVOT, <YYYY-MM-DD>: <IDs in order>` under the table.

idea-tournament's run ends the turn, so the step's running record (SKILL.md, the loop) is what a resume finds.

## A. Two or more ideas

1. Invoke idea-tournament with args `run="<run>" <the problem from the Brief, without the Idea slot>`. In lite, add `top=3 codex_every=0`. Passing the problem keeps idea-tournament from reading it off STATE.md's Brief line, which also holds the user's idea; its judges must not learn which idea is the user's.
2. It reads STATE.md's `## Constraints` section and its `- Consent:` line, so pass neither again.
3. The mode the user chose at kickoff is the opt-in for its Workflow run. Its own cost gate still asks when the field holds more than 16 ideas. Recommend "keep 16" there: its cap takes every cluster's best idea first, and U01 sits alone in cluster `user`, so it is kept.
4. idea-tournament launches its Workflow run and ends the turn. When the task notification arrives, finish its steps 7 and 8. Its step 8 shows the shortlist, asks the user to rerank, and writes the Human rank column: that is this step's checkpoint, so do not ask again in C. On a resume, its `.tournament/<run_tag>/launch.md` holds the Run ID.
5. If its run stops early because fewer than 2 ideas survived its prior-art step, its two prior-art files still exist: write `tournament.md` holding `No bracket: <n> idea survived the prior-art step`, write `shortlist.md` as in B.5, and go to C.
6. If idea-tournament merged U01 into another idea, name the idea that absorbed it, and treat that idea as the user's idea in the rerank.

## B. The collision check, for one idea at a time

Run it for each idea to check: U01 in a solo field, or the top ideas when idea-tournament is missing. `<id>` is the idea being checked.

1. **Field.** In a solo field, write `ideas.json` holding U01 only: `frame` `user`; scores novelty 5, viability 5, fit 5, weighted 5.0; `cluster` `user`; `deepened` false; the basis from the user's reason (step 2's U01 recipe); and `ideas.md` with the same card. Otherwise keep `ideas.json` as it is.
2. **Searcher.** idea-tournament's `prompt` helper needs `args.json`, which its `args` command refuses for a field of one, so print the same searcher prompt straight from its pure block. Check the pointer first (`references/tools.md`, Pointer checks: the last line prints `4 true`).
   1. Write the problem statement, without the Idea slot, to `work/problem.txt`. Write the search tools present to `work/solo-tools.json`, keyed by idea-tournament's tool keys with the full tool names, such as `{"exa_search": "<full name ending web_search_exa>", "alphaxiv_search": "<full name ending discover_papers>", "hf_paper_search": "<full name ending hf_fs>", "openalex_search": "<full name ending search_works>"}`. Leave out a missing server.
   2. Print the prompt for `<id>` (the last argument is `yes` in confidential mode, else `no`):

      ```bash
      { sed -n '/PURE-BLOCK-START/,/PURE-BLOCK-END/p' ~/.claude/skills/idea-tournament/workflow/tournament.js
        printf '%s\n' 'var a = process.argv.slice(2), fs = require("fs");' \
          'var x = JSON.parse(fs.readFileSync(a[0], "utf8")).filter(function (i) { return i.id === a[4] })[0];' \
          'if (!x) { console.error("ERROR: " + a[4] + " is not in " + a[0]); process.exit(1) }' \
          'console.log(searchPrompt(ideaInfo(x), fs.readFileSync(a[1], "utf8"), JSON.parse(fs.readFileSync(a[2], "utf8")), resolveConfig({ confidential: a[3] === "yes" }).cfg))'
      } | node - "<run>/ideas.json" "<run>/work/problem.txt" "<run>/work/solo-tools.json" no <id> > "<run>/work/search-<id>-prompt.md"
      ```

   3. Append to the prompt file: `Write your answer as one JSON object with the fields products, papers, feasibility, demand_signals, searches and notes to <run>/work/search-<id>.json. Return at most 150 words and the path.`
   4. Give the prompt file's text to a fresh subagent. For several ideas, start them all at once.

   When the pointer check fails, write the searcher brief inline: the nearest 3 products and the nearest 3 papers, each with link, distance on the rubric (B.4 prints it) and a one-line difference; the key feasibility risk and the cheapest test; every query recorded; links only from pages opened in this session.
3. **Citation checker.** A fresh subagent gets the idea's title and pitch, the rubric, and the matches from `work/search-<id>.json`. It opens every link, drops any match that does not exist or does not do the claimed job, and rates each surviving match's distance from the page itself. It writes `work/check-<id>.json` and returns at most 150 words and the path.
4. **Novelty distance.** Apply idea-tournament's own rule. Print the rubric and the rule:

   `{ sed -n '/PURE-BLOCK-START/,/PURE-BLOCK-END/p' ~/.claude/skills/idea-tournament/workflow/tournament.js; printf '%s\n' 'console.log(NOVELTY_RUBRIC.join(String.fromCharCode(10))); console.log(NOVELTY_RULE)'; } | node`

5. **Files.** Write `prior-art.json` as an array with one item per checked idea, in idea-tournament's shape: `id`, `title`, `entered_tournament: true`, `products: [{name, url, distance, difference, check}]`, `papers: [{title, first_author, year, url, distance, difference, check}]`, `difference`, `novelty_distance`, `novelty_basis`, `feasibility: {key_risk, cheapest_test}`, `demand_signals: [{signal, url, check}]`, `source: "product-loop collision check"`. Write `prior-art.md` with the same facts and every query. Write `tournament.md` holding `No bracket: <field=solo, or idea-tournament missing>`, plus one line `**Not entered:** <id>` for each idea in `ideas.json` that was not checked. Write `shortlist.md` with one card per checked idea and this table, the Human rank cells empty:

   `| Rank | ID | Title | Novelty distance | Nearest match | Key risk | Cheapest test | Human rank |`

6. **Distance 0** means a user could use an existing product today instead. In a solo field, ask once, then record the answer as a Decisions line:
   - continue: a better-executed copy can still win;
   - open the field: change the Mode line to `Field: open`, run step 2, then run this step again;
   - stop.

## C. Rerank and pick

In path A, idea-tournament's step 8 already asked; take its answer and go to item 4.

1. Show the shortlist.
2. Ask the user to reorder it, drop ideas, or keep the order. End your turn and wait.
3. Write their order into the Human rank column (1 = build first; blank = dropped), and add under the table the line `Human rerank, <YYYY-MM-DD>: <IDs in order>`.
4. The pick is the idea ranked 1; the runners-up are ranks 2 and 3, or `none`. A pick from outside the shortlist needs its reason in the note, starting `outside the shortlist: ...`.

## Done when

`state.py check <run> --exit 3` passes (`state.py explain 3`).

## Checkpoint

Mandatory: the pick. Record the user's own words from the rerank, not the kickoff answer.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 3 --status passed --by human \
  --quote "<the user's words>" --set pick=<id> --set runners=<id,id|none> --note "rerank: <IDs in order>" \
  [--set degraded=idea-tournament:solo]
```

**Cost:** full, 16 ideas: 112 to 152 agents and 36 to 58 Codex calls (about 0.5 to 0.8 million Codex tokens; idea-tournament measured 13,991 tokens for one judgment at medium effort), 30 to 90 min, not yet timed. Lite, about 10 ideas with `codex_every=0`: 70 to 95 agents and 10 to 30 Codex calls, 15 to 40 min. Solo: 2 agents, 5 to 10 min. User time: 10 to 20 min.
