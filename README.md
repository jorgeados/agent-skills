# agent-skills

[![check](https://github.com/jorgeados/agent-skills/actions/workflows/check.yml/badge.svg)](https://github.com/jorgeados/agent-skills/actions/workflows/check.yml)

Ten skills for coding agents. Together they take a product problem to ranked ideas, a demand-tested build plan and a supervised build. They run in Claude Code, with the Codex CLI as a second model family for judging and review and the Cursor CLI as an optional builder.

Each skill is a folder under [`skills/`](skills/) with a `SKILL.md`, and some have scripts and reference files. Most of the code is in idea-tournament and product-loop.

## idea-tournament

idea-tournament ranks product or startup ideas and returns a shortlist for a person to rerank. One script for Claude Code's Workflow tool, [`workflow/tournament.js`](skills/idea-tournament/workflow/tournament.js), runs both the prior-art check and the tournament; the skill around it prepares the input, prices the run, launches it and writes the files the script returns.

```
ideas.json          from the adhd skill, a pasted list, or product-loop step 2
    |
merge               the agent merges near-duplicates; a helper lists pairs with shared words
    |
prior-art check     per idea, one agent finds the 3 nearest products and 3 nearest papers,
    |               and a second agent checks every citation
    |
Swiss rounds        ceil(log2 N) + 1 rounds, pairing ideas with equal points;
    |               each match gets 2 fresh judges, one per order, and a 3rd breaks a split;
    |               Codex judges every third match
    |
final round         judged by Codex
    |
shortlist.md        the top K ideas as cards; the user reranks them
```

Model judges have known biases. The run controls for four of them:

- **Position.** Each match is judged twice, once in each order, by fresh judges. A third judge decides when the two disagree.
- **Anchoring.** A judge sees the brief and two idea cards with their prior-art summaries. It never sees idea IDs, scores, standings, the frame that produced an idea, or which models judge elsewhere. A test checks the prompt for this.
- **Self-preference.** Claude wrote the ideas, so Codex judges every third match and the whole final round. When a Codex call fails, a Claude judge takes the slot and the tables say so. A run with Codex off is labelled Claude-only.
- **Felt novelty.** Novelty is the distance to the nearest real product or paper that survived the citation check, on an anchored 0 to 3 scale. A model's opinion of novelty is not used: the skill cites HindSight, where LLM-judged novelty correlated -0.29 with later impact ([arXiv 2603.15164](https://arxiv.org/abs/2603.15164)).

Each Codex judgment also runs isolated. `codex exec` starts read-only in an empty temporary folder, with the user's Codex plugins, apps, hooks, MCP servers, exec-policy rules, notify command and skills list turned off, and a time limit stops Codex and every process it started.

The script refuses a run that could pass the Workflow tool's limit of 1,000 agents. By the script's own estimate, 16 ideas take 5 rounds, 40 matches and 112 to 152 agents; the cost table in its `SKILL.md` covers other sizes. No whole run has been timed.

## product-loop

product-loop takes a problem, or a rough product idea, to a build plan in 19 gated steps. Steps 0 to 6 cover kickoff, problem evidence, ideas, the idea tournament, a demand test with real target users, competitors and the state of the art. Steps 7a to 7k write and review `PLAN.md`: interview, experience, interface, technology selection, an architecture bake-off between two labs, the first plan, a senior review, a spike, a builder check, a final Codex review and the user's sign-off. Step 8 hands the plan to a build skill.

Three mechanisms make a long run auditable:

- **Gate log.** Every step ends in one gate line in the run's `STATE.md`. Only [`scripts/state.py`](skills/product-loop/scripts/state.py) writes gate lines. It runs the step's exit check before it records a pass, refuses a skip with no reason, and refuses to close a mandatory gate (steps 0, 3, 4, 7k and 8) without a quote of the user's own words. It only appends to the log, and it reports a step as stale when one of its input files changed after the gate was recorded. "Only `state.py` writes the log" is a rule for the agent: the script does not detect a hand edit of `STATE.md`.
- **Pre-registration.** The demand test and the spike are written down and hashed with `state.py prereg` before any data arrives. If the file changes after that, the step's exit check fails. For the demand test, a result dated before the hash fails it too.
- **Approved bytes.** The final Codex approval is tied to the SHA-256 of one exact `PLAN.md`. The hand-off refuses a copy with a different hash.

The final review runs Codex through [`scripts/codex_round.sh`](skills/product-loop/scripts/codex_round.sh), read-only and with the same isolation flags as idea-tournament.

product-loop calls many other skills. Three of them are in this repository (idea-tournament, tech-teardown and cursor-build), and the rest are listed under [Works with](#works-with). product-loop checks for each one at every start and takes a fallback when one is missing; [Known gaps](#known-gaps) lists the exceptions.

## The ten skills

| Skill | What it does | Needs |
|---|---|---|
| [idea-tournament](skills/idea-tournament/) | Ranks product ideas: prior-art check, Swiss tournament with blind, order-swapped judges from two model families, then a human rerank. | Claude Code with the Workflow tool, Node.js, Python 3. Codex CLI optional. Without the Workflow tool it offers a reduced method. |
| [product-loop](skills/product-loop/) | Takes a problem or rough idea to a demand-tested, Codex-reviewed build plan in 19 gated steps. | Claude Code, Python 3, bash and perl, on macOS or Linux (`state.py` uses `fcntl`). Codex CLI for the final review. Optional companion skills. |
| [tech-teardown](skills/tech-teardown/) | Infers a company's tech stack and architecture from passive public signals: DNS, certificate-transparency logs, job posts, status pages and public repositories. Grades every finding. | bash, curl, dig, perl, Python 3. gh optional. |
| [skill-everywhere](skills/skill-everywhere/) | Installs one skill into Claude Code, Codex, Cursor, Windsurf and `~/.agents/skills` (one real copy, the rest symlinks), flags risky lines first, builds upload packages for claude.ai and Codex web, and can mirror the skill into an Obsidian vault. | Python 3. The local install mode runs on macOS only; elsewhere it installs into a repository or builds packages. |
| [loop-router](skills/loop-router/) | Decides whether a task needs an agent loop at all; when it does, picks the kind and says when to combine loops. | Text only. |
| [codex-rethink-grill](skills/codex-rethink-grill/) | Pauses an interview-style planning session and asks Codex what it would ask next, without showing it the current question or the interviewer's suggestion. | Codex CLI. |
| [ask-codex-while-grill](skills/ask-codex-while-grill/) | Pauses the same kind of session to get one Codex opinion on the current question. | Codex CLI. |
| [cursor-build](skills/cursor-build/) | Claude writes the plan, reviews and tests; Cursor's agent writes the code. | Cursor's agent CLI (`agent` or `cursor-agent`), signed in. |
| [clear-read](skills/clear-read/) | A writing method for a busy reader who may read English as a second language: facts checked first, short connected sentences, message-style headings, one concrete example. | Text only. |
| [conversation-compass](skills/conversation-compass/) | Re-orients a long conversation: a plain recap, a timeline of decisions, the current state and the next actions. | Text only. |

The skills were written for Claude Code. In Codex or Cursor, idea-tournament and product-loop tell the user to start them in Claude Code. product-loop, skill-everywhere, loop-router and conversation-compass also carry an `agents/openai.yaml`, Codex's interface file for a skill.

## Install

Several skills call their own scripts by the path `~/.claude/skills/<name>/`, so install each folder there under its own name. To link all ten:

```bash
git clone https://github.com/jorgeados/agent-skills.git
cd agent-skills
mkdir -p ~/.claude/skills
for s in skills/*; do ln -s "$PWD/$s" ~/.claude/skills/; done
```

For a skill you already have, `ln` prints "File exists" and leaves your folder as it is. To use a skill from Codex as well, link the same folder into `~/.codex/skills/`; its scripts still expect the copy under `~/.claude/skills/`.

skill-everywhere can do this for you. Ask your agent to install a skill folder with it: the script stages the folder, the agent shows you the lines it flags, and on macOS the script copies the skill into `~/.claude/skills/` and links it into the other agent apps it finds.

## Safety

- **Codex as judge or reviewer.** idea-tournament's judges and product-loop's `codex_round.sh` run `codex exec` read-only with `--ignore-rules`; plugins, apps, image generation and hooks disabled; the notify command and the skills list off; every enabled MCP server turned off by name; and only core environment variables passed to Codex's shell. They keep the user's model and provider settings, unless a model is named (`codex_model` in idea-tournament, `PL_CODEX_MODEL` in product-loop), which helps when a login refuses the configured model. The read-only sandbox covers Codex's own shell and patch tools, while plugins, MCP servers and hooks run outside it, and these calls read text the user did not write.
- **Data sent to other labs.** idea-tournament's confidential mode asks before idea cards go to OpenAI. product-loop asks at kickoff whether idea and plan text may go to OpenAI, Google and hosted search servers, and each "no" changes how the run proceeds.
- **tech-teardown stays passive.** It reads what a visitor or a search engine could read, at about 25 to 40 HTTP requests per domain. Its scripts pace requests at least a second apart and honour robots.txt, and the agent stops requesting a host at its first bot check. It makes no port scans, vulnerability probes, login attempts or crawls. Paid sources (BuiltWith, Wappalyzer, Crunchbase) stay out unless the user agrees to the cost.
- **skill-everywhere treats a new skill as untrusted code.** Before it installs anything, it flags lines that, for example, pipe a download into a shell, read credentials, use sudo or tell the agent to ignore its instructions, and the agent asks the user about each one.

## Known gaps

- codex-rethink-grill and ask-codex-while-grill send their packet with a plain one-shot `codex exec`, without the isolation flags above, so Codex runs with the user's full configuration. The agent shows the user the packet first and waits for a yes.
- cursor-build runs Cursor's agent with `--force --sandbox enabled --trust` in the target workspace, so Cursor can edit files and run commands there inside its sandbox. It does not turn off Cursor's own MCP servers or plugins.
- [blind-council](https://github.com/jorgeados/blind-council), the author's review council with Codex, Gemini and Claude seats, lives in its own repository. product-loop calls its `council.sh` in steps 4, 7e and 7j. product-loop was built against that council's private predecessor and has not been run end to end against the public version, which names its output files by letter and checks the wording of its input first. Without the council, step 4 records its outside read as skipped, and lite mode skips step 7e unless one of its triggers fires; in full mode, step 7e has no documented path. idea-tournament only offers it as an optional cross-check.
- Timings, token counts and model names quoted inside the skills come from single measurements on the author's machine, dated where they appear.

## Tests and checks

Run them from the repository root. None of them calls a model or the network.

```bash
python3 scripts/check_skills.py
python3 scripts/check_syntax.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s skills/product-loop/tests -v
node --test skills/idea-tournament/tests/pure_block.test.js
```

- [`scripts/check_skills.py`](scripts/check_skills.py) checks each `SKILL.md` front matter (the name matches the folder, a description is present). It fails on home-folder paths, email addresses, common API-key and private-key formats, `__pycache__`, `.DS_Store` and `node_modules`.
- [`scripts/check_syntax.py`](scripts/check_syntax.py) runs `py_compile` on every Python file, `bash -n` on every shell script and `node --check` on every JavaScript file. `tournament.js` has a top-level `return`, as Workflow scripts do, so node checks it inside an async-function wrapper.
- [`test_state.py`](skills/product-loop/tests/test_state.py) has 21 tests for `state.py`: setting up a run, the gate rules, mandatory gates and quotes, the append-only log, staleness after an input changes, file hashing, plan approval, the pre-registration sections and the `ideas.json` contract.
- [`test_codex_round.py`](skills/product-loop/tests/test_codex_round.py) has 11 tests. They run `codex_round.sh` against a fake `codex` command and check the exact flags in each mode, the optional model and effort settings, the MCP server list and its fallback, two refusals, the watchdog stopping a child process, and that the flags match idea-tournament's.
- [`pure_block.test.js`](skills/idea-tournament/tests/pure_block.test.js) has 17 tests for the pure helper block of `tournament.js`: rounds, pairing and byes, judge seats, scoring, standings, novelty, merges, judge-prompt blindness, the Codex command, and the cost table in `SKILL.md` against the code.

Not tested: the agent part of `tournament.js` (only its syntax is checked), tech-teardown's scripts, `skill_everywhere.py`, `blind.py`, `score_intent.py`, and any skill end to end. clear-read's [`references/tests.md`](skills/clear-read/references/tests.md) is a manual test plan, and its "last run" line records the author's own run.

[`.github/workflows/check.yml`](.github/workflows/check.yml) runs the same four commands on every push and pull request.

## Works with

Some steps call skills by other authors, which are not copied here. [`docs/works-with.md`](docs/works-with.md) says which skill in this repository calls each one, and for what.

| Skills | Author | Repository | License |
|---|---|---|---|
| adhd | Udit Akhouri | [UditAkhourii/adhd](https://github.com/UditAkhourii/adhd) | MIT |
| claudex-loop, codex-review, codex-build | Chase AI | [chaseai-yt/claudex-loop](https://github.com/chaseai-yt/claudex-loop) | MIT (LICENSE file) |
| startup-design | Ferdinando Bonsegna | [ferdinandobons/startup-skill](https://github.com/ferdinandobons/startup-skill) | MIT |
| pre-mortem, strategy-red-team | Pawel Huryn | [phuryn/pm-skills](https://github.com/phuryn/pm-skills) | MIT |
| last30days | Matt Van Horn | [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill) | MIT |
| junior-to-senior, last-20-percent | Julius Brussee | [JuliusBrussee/skills](https://github.com/JuliusBrussee/skills) | MIT |
| codebase-design, prototype, to-tickets, implement, grill-me, grilling | Matt Pocock | [mattpocock/skills](https://github.com/mattpocock/skills) | MIT |
| notebooklm | Teng Lin | [teng-lin/notebooklm-py](https://github.com/teng-lin/notebooklm-py) | MIT |

product-loop and idea-tournament also call [blind-council](https://github.com/jorgeados/blind-council), the author's own review council, which has its own repository.

## License

MIT, copyright (c) 2026 Georgios Adosoglou. See [LICENSE](LICENSE). The skills listed under Works with belong to their authors and are not part of this repository.
