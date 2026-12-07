# Reduced method without the Workflow tool

Read this when SKILL.md's Hosts line sends you here: you run inside Claude Code, but the Workflow tool is missing (a subagent, or a session that lacks it). The tournament cannot run. This method runs the same prior-art check, with the same searcher and citation-checker prompts, as headless `claude -p` calls, and the user picks from one table. No judge compares the ideas. product-loop records it as `degraded=idea-tournament:inline`.

Say that the tournament cannot run here, and offer this method. The user's yes is the opt-in. `helper`, `<run>`, `<tdir>` and the run tag mean what SKILL.md says.

## Steps

1. Run SKILL.md steps 1 to 5 with three changes. Skip the Codex smoke test and the cost gate. Set `config.codex` to false. Leave `tools` empty: a headless run names connector tools differently (`mcp__claude_ai_Exa__web_search_exa` where this session has `mcp__<uuid>__web_search_exa`), so the searchers use WebSearch, WebFetch, gh and curl only.
2. Keep 5 to 10 ideas. Run `helper cap "<run>" <run_tag> <k>`, put the printed IDs in inputs.json as `keep` with a `cut_reason`, and run `helper args "<run>" <run_tag>`. Its agent and Codex lines describe the tournament; ignore them. Tell the user that the method makes 2 headless Claude calls per kept idea, a few minutes each.
3. Run `helper fallback "<run>" <run_tag> search`. It writes one searcher prompt per idea and `<tdir>/fallback/run-search.sh`. Run that script with the Bash tool and `run_in_background: true`, and go on when every `<id>.search.rc` file exists. Each line of the script is one headless call:

   ```bash
   ( perl -e 'alarm 900; exec @ARGV or die "cannot run $ARGV[0]: $!\n"' claude -p --model opus --tools "WebSearch,WebFetch,Bash,ToolSearch" --allowedTools "WebSearch,WebFetch,ToolSearch,Bash(gh search *),Bash(curl -sL -m 20 *)" --permission-mode dontAsk --no-session-persistence --output-format json --json-schema "$(cat '<dir>/search.schema.json')" < '<dir>/I01.search.txt' > '<dir>/I01.search.json' 2> '<dir>/I01.search.err'; echo $? > '<dir>/I01.search.rc' ) &
   ```

   The searchers need their tools, so this is not adhd's headless form: adhd's `--tools ""` and `--safe-mode` remove every tool. `--permission-mode dontAsk` refuses any tool the line does not allow, instead of asking. In each `.rc` file, 0 means the reply is in the `.json` file, 142 means the call ran past 900 seconds, and 2 with `cannot run claude` in the `.err` file means the CLI is missing. A test of these flags on 2026-10-25 ran WebSearch, `gh search` and `curl`, and the reply's `structured_output` held the schema object.
4. Run `helper fallback "<run>" <run_tag> check`, then its `run-check.sh` the same way. Each checker opens every citation its idea's searcher found, as in the workflow. An idea with no usable searcher reply gets no checker: rerun its line of `run-search.sh` once, or go on, and it is recorded as not entered.
5. Run `helper fallback "<run>" <run_tag> files`. It writes prior-art.json and prior-art.md as the workflow does; a tournament.md that says no tournament ran and lists every idea left out as `**Not entered:**`; and a shortlist.md with one row per checked idea, its nearest product and paper, key risk, cheapest test and an empty Human rank column. product-loop's step 3 gate reads these files.
6. Settle each citation the command lists, as SKILL.md step 7.4 describes. Every cited paper must resolve.
7. Show the shortlist table and the warnings. The user picks and orders ideas in the Human rank column; write their answer there. Say that no tournament ran and no judge compared the ideas.

Done when the four files exist, `helper settle "<run>"` prints `Nothing left to settle`, and the Human rank column holds the user's order or the user has declined to pick.
