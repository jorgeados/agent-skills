# Step 7i — Lint and builder check

_Read when 7i runs, runs again, or is imported._

**Goal.** A builder with no session context can build from PLAN.md: a fresh reader lists only the questions it would still need answered, every question gets an answer in the plan, and `builder-check.md` records the check against PLAN.md's hash. Adapted from Superpowers' builder check through codex-build's brief (MIT): https://github.com/obra/superpowers/blob/HEAD/skills/brainstorming/builder-check-prompt.md

**Runner and fallback.** A fresh subagent reads the plan; in full mode with codex-build as the builder, Codex reads it too. Without the Agent tool, headless `claude -p` (step 4). Each reader changes nothing and gives its questions as its reply.

## Procedure

1. **Lint.** Run `state.py lint-plan <run>` and fix what it lists, until it prints OK.
2. **Brief.** Pointer check: codex-build's SKILL.md contains `**Builder check.**`. Copy its brief word for word, so one text serves both skills:

   ```bash
   grep -m1 '^ *> You are the engineer who will build' ~/.claude/skills/codex-build/SKILL.md | sed 's/^ *> //'
   ```

   Fill it in: the spec is `<run>/PLAN.md`; the repo root is `<run>`. Add one line: "No code exists yet; this folder holds the plan, golden artifacts, spike and research files." Save it as `work/builder-check-brief.md`. When the pointer check fails, write a brief with the same content and record `degraded=codex-build:inline`.
3. **Write guard, before.** Snapshot the run and hash its files:

   ```bash
   rsync -a --exclude .history --exclude .codex --exclude .state.lock "<run>/" "<run>/.history/guard-<YYYYMMDD-HHMM>/"
   find "<run>" -type f -not -path '*/.history/*' -not -path '*/.codex/*' -not -name .state.lock -exec shasum {} + | sort -k2 \
     > "<run>/.history/guard-<YYYYMMDD-HHMM>-before.txt"
   ```

4. **Readers.**
   - Always: a fresh subagent gets only the brief, and replies with its questions or `NONE`.
   - Full mode, when the builder is codex-build: also run, in the background, `~/.claude/skills/product-loop/scripts/codex_round.sh once <run> work/builder-check-brief.md .codex/builder-check.txt`.
   - Without the Agent tool, run from the run folder: `perl -e 'alarm 600; exec @ARGV' claude -p --model opus --tools Read,Grep,Glob --safe-mode --restricted --setting-sources "" --strict-mcp-config --disable-slash-commands --permission-mode dontAsk --no-session-persistence < work/builder-check-brief.md > .codex/builder-check-claude.txt`.

   Replies go under `.codex/`, which the write guard leaves out.
5. **Write guard, after.** Hash again into `...-after.txt` with the same `find` command, and `diff` the two lists. Restore any file a reader changed, and delete any file it added, from the snapshot; tell the user.
6. **Answers.** One round. Each question gets one answer:
   - from the run files;
   - Claude's call, marked _(Claude's call)_, when any sensible builder would choose the same;
   - the user's: ask all such questions in one message, highest stakes first, list your own calls there so the user can overrule them, and end your turn.

   Write each answer into the section it affects, and into section 16 when it fits nowhere else.
7. **Record.** Append a section to `builder-check.md` (create it from `references/templates/builder-check.md` the first time):
   - the heading `## PLAN.md, <YYYY-MM-DD>`, which codex-build and to-tickets look for;
   - `Checked: sha256 <h12 before the answers>`;
   - `After answers: sha256 <h12 after>` (`state.py hash <run> PLAN.md` prints both forms);
   - `Readers: <list>`;
   - each question with its answer and who answered it, or the single line `NONE`;
   - `High-cost open: 0`;
   - last, `Spec hash: <the output of git hash-object <run>/PLAN.md>`, taken after the last edit. codex-build and to-tickets skip their own builder check when the spec's current hash is named there.

   Then keep the checked version for step 7j's delta check: `cp <run>/PLAN.md <run>/.history/PLAN-checked-<h12 after>.md`.

## Done when

`state.py check <run> --exit 7i` passes: lint-plan is clean, builder-check.md names the current PLAN.md hash, and High-cost open is 0.

## Checkpoint

Only the questions the user alone can answer. Skipping the builder check needs the user's words, and moves it to step 7j: on APPROVED, its delta check then reads the whole plan.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7i --status passed --by claude \
  --note "<n> questions (<n> run files, <n> Claude's call, <n> user); readers <list>"
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7i --status skipped --by human \
  --quote "<the user's words>" --note "builder check moved to 7j"
```

**Cost:** 10 to 30 min of agent time; 5 to 15 min of the user's.
