---
name: idea-tournament
description: Idea tournament that ranks several product or startup ideas after a prior-art check and returns a shortlist to rerank. Use on /idea-tournament, "rank these ideas", "which of these should I build", an adhd ideas.json from a product problem, or product-loop step 3. A single idea goes to startup-design; technical design, naming or architecture options go to adhd or claudex-loop.
---

# Idea Tournament

Turns a pile of ideas into a short ranked list, with the evidence for every place on it. Three moves do the work:

- **Prior-art check.** For each idea, a fresh searcher finds the nearest 3 existing products and the nearest 3 papers. A second fresh agent checks every citation and rates each match's distance again. The idea's **novelty distance** is how far it sits from its nearest real match, on an anchored 0 to 3 scale. It is never a model's feeling of novelty: in HindSight, LLM-judged novelty correlated −0.29 with later impact ([arXiv 2603.15164](https://arxiv.org/abs/2603.15164)).
- **Swiss tournament.** Ideas meet in pairs over ceil(log2 N) + 1 rounds, and each round pairs ideas on equal points. Every match is judged twice by **fresh judges**, once in each order (the **position swap**), and a third judge breaks a split. Codex judges the final round and every third match, so Claude, the family that wrote the ideas, is not the only judge.
- **Human rerank.** The user reorders the top K. In Si et al., a person picking from the AI's ideas raised the overall score from 4.85 to 5.34 ([ICLR 2025](https://arxiv.org/abs/2409.04109)).

The prior-art check and the tournament run as one Workflow script, `workflow/tournament.js`. This skill prepares its input, launches it, and writes the files it returns. Read [references/method.md](references/method.md) when the user asks how an idea was ranked or wants a rule changed: it gives the evidence behind each rule and the sources the method adapts. [references/workflow-args.md](references/workflow-args.md) defines every working file, field and setting the steps below name.

**Hosts.** The tournament needs Claude Code's Workflow tool. In Codex or Cursor, tell the user to start `/idea-tournament` from `claude` in a terminal, and stop. In Claude Code without the Workflow tool (a subagent, or a session that lacks it), say that the tournament cannot run there, and offer the reduced method in [references/fallback.md](references/fallback.md).

## Inputs

| Input | Meaning |
|---|---|
| `run=<dir>` | A run folder holding `ideas.json`, and optionally `evidence.md` and `STATE.md`. The output files land here. product-loop passes `./product-loop/<slug>/`. A path with spaces comes in double quotes. |
| `ideas=<path>` | An ideas file anywhere. When it is named `ideas.json`, its folder becomes the run folder; any other name, such as adhd's archived `ideas-v2.json`, goes into a new run folder (step 1). |
| A problem statement | There are no ideas yet. Step 3 runs adhd first. |
| A pasted list of ideas | Step 3 saves them as `ideas.json`. |
| `constraints="..."` | The user's constraints, one per line. `HARD:` marks one that must hold. |
| `rounds=`, `top=`, `codex=off`, `codex_every=`, `codex_effort=`, `confidential=yes` | Settings for `inputs.json`'s `config`: `rounds`, `top_k`, `codex`, `codex_every`, `codex_effort` and `confidential`. |

## The helper

The steps run small commands from the script's pure block, so the skill and the workflow share one copy of the logic. `helper <command> <arguments>` below stands for this whole command, with the arguments at the end:

```bash
{ sed -n '/PURE-BLOCK-START/,/PURE-BLOCK-END/p' ~/.claude/skills/idea-tournament/workflow/tournament.js; echo 'const r=cli(process.argv.slice(2),require("fs"));process.stdout.write(r.out);process.exitCode=r.code'; } | node - <command> <arguments>
```

Put every path argument in double quotes. `<run>` below means the run folder's absolute path from step 1, and `<tdir>` means `<run>/.tournament/<run_tag>`. A line starting `ERROR:` names what to fix.

## Steps

### 1. Set up the run folder

1. Pick the folder. `run=` wins. With `ideas=` naming an `ideas.json`, use that file's folder. With `ideas=` naming any other file, use a new folder `./idea-tournaments/<YYYY-MM-DD>-<slug>/` and copy the file there as `ideas.json`. For a problem statement, use `./adhd-runs/<YYYY-MM-DD>-<slug>/`, adhd's own default, so its files and the tournament's sit together. For a pasted list, use `./idea-tournaments/<YYYY-MM-DD>-<slug>/`. The slug is a 3 to 5 word kebab-case name of the problem.
2. Get its absolute path with `cd <dir> && pwd`. Below, `<run>` means this absolute path. A path containing a single quote breaks the Codex commands; ask the user to rename the folder.
3. Note `date +%F` as the date and `date +%Y%m%d-%H%M%S` as the run tag. Create `<tdir>`.

