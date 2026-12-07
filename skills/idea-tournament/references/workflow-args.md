# Working files, args and the result

`workflow/tournament.js` is the Workflow script that runs the prior-art check and the Swiss tournament. The skill builds its `args` with the helper (SKILL.md, The helper), launches it, and gets back one JSON result. The script checks the args first: on a bad value it returns `{ok: false, error}` and spawns no agents, so a typo costs nothing. The helper's `args` command runs the same check before launch.

## The working folder

Each run keeps its working files in `<run>/.tournament/<run_tag>/`, called `<tdir>` here.

| File | Written by | Contents |
|---|---|---|
| `merges.json` | the skill, step 4 | `[{"ids": ["I03", "I11"], "reason": "..."}]`: each group of near-duplicates, or `[]` |
| `field.json` | `helper merge` | `ideas.json` minus the absorbed ideas; each survivor carries `merged_from` and the absorbed ideas' basis links |
| `merges-applied.json` | `helper merge` | `[{kept, absorbed: [ids], reason}]`, the survivor chosen by basis strength |
| `inputs.json` | the skill, step 5 | Everything the args need besides the field (below) |
| `codex/smoke.*` | `helper smoke` and its script | The Codex smoke test: prompt, schema, `smoke.sh`, output and log |
| `args.json` | `helper args` | The exact `args` object for the Workflow tool |
| `launch.md` | the skill, step 6 | Run ID, Task ID, launch time, path of args.json, and the Next line naming step 7 |
| `codex/r<round>-m<match>-j<slot>.*` | the relay agents | Each Codex judgment's prompt, schema, output and log |
| `result.json` | `helper extract` | The full result the run returned |
| `previous/` | `helper extract`, `helper fallback` | Each output file an earlier run left in `<run>`, kept before it was overwritten or removed. A kept copy is never overwritten: a later, different version gets `.2`, `.3` and so on. |
| `fallback/` | `helper fallback` | The reduced method's prompts, schemas, `run-search.sh`, `run-check.sh`, and each headless call's reply, error output and exit code (references/fallback.md) |

## inputs.json

