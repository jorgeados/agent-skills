# Step 5 — Competitors

_Read when 5 runs, runs again, or is imported._

**Goal.** `competitor-landscape.md`: today's rivals to the pick, what they charge, where they are heading, where their users hurt, and what they run on, with every claim linked and dated.

**Runner and fallback.** startup-design's wave-2 agent briefs, read in place; tech-teardown through the Skill tool; a fresh verifier. Without startup-design's files: an inline minimal competitor brief, the profile fields plus the matrix (`degraded=startup-design:inline`). Without tech-teardown: Tech stack signals from B1's research only, graded weak, and `not assessed: <reason>` in the matrix.

## Procedure

1. **Read the method in place.** Run the pointer check (`references/tools.md`), then read these two files where they live: `~/.claude/skills/startup-design/references/research-principles.md` and `~/.claude/skills/startup-design/references/research-wave-2-competitors.md`.
2. **Configuration.**
   - full mode: Standard (agents B1, B2 and B3); at `research=deep`, also B4 from `~/.claude/skills/startup-design/references/research-scaling.md`;
   - lite mode or `research=light`: Light (B1, plus one agent for B2 and B3 merged).
3. **Fill each agent's brief** from its template:
   - the product description is the pick's pitch;
   - "Market context from Wave 1" becomes the evidence summary plus the pick's nearest products from `prior-art.json`;
   - every `Save to:` path becomes `<run>/competitors/raw/<file>`;
   - append the competitive pack, the firewall and the freshness rows from `references/research-packs.md`;
   - company search is Exa `web_search_exa` with `category:company` in the query;
   - add: "Skip Crunchbase, Similarweb, BuiltWith, Wappalyzer and any paid or login-walled source. Take funding and traffic from free public pages: press releases, the company's own site, news.";
   - end with "Write your file, then return at most 150 words and the path."

   Spawn the agents in parallel, as fresh subagents.
4. **Rank** the direct rivals by threat: closeness first (their distance in prior-art.json), then traction.
5. **Teardowns.** Invoke tech-teardown with args `<domain1> <domain2> <domain3> run="<run>"` on the top 3 rivals (lite or `research=light`: the top 1; `research=deep`: the top 5). Add any rival whose architecture is its differentiator: real-time sync, offline use, on-device AI, or a data network effect.
6. **Stack signals.** Paste each teardown's Tech stack signals paragraph into that rival's B1 profile. Every other rival gets `not assessed: <reason>`.
7. **Write `competitor-landscape.md`** from `references/templates/competitor-landscape.md`.
8. **Verify.** A fresh subagent reads `~/.claude/skills/startup-design/references/verification-agent.md` and applies, to `competitor-landscape.md` only, its checks 2 (internal contradictions, also against `demand.md` and `evidence.md`), 4 (data gaps declared), 6 (stale data, judged by the freshness windows in `references/research-packs.md` instead of 18 months) and 7 (duplicate sources), plus the firewall's two-source rule and a link and a date on every claim. Its other checks (data labels, confidence ratings, Red and Yellow flags, and the startup-design phase checks) do not apply to this file. It writes `raw/competitors-verifier.md` in that file's report format, with the line `Critical issues: <n>`. Fix the critical issues, or show them to the user.
9. **Contradictions.** Show the user every entry under `## Contradictions with demand.md` before step 7 starts. A free rival doing the pick's job may change the verdict.

## Done when

`state.py check <run> --exit 5` passes (`state.py explain 5`). Critical issues the user accepts need the user's words on the record.

## Checkpoint

None, beyond showing the contradictions.

## Record

```bash
python3 -I ~/.claude/skills/product-loop/scripts/state.py record <run> --step 5 --status passed --by claude \
  --note "<n> rivals, <n> teardowns" [--set degraded=startup-design:inline]
```

**Cost:** full 25 to 60 min; lite 10 to 25 min. Each teardown's scripts take 2 to 6 min.