Done when the folder, its absolute path, the date, the run tag and `<tdir>` exist.

### 2. Check the problem evidence

The judges weigh problem evidence at 25%, so check it before the run.

1. With `<run>/evidence.md` present, find the best statement, with its source link, for each of four items: who suffers, how often, the current workaround, and the cost of the workaround. product-loop's evidence.md lists them under `## Four basics`; start there. An item with no linked statement is not covered.
2. Call the evidence **thin** when an item is not covered, or when all the links come from fewer than 3 different sites (one forum thread is one voice).
3. Write the **evidence summary** the judges read: at most 250 words of problem facts, each with its link. When evidence.md has a `## Summary for judges` section, use it. Leave rival products' features out; the prior-art check brings rivals back.
4. When the evidence is thin or absent, name the missing items to the user in one line. Then:
   - **Ideas already exist** (always so from product-loop step 3): continue.
   - **No ideas yet:** ask once whether to gather evidence first, with `last30days` for recent complaints or with product-loop step 1, or to go on without it, and wait for the answer. In HindSight, ideas generated after retrieving related papers scored 2.5 times higher on a later-publication measure (AI/ML research ideas; untested on apps).

Done when each of the four items is marked covered or not covered, with a source for each covered one, or `evidence.md` is recorded as absent; and any question this step asked has the user's answer.

### 3. Get the field

- **`ideas.json` exists:** use it.
- **Problem statement:** invoke `adhd` with the Skill tool and args `run="<run>" <problem statement>`. A call with `run=` counts as the opt-in for adhd's pre-flight gate. adhd reads `evidence.md` and saves `ideas.json` and `ideas.md`.
- **Pasted list:** write `ideas.json` with IDs `I01`, `I02` and so on, the user's title, a one-sentence pitch, `"frame": "user"`, `"basis": {"type": "argument", "text": "<the user's reason, or empty>", "links": []}`, `"cluster": ""` and `"deepened": false`. Leave scores out. The **seeds**, the starting order that decides round 1 pairings and the last tiebreak, follow adhd's weighted score when there is one, and the list order otherwise.

Done when this prints the idea count and `True`:

```bash
python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(len(d), all(x.get("id") and x.get("title") and x.get("pitch") for x in d))' "<run>/ideas.json"
```

### 4. Merge near-duplicates

1. Run `helper pairs "<run>"`. It lists the pairs whose titles and pitches share distinctive words.
2. Decide each listed pair, then scan each adhd cluster by eye for pairs the word overlap missed. Merge two ideas when a user would see them as one product: same target user, same job, same core mechanism. Two mechanisms for the same job stay two ideas.
3. Write `<tdir>/merges.json`: `[{"ids": ["I03", "I11"], "reason": "<the shared user, job and mechanism>"}]`, or `[]`.
4. Run `helper merge "<run>" <run_tag>`. It keeps the idea with the strongest basis (evidence, then prior-art, then argument, then none; the earlier ID on a tie), gives it the absorbed ideas' links and a `merged_from` list, and writes `field.json` and the merge records that tournament.md lists. `ideas.json` stays as adhd wrote it.

Done when every listed pair has a decision and the helper prints the field size.

### 5. Prepare and price the run