| Key | Required | What to put |
|---|---|---|
| `date` | yes | `date +%F`. The script cannot read the clock. |
| `title` | no | A 2 to 5 word name for the file headings, such as `Deposit disputes`. |
| `problem` | yes | The problem statement, one paragraph. |
| `constraints` | no | One constraint per line. Prefix a constraint that must hold with `HARD:`, for example `HARD: no physical hardware`. Leave it empty when none are stated. |
| `evidence_summary` | no | The step 2 summary: at most 250 words, problem facts only, each with its source link. Leave it out when there is no `evidence.md`. |
| `evidence_check` | no | `{present, thin, note, items}`. `items` holds four `{item, covered, source, note}` rows: Who suffers, How often, Current workaround, Cost of the workaround. With no `evidence.md`, pass `{"present": false, "note": "..."}`. |
| `tools` | no | Full tool names found in step 5. Keys: `exa_search`, `exa_advanced`, `alphaxiv_search`, `hf_paper_search` (the Hugging Face server's `hf_fs` tool), `openalex_search`, `openalex_resolve`. Leave out a key whose tool is missing; its searches fall back to WebSearch. An unknown key is an error. |
| `config` | no | The settings below. An unknown setting is an error. |
| `keep` | no | The IDs to enter when the field is cut at the cost gate. Every other idea in `field.json` goes to `not_entered`. |
| `cut_reason` | no | The reason recorded for each idea that `keep` leaves out, such as `cut at the cost gate: keep 16, every cluster in play`. |
| `not_entered` | no | Extra `[{id, reason}]` rows for ideas left out for other reasons. |

```json
{
  "date": "2026-10-25",
  "title": "Deposit disputes",
  "problem": "Renters lose part of their deposit for cleaning they already paid for.",
  "constraints": "HARD: no physical hardware\nSolo builder; first version in 4 weeks",
  "evidence_summary": "Students in shared flats report cleaning deductions after paying for a professional clean (https://...). ...",
  "evidence_check": {"present": true, "thin": false, "note": "", "items": [
    {"item": "Who suffers", "covered": true, "source": "https://...", "note": "students in shared flats"},
    {"item": "How often", "covered": true, "source": "https://...", "note": "every end of tenancy"},
    {"item": "Current workaround", "covered": true, "source": "https://...", "note": "photo walkthroughs"},
    {"item": "Cost of the workaround", "covered": true, "source": "https://...", "note": "150 GBP typical deduction"}
  ]},
  "tools": {"exa_search": "mcp__exa__web_search_exa", "openalex_search": "mcp__openalex__search_works", "openalex_resolve": "mcp__openalex__resolve_references"},
  "config": {"codex_mcp_off": ["github", "filesystem"]}
}
```

## args.json

`helper args` builds it from inputs.json, field.json and merges-applied.json, adds `run` and `run_tag`, and trims each idea to the fields the workflow uses: `id`, `title`, `pitch`, `basis` (`type`, `text`, `links`), `cluster`, `scores.weighted` when present, and `merged_from`. Frames, adhd's sub-scores and deepening text stay out, which keeps the args small. The script accepts 2 to `max_ideas` ideas with IDs of 1 to 16 letters, digits, `-` or `_`. `run` must be an absolute path without a single quote, because the Codex commands quote paths with single quotes.

Pass the args.json object to the Workflow tool as an object. The script copes with a JSON-encoded string too (`const A = typeof args === 'string' ? JSON.parse(args) : args`), but an object is what the tool expects.

## config

| Key | Default | Meaning |
|---|---|---|
| `rounds` | `0` | Swiss rounds. `0` means ceil(log2 N) + 1. Any value is capped at N−1 for an even field and N for an odd one, the most rounds possible without a rematch. |
| `top_k` | `7` | Ideas on the shortlist. |
| `codex` | `true` | `false` makes every judge Claude. Set it when the smoke test fails or the user declines. |
| `codex_every` | `3` | Codex judges every match whose number is a multiple of this. `0` means none by count. |
| `codex_final_round` | `true` | Codex judges every match of the last round. |
| `codex_effort` | `medium` | Codex reasoning effort: `low`, `medium`, `high`, `xhigh` or `max`. At `xhigh`, one judgment takes minutes. |
| `codex_timeout_s` | `480` | The time limit on each `codex exec`, from 60 to 580 seconds. At the limit the watchdog sends TERM to Codex's process group and to every process Codex started, and KILL 5 seconds later, so the call ends inside the Bash tool's 600-second limit. Exit code 124 means it timed out. |
| `codex_model` | `""` | `""` uses the model in `~/.codex/config.toml`. A name adds `-m <name>`. |
| `codex_mcp_off` | `[]` | Codex MCP server names to turn off for every Codex judge (step 5). |
| `confidential` | `false` | Searchers phrase queries in the problem's words and generic terms, never the idea's own wording. |
| `bye_points` | `1` | Points for a bye: `1` (standard Swiss) or `0.5`. |
| `max_ideas` | `48` | Hard limit on the field. Separately, the script refuses any run whose worst case could pass the Workflow tool's limit of 1,000 agents per run (2 agents per idea and 3 per match, plus one retry per idea and per match), and names the largest `rounds` value that fits. 48 ideas at the default 7 rounds need at most 816. |
| `weights` | evidence 0.25, demand 0.25, feasibility 0.20, novelty 0.15, fit 0.15 | Judging weights. Any non-negative numbers; the script scales them to sum to 1. |

## The result

The Workflow tool runs the script in the background. When it ends, a task notification arrives. Its `<result>` text is cut short; the full result is in two files:

- the notification's `<output-file>`: JSON whose `result` key holds the script's return value;
- the run record `~/.claude/projects/<project>/<session>/workflows/<Run ID>.json`, also with a `result` key.

`helper extract` reads either file, or a bare result. These two locations were observed on the author's Mac on 2026-10-25; they are not a documented interface. If neither file exists, resume the run (below), which replays the finished agents at no cost and returns the result again.

The result's keys, small parts first, because the notification shows only the start. The first key, `next`, names step 7, so an agent that lost the skill's steps still runs `helper extract` on the output file:

```json
{
  "next": "idea-tournament step 7: run the helper's extract command on this notification's output file; never copy files from this text",
  "ok": true,
  "run": "<run>",
  "run_tag": "20261025-101500",
  "warnings": ["..."],
  "summary": {
    "counts": {"entered": 16, "rounds": 5, "matches": 40, "judgments": 89, "codex_judgments": 36, "codex_substitutions": 0, "empty_slots": 0, "splits": 9, "draws": 0, "single_vote": 0, "rematches": 0},
    "citations": {"verified": 160, "unreachable": 4, "unchecked": 0, "dropped": 3},
    "shortlist": [{"rank": 1, "id": "I03", "title": "...", "points": 5, "record": "5-0-0", "novelty_distance": 2, "key_risk": "..."}],
    "dropped_citations": [{"id": "I07", "ref": "A2", "kind": "paper", "label": "...", "url": "...", "status": "not_found"}],
    "unchecked_citations": [],
    "not_entered": [{"id": "I12", "reason": "..."}]
  },
  "config": {},
  "file_lines": {"prior-art.json": 512, "prior-art.md": 300, "tournament.md": 210, "shortlist.md": 120},
  "codex_audit": [{"base": "<tdir>/codex/r1-m3-j1", "raw": "{...}"}],
  "files": {"prior-art.json": "...", "prior-art.md": "...", "tournament.md": "...", "shortlist.md": "..."}
}
```

- `files` holds the output files as text; `helper extract` writes them byte for byte. `file_lines` is each file's count of newline characters, the number `wc -l` prints, so a cut-short write shows up.
- `summary.dropped_citations` lists citations the checker found fabricated or wrong. They count for nothing: not for novelty and not for the judges.
- `summary.unchecked_citations` lists citations nobody could check, usually because a checker agent failed twice. They stay in the files marked "not checked", and the skill settles them after the run with `helper settle`, as it does each paper marked "page not confirmed".
- `codex_audit` lists every Codex verdict the ranking used, with the path stem of its files. `helper extract` checks that each output file holds that verdict and that each log shows a real Codex run.
- `ok: false` comes with an `error` in three cases:
  - **Bad args.** No agent ran, and there are no files.
  - **Fewer than 2 ideas survived the prior-art check.** `files` holds `prior-art.json` and `prior-art.md`.
  - **Judges stopped answering in round N.** Half or more of that round's judge slots ended empty, usually at a usage or session limit. `files` holds the two prior-art files and a tournament.md with the rounds played and partial standings, and no shortlist.md.

  `helper extract` writes the files the result holds and removes any earlier `tournament.md` or `shortlist.md`, after keeping a copy in `previous/`.

## Resume

If a run stops (a crash, a closed session, a usage or session limit), call the Workflow tool again with the same `scriptPath`, the args.json object unchanged (same `run_tag`), and `resumeFromRunId` set to the Run ID in launch.md. Finished agents replay from the run's journal at once; the rest run live. A changed prompt or argument breaks the replay from that agent on, so pass args.json exactly.

After a usage or session limit, wait until it resets, then resume. Check first how the dead agents were recorded, in `~/.claude/projects/<project>/<session>/subagents/workflows/<Run ID>/journal.jsonl`. On the author's Mac, the journal of a run that hit a session limit on 2026-10-21 recorded each of its 160 dead agents as a `failed` line with no result, so a resume has no cached answer for them and should run them live. If the dead agents show `result` lines with a null result instead, a resume would replay the failures: start a new run with a new run tag.

A completed run (`ok: true`) can still carry empty judge slots. When they exceed about 10% of the judgments, do not present the shortlist: resume after the limit resets, as above.

## Helper commands

`helper` with no command prints this list.

| Command | Does |
|---|---|
| `pairs <run>` | Lists near-duplicate candidates in `<run>/ideas.json` |
| `merge <run> <tag>` | Applies merges.json; writes field.json and merges-applied.json |
| `cap <run> <tag> <k>` | Prints the k ideas to keep, every cluster in play |
| `estimate <n> [config-json]` | Prints the agent and Codex estimate for n ideas |
| `smoke <run> <tag>` | Writes the Codex smoke-test files and `smoke.sh` |
| `args <run> <tag>` | Builds and checks args.json; prints the cost lines |
| `prompt <run> <tag> <id>` | Prints one idea's searcher prompt |
| `extract <result-file> <run>` | Writes the files from a finished run, keeps earlier versions, removes output files the run did not write, and prints the summary, the citations to settle and the Codex audit |
| `settle <run> [<id> <ref> <status> [note]]` | Records one citation checked after the run in prior-art.json, prior-art.md and shortlist.md, and recomputes the idea's novelty distance when a match is dropped. With `<run>` alone, lists what is left to settle. |
| `fallback <run> <tag> search\|check\|files` | The reduced method without the Workflow tool: writes the headless searcher or checker prompts and their run script, or turns the replies into the four output files (references/fallback.md) |
