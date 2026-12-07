# Step 7k — Sign-off

_Read when 7k runs, runs again, or is imported._

**Goal.** The user signs off the exact PLAN.md that was approved, in their own words.

**Runner and fallback.** The user. No fallback.

## Procedure

1. Show:
   - the PLAN.md path and its two banner lines;
   - 3 bullets on what the loop changed;
   - the number of review rounds;
   - the demand verdict;
   - the degradations;
   - the approved hash's first 12 characters.
2. Ask: "Sign off PLAN.md (sha256 <h12>) for building?"
3. End your turn. Record the user's next words as the quote.

## Done when

`state.py check <run> --exit 7k` passes for the record.

## Checkpoint

Mandatory. The quote must be the user's answer to the sign-off question; state.py refuses the kickoff answer.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 7k --status passed --by human \
  --quote "<the user's words>" --note "signed off PLAN.md <h12>"
```

**Cost:** about 5 min, with step 8 about 10 to 15 min of agent time and 10 min of the user's.