1. **Problem and constraints.** Take the problem from the user's request, else from the Brief in `<run>/ideas.md` (adhd) or the `- Brief:` line of `<run>/STATE.md` (product-loop), else ask once. Take the constraints from `constraints=`, else from the `## Constraints` section of `<run>/STATE.md`, else ask the user once: budget, team, time to a first version, platforms, markets, and anything off limits.
2. **Consent.** Inside product-loop, read STATE.md's `- Consent:` line. `cross-lab CLIs no` sets `config.codex` to false. `hosted search no` leaves `tools` empty. `confidential yes`, like `confidential=yes`, sets `config.confidential` to true: searchers keep each idea's own wording out of their queries, and the Codex judges need the user's yes (step 5.8).
3. **Search tools.** For each marker below, look for a tool whose name ends with `__<marker>` in the session's deferred-tool list. When that list is not shown, run ToolSearch with the marker itself as the query and max_results 10. Keep a tool only when its name ends with `__<marker>`: a query for a missing server returns other tools or none. Put the full name in `tools`, such as `mcp__exa__web_search_exa`. Tell the user which servers are missing; their searches fall back to WebSearch.

   | `tools` key | Marker: the end of the tool name |
   |---|---|
   | `exa_search` | `web_search_exa` |
   | `exa_advanced` | `web_search_advanced_exa` |
   | `alphaxiv_search` | `discover_papers`, or `full_text_papers_search` on older servers |
   | `hf_paper_search` | `hf_fs`: the Hugging Face server searches papers through it |
   | `openalex_search` | `search_works` |
   | `openalex_resolve` | `resolve_references` |

4. **Codex MCP servers.** They run outside Codex's read-only sandbox, so every Codex judge turns them off. List them:

   ```bash
   codex mcp list --json --disable plugins --disable apps 2>/dev/null | python3 -I -c 'import json,sys; print(json.dumps([s["name"] for s in json.load(sys.stdin) if isinstance(s,dict) and s.get("enabled") and s.get("name")]))'
   ```

   Put the printed list in `config.codex_mcp_off`. If it prints nothing, run blind-council's fallback, which prints the server names and nothing else; `~/.codex/config.toml` can hold tokens, so never print the file itself:

   ```bash
   sed -n 's/^\[mcp_servers\.\([^].]*\)\][[:space:]]*$/\1/p' ~/.codex/config.toml
   ```

   A name with characters other than letters, digits, `-` and `_` cannot be turned off: set `config.codex` to false and say why.
5. **inputs.json.** Write `<tdir>/inputs.json` with the date, title, problem, constraints, evidence summary, evidence check, tools and config, in the shape workflow-args.md shows.
6. **Codex smoke test.** Skip this step when `config.codex` is already false. Otherwise run `helper smoke "<run>" <run_tag> && bash "<tdir>/codex/smoke.sh"` with a Bash timeout of 300000. It runs, once and on a test prompt, the exact command each **relay** runs: the Claude agent that carries one Codex judgment, runs `codex exec`, and reports its output unchanged. Codex is in when it prints `exit=0` and a JSON object with an `overall` field. Otherwise set `config.codex` to false in inputs.json, and tell the user that every judge will be Claude, with the last lines of `<tdir>/codex/smoke.log` and any token or account detail removed.
7. **Args and cost.** Run `helper args "<run>" <run_tag>`. It writes `<tdir>/args.json`, checks it with the workflow's own validator, and prints the cost lines: rounds, matches, agents, Codex calls and tokens, and what goes to which service. Fix each `ERROR` line and run it again.
8. **Cost gate.** Apply every case that fits:
   - **More than 16 ideas:** ask with AskUserQuestion before anything runs (in chat, and wait, when that tool is missing), with the agent and Codex ranges in the question. Offer: run all N; keep 16; pick the ideas yourself; cancel. For "keep 16", `helper cap "<run>" <run_tag> 16` prints the ideas to keep: each cluster's best idea by adhd score, then each cluster's second best, and so on, so every angle stays in play. Put the kept IDs in inputs.json as `keep`, with a `cut_reason`, and run `helper args` again.
   - **16 ideas or fewer:** if the user typed `/idea-tournament`, asked for the tournament by name, or product-loop started this step, show the cost lines and go on. Otherwise ask one yes/no question that includes the cost lines, and wait.
   - **Confidential, at any field size:** when `helper args` prints a `Confidential:` line, ask whether idea cards may go to OpenAI for the Codex judgments, and wait. On a no, set `config.codex` to false and run `helper args` again.

Done when args.json exists, the helper printed no `ERROR`, Codex is in or out, and every question this step asked has the user's answer.

### 6. Launch

1. Call the Workflow tool with `scriptPath` set to the absolute path of `~/.claude/skills/idea-tournament/workflow/tournament.js` (expand the `~`), and `args` set to the JSON object in args.json, passed as an object. The opt-in the Workflow tool needs is the user's request for the tournament, in the cases step 5.8 names, or their yes at the cost gate.
2. The tool returns at once with a Task ID and a Run ID, and the run continues in the background. Write both, the time, the path of args.json, and this line into `<tdir>/launch.md`: `Next: when the task notification arrives, run idea-tournament step 7, the helper's extract command on the notification's output file.`
3. Tell the user the run has started, with its agent count and the rough time from the Cost table. End the turn; the task notification starts step 7. If the run stops partway, resume it as workflow-args.md describes.

