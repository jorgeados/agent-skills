# Step 7c — Core interface

_Read when 7c runs, runs again, or is imported._

**Goal.** The interface of the module that carries the magic moment, chosen from radically different designs: written into PLAN.md section 7 and `work/interface.md`.

**Runner and fallback.** codebase-design's Design It Twice method, read in place. When its files are missing, ask 3 fresh subagents for the three most different interfaces under the constraints below, and record `degraded=codebase-design:inline`.

## Procedure

1. Read `~/.claude/skills/codebase-design/DESIGN-IT-TWICE.md` and the Glossary in `~/.claude/skills/codebase-design/SKILL.md`.
2. Frame the constraints from PLAN.md sections 3 to 5, and the dependency categories from `~/.claude/skills/codebase-design/DEEPENING.md`.
3. Spawn 3 or 4 fresh subagents, one per constraint: minimal interface; maximum flexibility; common caller first; ports and adapters. Each writes `work/interface-<n>.md` and returns at most 150 words and the path.
4. Compare the designs by depth, locality and seam placement. Recommend one; a hybrid is allowed. Ask the user to confirm or override, and end your turn.
5. Write `work/interface.md`; the log section `## Design It Twice` in PLAN-REVIEW-LOG.md; and the core module interface in PLAN.md section 7: types, invariants, error modes, and a usage example on the magic-moment path.

## Done when

`state.py check <run> --exit 7c` passes: the `## Design It Twice` log section is filled.

## Checkpoint

The user confirms the interface.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7c --status passed --by claude \
  --note "interface: <chosen design>"
# full mode, when the constraints dictate the interface:
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7c --status skipped --by claude \
  --note "constraints dictate the interface: <why>"
# lite mode:
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7c --status skipped --by claude \
  --set size=lite --note "lite: no SDK, API or plugin surface; no single module carries the magic moment"
```

**Cost:** 10 to 25 min of agent time; 5 to 10 min of the user's.
