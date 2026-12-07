# Step 2 — Ideas

_Read when 2 runs, runs again, or is imported._

**Goal.** `ideas.json` and `ideas.md`: a wide field of ideas generated from the problem evidence, plus the user's own idea as U01.

**Runner and fallback.** adhd, through the Skill tool. Without adhd: the user supplies an `ideas.json` in the shared contract shape, or an inline pass with the user's OK, which loses adhd's isolation: `degraded=adhd:<how>`.

## Procedure

1. **Solo field.** With `Field: solo` on the Mode line, record step 2 `skipped` (below), quoting the user's kickoff answer, with the note `field=solo`. Step 3 writes `ideas.json`. Stop here.
2. **Run adhd** with the Skill tool and these args: `run="<run>" frames=<k> n=<N> <the problem statement from the Brief>`. Full mode: `frames=5 n=6`; lite: `frames=3 n=3`. adhd reads `evidence.md`, strips solutions from it, runs its isolated branches, saves both files and runs its own Save check. Never pass the Idea slot.
3. **Add U01** when the Brief's Idea slot holds an idea. U01 enters only now because people shown example solutions fixate on them (Wadinambiarachchi et al., CHI 2024, [arXiv 2403.11164](https://arxiv.org/abs/2403.11164)).
   1. Write `work/u01.json` with the Write tool: `{"title": "<short title>", "pitch": "<one sentence>", "basis": {"type": "argument", "text": "<the user's reason>", "links": []}}`. When an evidence item backs the idea, use type `evidence` with that item's text and link.
   2. Append it, with the pool's median score on each axis:

      ```bash
      python3 -I - "<run>/ideas.json" "<run>/work/u01.json" <<'PY'
      import json, statistics, sys
      ideas_path, u_path = sys.argv[1], sys.argv[2]
      ideas, u = json.load(open(ideas_path)), json.load(open(u_path))
      if any(x.get("id") == "U01" for x in ideas):
          sys.exit("U01 is already in ideas.json")
      s = {k: statistics.median(x["scores"][k] for x in ideas) for k in ("novelty", "viability", "fit")}
      s["weighted"] = round(0.35 * s["novelty"] + 0.40 * s["viability"] + 0.25 * s["fit"], 2)
      ideas.append({"id": "U01", "title": u["title"], "pitch": u["pitch"], "frame": "user", "basis": u["basis"],
                    "scores": s, "cluster": "user", "deepened": False})
      json.dump(ideas, open(ideas_path, "w"), indent=1, ensure_ascii=False)
      print("U01 appended; scores", s)
      PY
      ```

   3. Add the same idea to `ideas.md` under a cluster headed `user`.
4. **Validate** the shared contract: `state.py validate <run> ideas.json`. adhd's own Save check flags U01, because its IDs match `I` plus digits; run that check only on adhd's file, before U01 is added.

## Done when

`state.py check <run> --exit 2` passes (`state.py explain 2` prints the bars). When it counts too few ideas, offer: run adhd again with `n=` one higher (adhd archives the old files), or accept the smaller pool, recorded `waived` with the user's words.

## Checkpoint

None. A skip needs the user's words.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 2 --status passed --by claude \
  --note "adhd <k>x<N>: <n> ideas, <n> frames; U01 <added|none>"
# solo field:
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 2 --status skipped --by human \
  --quote "<the user's kickoff answer>" --note "field=solo"
```

**Cost:** full 10 to 20 min and more than 200,000 output tokens (adhd's own figure); lite 4 to 8 min.