Done when launch.md holds the Run ID.

### 7. Collect the results

1. Take the result file: the path in the notification's `<output-file>` tag. The notification's own `<result>` text is cut short, so never copy files from it; its first key, `next`, repeats this step. If the path is lost, find the run record: `ls ~/.claude/projects/*/*/workflows/<Run ID>.json`.
2. Run `helper extract "<result file>" "<run>"`. It writes each file the result holds, byte for byte. It keeps every earlier version in `<tdir>/previous/` and never overwrites a kept copy. It removes an output file the result lacks, so an earlier run's copy cannot look current. It saves the full result as `<tdir>/result.json` and prints the counts, warnings, the citations to settle, a Codex audit and the shortlist. A `PROBLEMS` line means a file on disk does not match the result: run extract once more, and if the line is still there, stop and show it to the user. A line saying the run stopped early names one of two cases; in either, report it and stop before step 8:
   - **Fewer than 2 ideas survived the prior-art check:** only the two prior-art files exist. Say why.
   - **Judges stopped answering in round N:** the prior-art files and a partial tournament.md exist, and no shortlist. This is usually a usage or session limit. Offer to resume once the limit resets, as workflow-args.md describes.

   A run that completed but whose counts show more than about 10% of the judgments empty gets the same treatment as the second case.
3. Name every dropped citation to the user as "dropped: fabricated or wrong". Dropped citations count for nothing.
4. **Settle** each citation that extract lists under "Not checked yet" and each paper under "Paper page not confirmed":
   - **A paper:** OpenAlex `resolve_references` when connected. Otherwise WebFetch `https://export.arxiv.org/abs/<arXiv id>` for an arXiv link, `https://api.crossref.org/works/<doi>` for a DOI, or `https://api.crossref.org/works?query.bibliographic=<title>&rows=3` for anything else; neither site has a bot wall. Compare the title and the first author. A paper that none of these resolves is not found.
   - **A product, basis link or demand signal:** WebFetch its page.
   - **Record each result** with `helper settle "<run>" <id> <ref> <status> <note>`, where status is `verified`, `mismatch`, `not_found`, or `unreachable` (never for a paper). It updates prior-art.json, prior-art.md and shortlist.md together. A dropped match stops counting toward the idea's novelty distance, and the idea's shortlist card says when the judges saw an understated distance.
5. When the Codex audit lists a judgment whose files do not match, name it to the user: its relay may have answered without running Codex.

Done when the files are on disk with matching line counts, and `helper settle "<run>"` prints `Nothing left to settle`.

### 8. Shortlist and rerank

1. Show the shortlist table the helper printed, then the warnings, then the path of shortlist.md.
2. In the same message, ask the user to rerank (their own order, ideas to drop, or the order as it is), and offer once, as a cross-check before they answer, `blind-council` in independent mode on the top 3 cards.
3. When the user takes the council, write the brief and the top 3 cards to `<tdir>/crosscheck-question.md`, without ranks, points or judge reasons, and end it with the question "Which of these ideas would you build first, and why?". Invoke `blind-council` with the Skill tool and args `--mode independent --question "<tdir>/crosscheck-question.md" --outdir "<tdir>/crosscheck"`. The file and folder names say nothing about a council, because a seat that finds them should learn nothing from them. In confidential mode, the cards then go to OpenAI and Google, which needs the user's yes. Show the council's answer before the user reranks.
4. Write the user's answer into the Human rank column of shortlist.md (1 = build first; blank = dropped), and add a line under the table: `Human rerank, <date>: <IDs in order>`. A pick from outside the top K gets its own row under the others, with its tournament rank and its Human rank.
5. Name the next step: test the user's first pick with about 15 target users, because their average purchase intent is a validated measure of idea value (Kornish & Ulrich, 2014, cited by [Girotra et al.](https://mackinstitute.wharton.upenn.edu/wp-content/uploads/2023/08/LLM-Ideas-Working-Paper.pdf)). Inside product-loop, that is its demand step.

