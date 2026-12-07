# Tools: probes, consent and fallbacks

_Read at every start and every resume, before the step runs._

Any research server, command-line tool or sibling skill may be missing when a run starts. Probe them once per session, and again on every resume. Write the result on STATE.md's Tools line, and take the fallback below for each missing one. Record a fallback on the step's gate line as `degraded=<tool>:<fallback>`, so the PLAN.md banner can list it later.

## Command-line probes

They print names, versions and exit codes only; never print a token. The Bash tool runs zsh, so the block avoids globs.

```bash
for c in codex claude gemini gh dig curl python3 perl node; do
  command -v "$c" >/dev/null 2>&1 && printf '%s=yes ' "$c" || printf '%s=no ' "$c"; done; echo
codex --version 2>/dev/null
grep -E '^(model|model_reasoning_effort)[[:space:]]*=' ~/.codex/config.toml 2>/dev/null
gh auth status >/dev/null 2>&1 && echo "gh=signed-in" || echo "gh=signed-out"
for s in adhd idea-tournament tech-teardown blind-council startup-design last30days last-20-percent junior-to-senior \
         prototype codebase-design strategy-red-team pre-mortem codex-build cursor-build notebooklm claudex-loop; do
  test -f ~/.claude/skills/$s/SKILL.md && printf '%s ' "$s" || printf 'MISSING:%s ' "$s"; done; echo
```

**deep-research** lives in the desktop app's skills plugin, not in `~/.claude/skills/`. It is present when the session's skill list shows `anthropic-skills:deep-research`.

## Pointer checks

product-loop reads some sibling files in place instead of copying them. Check those pointers before the step that reads them. On a miss, the step uses its inline fallback and records it as degraded.

```bash
S=~/.claude/skills
grep -q '^## PHASE 1' $S/claudex-loop/SKILL.md && grep -q '^### Lock the plan' $S/claudex-loop/SKILL.md && echo "claudex-loop phase 1: ok" || echo "claudex-loop phase 1: MISS"
grep -qF '**Builder check.**' $S/codex-build/SKILL.md && echo "codex-build builder check: ok" || echo "codex-build builder check: MISS"
grep -qF -- '-s read-only' $S/codex-review/SKILL.md && grep -qF 'sandbox_mode="read-only"' $S/codex-review/SKILL.md && echo "codex-review read-only flags: ok" || echo "codex-review read-only flags: MISS"
for f in startup-design/references/research-principles.md startup-design/references/research-wave-2-competitors.md \
         startup-design/references/research-scaling.md startup-design/references/research-synthesis.md \
         startup-design/references/verification-agent.md codebase-design/DESIGN-IT-TWICE.md codebase-design/DEEPENING.md \
         idea-tournament/references/method.md idea-tournament/workflow/tournament.js; do
  test -f $S/$f && echo "$f: ok" || echo "$f: MISS"; done
{ sed -n '/PURE-BLOCK-START/,/PURE-BLOCK-END/p' $S/idea-tournament/workflow/tournament.js; printf '%s\n' 'console.log(NOVELTY_RUBRIC.length, [searchPrompt, ideaInfo, resolveConfig].every(function (f) { return typeof f === "function" }))'; } | node
```

The last line prints `4 true` when idea-tournament's novelty rubric has its 4 lines and the functions the solo collision check calls exist.

## MCP servers

Probe each with ToolSearch. Tool names on hosted servers carry opaque prefixes, such as `mcp__0a8b19a1-…__discover_papers`, so a server counts as present only when a returned tool name **ends with** its marker. ToolSearch returns unrelated tools when the one you want is missing.

| Server | ToolSearch query | Marker (end of the tool name) | Use |
|---|---|---|---|
| Exa | `exa web search` | `web_search_exa` | web search; put `category:company` in the query for companies; `web_fetch_exa` reads a page |
| alphaXiv | `alphaxiv discover_papers` | `discover_papers` | paper discovery; `answer_pdf_queries` and `get_paper_content` read a paper; `read_files_from_github_repository` reads its code |
| Hugging Face | `hugging face hf_fs papers` | `hf_fs` | `hf_fs` with `search hf://papers <query>` finds papers; `cat hf://papers/<id>/paper.md` reads one; `hub_repo_search` finds models, datasets and Spaces |
| OpenAlex | `openalex search_works` | `search_works` or `resolve_references` | `list_citations` finds citing work; `resolve_references` checks that a reference is real. It needs sign-in through `/mcp`; until then it exposes no tools |
| DeepWiki | `deepwiki read_wiki_structure` | `read_wiki_structure` | `read_wiki_contents`; the question tool is `ask_wiki_question` here, `ask_question` on other server versions |
| Built-in web tools | `select:WebSearch,WebFetch` | `WebSearch` | the last fallback everywhere |

GitHub data comes from the `gh` CLI: `gh search repos`, `gh search code` and `gh api`. Exa has no code-search tool here.

**Council files and blinding check.** blind-council's `council.sh` names each seat's files in the outdir by letter: `a.md` and `a.status` for codex, `b.*` for gemini, `c.*` for claude. A status begins with OK, UNAVAILABLE or FAILED. Before it sends anything, the script checks the wording of its input and exits with code 3 when it finds a lab or model name, first person, a word that reveals other reviewers, or verdict pressure. Reword the line it names; when the word is content that must stay, pass it with `--lint-allow`. Steps 4, 7e and 7j say which runs need that.

