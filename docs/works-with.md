# Works with: skills by other authors

The skills in this repository call or name skills that other people wrote. None of those is copied here; install the ones you want from their own repositories. The last row, blind-council, is the author's own skill and has its own repository.

product-loop checks for each of them at every start and resume, and takes a fallback when one is missing. The probes and fallbacks are in [`skills/product-loop/references/tools.md`](../skills/product-loop/references/tools.md).

Licenses come from the GitHub API (`gh api repos/OWNER/NAME`, field `license.spdx_id`) and authors from the owners' GitHub profiles, both read on 2026-12-06. Check the repository before you rely on a license.

| Skill | Author | Repository | License | Used by |
|---|---|---|---|---|
| adhd | Udit Akhouri | [UditAkhourii/adhd](https://github.com/UditAkhourii/adhd/tree/main/skills/adhd) | MIT | idea-tournament step 3, which runs it to get ideas from a problem statement; product-loop step 2 |
| claudex-loop | Chase AI | [chaseai-yt/claudex-loop](https://github.com/chaseai-yt/claudex-loop/tree/main/skills/claudex-loop) | MIT, from the repository's LICENSE file (note 1) | product-loop step 7a, which reads its Phase 1 interview method in place; loop-router, which can leave a task to it |
| codex-review | Chase AI | [chaseai-yt/claudex-loop](https://github.com/chaseai-yt/claudex-loop/tree/main/skills/codex-review) | MIT, from the repository's LICENSE file (note 1) | product-loop's `codex_round.sh`, which copies its read-only Codex flags; loop-router, which suggests it for a plan that is already settled |
| codex-build | Chase AI | [chaseai-yt/claudex-loop](https://github.com/chaseai-yt/claudex-loop/tree/main/skills/codex-build) | MIT, from the repository's LICENSE file (note 1) | product-loop step 7i, which copies its builder-check brief, and step 8, which hands the plan to it |
| startup-design | Ferdinando Bonsegna | [ferdinandobons/startup-skill](https://github.com/ferdinandobons/startup-skill/tree/main/startup-design) | MIT | product-loop step 5, which reads its competitor-research briefs in place; tech-teardown, which fills one field of its competitor research |
| pre-mortem | Pawel Huryn | [phuryn/pm-skills](https://github.com/phuryn/pm-skills/tree/main/pm-execution/skills/pre-mortem) | MIT | product-loop step 4 |
| strategy-red-team | Pawel Huryn | [phuryn/pm-skills](https://github.com/phuryn/pm-skills/tree/main/pm-execution/skills/strategy-red-team) | MIT | product-loop step 4 |
| last30days | Matt Van Horn | [mvanhorn/last30days-skill](https://github.com/mvanhorn/last30days-skill/tree/main/skills/last30days) | MIT | product-loop step 1; idea-tournament step 2, which offers it when there are no ideas yet and the evidence is thin |
| junior-to-senior | Julius Brussee | [JuliusBrussee/skills](https://github.com/JuliusBrussee/skills/tree/main/skills/junior-to-senior) | MIT | product-loop step 7g |
| last-20-percent | Julius Brussee | [JuliusBrussee/skills](https://github.com/JuliusBrussee/skills/tree/main/skills/last-20-percent) | MIT | product-loop step 7b |
| codebase-design | Matt Pocock | [mattpocock/skills](https://github.com/mattpocock/skills/tree/main/skills/engineering/codebase-design) | MIT | product-loop step 7c, which reads its Design It Twice method in place |
| prototype | Matt Pocock | [mattpocock/skills](https://github.com/mattpocock/skills/tree/main/skills/engineering/prototype) | MIT | product-loop step 7h |
| to-tickets, implement, setup-matt-pocock-skills | Matt Pocock | [mattpocock/skills](https://github.com/mattpocock/skills/tree/main/skills/engineering) | MIT | product-loop step 8, which prints these commands for the user to type |
| grill-me, grilling | Matt Pocock | [mattpocock/skills](https://github.com/mattpocock/skills/tree/main/skills/productivity) | MIT | the interview that codex-rethink-grill and ask-codex-while-grill pause |
| notebooklm | Teng Lin | [teng-lin/notebooklm-py](https://github.com/teng-lin/notebooklm-py) | MIT | product-loop step 6, optional |
| deep-research | Anthropic (note 2) | not confirmed | not confirmed | product-loop step 1 at `research=deep`, optional |
| blind-council | the author of this repository (note 3) | [jorgeados/blind-council](https://github.com/jorgeados/blind-council) | MIT | idea-tournament step 8, as an optional cross-check; product-loop steps 4 and 7e, and the fallback review in step 7j |

Notes:

1. For chaseai-yt/claudex-loop, the GitHub API reports the license as `NOASSERTION`. The repository's `LICENSE` file is the MIT License text with the line "Copyright (c) 2026 Chase AI".
2. product-loop looks for deep-research as `anthropic-skills:deep-research` in the session's skill list. It comes with a plugin of the Claude desktop app. No public repository for it could be confirmed, so its license is not confirmed either.
3. blind-council puts one document or question to Codex, Gemini and Claude seats that are not told who wrote it. It is the author's own skill, in its own repository. product-loop calls its `council.sh` in steps 4, 7e and 7j and expects it in `~/.claude/skills/blind-council/`. Without it, step 4 records its outside read as skipped, and lite mode skips step 7e unless one of its triggers fires. In full mode, step 7e has no documented path without it.

product-loop's own `SKILL.md` also lists, under Sources, the published methods it adapts in its own words (BMAD-METHOD, Compound Engineering, gstack, GitHub Spec Kit, Superpowers and others), each with a link.
