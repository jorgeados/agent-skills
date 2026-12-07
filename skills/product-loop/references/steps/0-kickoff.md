# Step 0 — Kickoff

_Read when 0 runs, runs again, or is imported._

**Goal.** One batch of answers that fixes the problem, the entry, the field, the stage, the constraints, the consent, the mode and the depth. Then a run folder holding STATE.md.

**Runner and fallback.** product-loop and `state.py init`. No fallback: without python3, stop.

## Procedure

1. **Pre-flight.** When the skill fired without being typed, run the four tests under Route first in SKILL.md before anything else.
2. **Ask one batch**, covering only what the arguments leave open:
   - the problem in one sentence, who has it, and what "done" means;
   - the entry: `problem` or `idea`. With an idea, also the field: `open` (recommended: challengers are generated and the idea competes with them) or `solo` (the idea alone, checked against prior art);
   - the stage: `pre-product` (no users yet), `users`, or `paying`;
   - the constraints, one per line, with `HARD:` in front of each one that must hold;
   - the stakes-test result (SKILL.md, Modes), with your recommended mode and research depth;
   - consent, in three parts, which fill the Consent line: may idea and plan text go to OpenAI (Codex) and Google (Gemini)? May searches go to the hosted servers (Exa, alphaXiv, Hugging Face, OpenAlex, DeepWiki)? Is the idea confidential, so searches keep its wording out and every send to another lab asks first? `references/tools.md` (Consent) says what each "no" changes;
   - the builder preference: codex-build, cursor-build, claude, or decide at hand-off;
   - in lite, the reductions from the lite table in SKILL.md, each with its reason;
   - the totals table below, with the cost line under it.
3. **Separate the problem from the idea.** Write the problem behind the idea into the Brief. Keep the idea itself in the Brief's slot `Idea (withheld from step 1–2 subagents)`. Steps 1 and 2 never see it; it enters later as U01.
4. **Constraints.** Write `## Constraints` in idea-tournament's format: one constraint per line, `HARD:` in front of each must-hold line. With none, write `none stated`.
5. **Slug.** 3 to 5 kebab-case words from the problem, such as `deposit-disputes-uk`. If `./product-loop/<slug>/` exists, offer to resume it or to start `<slug>-2`.
6. **Git.** If the current folder is a git repository, offer one `.gitignore` line, `product-loop/`. Write it only on a yes.
7. **Create the run:**

   ```bash
   python3 -I ~/.claude/skills/product-loop/scripts/state.py init ./product-loop/<slug> --slug <slug> \
     --mode <full|lite> --entry <problem|idea> --research <light|standard|deep> \
     --field <open|solo> --confirm <gates|each> [--until <id>] [--confidential]
   ```

   Then, with the Edit tool: fill the Brief, the Stage and the Builder on the Mode line, the Consent line and the Constraints. Add Decisions lines for the field choice and for each lite reduction. Probe the tools (`references/tools.md`) and write the Tools line.
8. **Record the gate** (below).

## Totals table

Show this in the batch.

| Mode | Agent time | Your time |
|---|---|---|
| full | about 6 to 11 h over 2 to 4 sessions, plus 3 to 10 days for the demand test | about 3 to 5 h, plus 2 to 4 h of outreach |
| lite | about 2.5 to 5 h over 2 sessions, plus the test | about 1.5 to 3 h, plus the outreach |

All figures are estimates; nobody has timed a full run, and each gate line's `took=` replaces them over time. The cost line under the table says: "last30days may use hosted keys you already configured. Paid lookups stay out."

## Done when

`state.py check <run> --exit 0` passes: the Brief, the Mode line with its Stage, the Consent line and the Constraints hold no `TODO`, and the slug is valid.

## Checkpoint

Mandatory. Ask the batch and end your turn. The arguments count as the answer only when they answer every item of the batch. Later mandatory gates need the user's answer to their own question; state.py refuses this kickoff answer there.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 0 --status passed --by human \
  --quote "<the user's answer>" --note "kickoff: <mode>, research <depth>, entry <entry>, field <field>"
```

**Cost:** about 5 min of agent time and 5 to 10 min of the user's.