**Gemini seat.** Do not probe it separately. Include it in the first council run of each session (steps 4 and 7e say where); its `<outdir>/b.status` then says whether it works, and an unavailable seat fails fast without stopping the others. Write that status on the Tools line, and leave the seat out of later runs in the same session when it was UNAVAILABLE or FAILED. It reports UNAVAILABLE until `GEMINI_API_KEY`, the user's own key from Google AI Studio, is set in the environment; `~/.claude/skills/blind-council/references/setup.md` has the details.

**Tools line example:** `- Tools (probed 2026-10-25): exa yes · alphaxiv yes · hf yes · openalex needs /mcp sign-in · deepwiki yes · gh signed-in · codex yes (gpt-6.1-sol, xhigh) · gemini seat UNAVAILABLE (no GEMINI_API_KEY) · claude yes · last30days yes · deep-research no · siblings all present · pointers ok`

## Fallbacks

| Missing | Fallback | Recorded as |
|---|---|---|
| Exa | WebSearch and WebFetch; `gh search code` | `degraded=exa:websearch` |
| alphaXiv | Hugging Face `hf_fs` papers; WebFetch of arXiv pages; `gh` for the code | `degraded=alphaxiv:hf` |
| Hugging Face | alphaXiv; WebSearch on huggingface.co | `degraded=hf:alphaxiv` |
| OpenAlex, or not signed in | open each citation's DOI or arXiv page; WebSearch for citing work | `degraded=openalex:url-check` |
| DeepWiki | `gh api` reads of the README, the file tree and key files | `degraded=deepwiki:gh` |
| gh signed out | curl on the GitHub REST API (60 requests an hour) | `degraded=gh:rest` |
| last30days blocked, failing its doctor check, or out of credits | the step 1 researchers carry the load | `degraded=last30days:researchers` |
| deep-research, notebooklm | Agent researchers with the pack briefs; alphaXiv questions over the PDFs | none (both optional) |
| adhd | the user supplies ideas.json; or an inline pass with the user's OK, which loses isolation | `degraded=adhd:<how>` |
| the Workflow tool | idea-tournament's own documented fallback (top 5 to 10 ideas, searcher prompts, the user picks) | `degraded=idea-tournament:inline` |
| idea-tournament | path B of `steps/3-tournament.md` on the top 5 to 10 ideas by weighted score, plus U01; the user picks | `degraded=idea-tournament:inline` |
| tech-teardown | Tech stack signals from B1's research only, graded weak | `not assessed: <reason>` in the matrix |
| startup-design files | an inline minimal competitor brief: the profile fields plus the matrix | `degraded=startup-design:inline` |
| strategy-red-team, pre-mortem | the inline methods in `steps/4-demand.md`, still run in fresh subagents | `degraded=redteam:inline` |
| Gemini seat (the case today) | the crossed codex and claude judges | `degraded=gemini:cross` |
| Codex CLI | opposed Claude drafts; a Claude-only builder check; a degraded final review, only with the user's quote | `review=DEGRADED-REVIEW` |
| Agent tool | headless `claude -p` with the council's isolation flags (`steps/7i-builder-check.md` shows the command); otherwise inline, with the steps that need isolation marked | `degraded=agent:headless` or `degraded=agent:inline` |
| python3 | none: state.py is required, so stop | — |

**Paid lookups stay out of every run:** BuiltWith, Wappalyzer, Crunchbase, Apify actors and any paid API. Research uses free sources and the user's existing CLI plans. last30days may use hosted keys the user already configured; the kickoff cost line says so.

## Consent and confidential mode

Kickoff asks once: may idea and plan text go to OpenAI (Codex), Google (Gemini) and the hosted search servers (Exa, alphaXiv, Hugging Face, OpenAlex, DeepWiki)? The answer goes on the Consent line.

The Consent line holds three answers, and each "no" changes the run:

- **cross-lab CLIs no:** no idea or plan text goes to Codex or Gemini. idea-tournament turns Codex off by itself; the outside read in step 4 uses the claude seat only; step 7e takes its Codex-missing path; step 7i uses the Claude reader only; step 7j runs the degraded review on the claude seat, recorded `review=DEGRADED-REVIEW` with the user's quote.
- **hosted search no:** Exa, alphaXiv, Hugging Face, OpenAlex and DeepWiki are not used; research runs on WebSearch, WebFetch and `gh`. Record `degraded=<server>:websearch` where a step would have used one.
- **confidential yes** (`confidential=yes`): search queries use the problem's wording, never the idea's, and each send of idea or plan text to another lab's tool needs the user's yes first.
- All yes: sends need no further question.
- **Always:** redact secrets, keys and customer data before any call to another lab's model, and log each redaction as a Decisions line: `D<n> (<step>, claude): redacted <what> before <tool>`. Keys stay in the environment. The run folder never holds a key, and the user runs any command that needs one.

## Long runs

- Start council runs, `codex_round.sh` rounds and other calls that can pass 10 minutes from the main session, with the Bash tool's `run_in_background: true`. Their scripts carry their own time limits; never wrap them in a plain `perl alarm`, which can leave Codex running.
- When a background run finishes, the first line of your next message is a plain banner such as `CODEX FINISHED — round 2 (REVISE) — reading the verdict now`, then the result. The user is not watching tool calls.
- Every Agent-tool subagent runs with `model: "opus"` at default effort, the user's convention from claudex-loop. Give each subagent only its brief and the files it names. It writes one file and returns at most 150 words plus that file's path.