Done when the Human rank column holds the user's order, or the user has declined to rerank.

## Cost

Each idea costs 2 agents: a searcher and a citation checker. Each match costs 2 judge agents, plus 1 when it splits. A Codex judgment is one relay agent that runs `codex exec` once. A retry, or a failed Codex call handed to a Claude judge, adds 1 agent. With the defaults:

| Ideas | Rounds | Matches | Agents | Codex calls | Codex tokens | Wall time, rough estimate |
|---|---|---|---|---|---|---|
| 8 | 4 | 16 | 48 to 64 | 16 to 24 | 0.2 to 0.3 million | 15 to 25 min |
| 16 | 5 | 40 | 112 to 152 | 36 to 58 | 0.5 to 0.8 million | 30 to 45 min |
| 24 | 6 | 72 | 192 to 264 | 64 to 104 | 0.9 to 1.5 million | 35 to 55 min |
| 30 (adhd's default pool) | 6 | 90 | 240 to 330 | 80 to 130 | 1.1 to 1.8 million | 45 to 70 min |

The low end assumes no splits; the high end assumes every match splits. One isolated Codex judgment at the default medium effort took 7 seconds and 14,101 Codex tokens on a 3.6 KB judgment prompt on 2026-10-25 (gpt-6.1-sol; 25,438 before the isolation flags). Live cards list more matches and links, so a live call may cost somewhat more; the token column counts 14,000 per call. No whole run has been timed. The wall times assume the Workflow tool's limit of 12 agents at once on the author's Mac (16, or the CPU count minus 2 when lower), searchers of 3 to 8 minutes each, and rounds that run one after another. `codex_every=0` keeps Codex to the final round and to the tiebreaks of split Claude matches. The script refuses a run that could pass the Workflow tool's limit of 1,000 agents.

## Rules

- **The brief** is the problem, the user's constraints and the evidence summary. Every judge reads it.
- **Judges stay blind.** The judge prompt holds only the brief and the two idea cards with their prior-art summaries: no IDs, adhd scores, frames, standings, or mention of other judges or models. Claude judges also receive the user's CLAUDE.md, as every Workflow agent does, and likely the skills list, so this skill's description names no judges or models. Any edit to the judge prompt or to the description keeps it that way.
- **Novelty comes from the prior-art check.** When you summarize, quote the novelty distance and the nearest match.
- **Codex runs read-only and isolated, once per judgment,** with the flags of blind-council's codex seat: exec-policy rules (`--ignore-rules`), plugins, apps, image generation, hooks, the notify command, MCP servers and the skills list turned off, and `shell_environment_policy.inherit="core"`, so its shell gets no session token and no `CLAUDECODE` variable. It starts from an empty temporary folder, under blind-council's watchdog, which stops Codex and every process it started at the time limit. A failed call hands its slot to a Claude judge, and the tables say so. When Codex fails on all of its first 3 or more judgments, or on 4 in a row, Claude judges every later round.
- **Every `agent()` call in the script passes `model: 'opus'`**, the user's pin from claudex-loop. Effort stays at the default.
- **A dropped citation counts for nothing.** Say so whenever you report one.
- **A Claude-only run is labelled as one.** With Codex out, the ranking comes from the same model family that wrote the ideas.
- **The helper writes the output files.** Edit them by hand only to fill the Human rank column; settle citations with `helper settle`.

## Files

| File | Contents |
|---|---|
| `prior-art.json` | One object per idea: the nearest 3 products and 3 papers that survived the check (each with its ref, link, distance, difference and check status, plus both ratings when searcher and checker differ), a one-line difference statement, `novelty_distance` and its basis, the feasibility note (key risk, cheapest test), demand signals, dropped citations and search counts. |
| `prior-art.md` | The same in prose and tables, plus every query that ran, every citation's check result, and each citation settled after the run. |
| `tournament.md` | Warnings, the method used, the evidence check, merges and ideas not entered, the final standings, then every judgment: round, pair, judge, position order, winner, the winner's edge per criterion, and the judge's reason. |
| `shortlist.md` | The top K idea cards in rank order, each with links, why it won, where it lost, key risk and cheapest test, and an empty Human rank column. |
| `.tournament/<run_tag>/` | The run's working files (listed in workflow-args.md) and `codex/`, each Codex prompt, output and log: the audit trail that Codex judged blind. Keep it until the rerank is done; resume needs it. |
