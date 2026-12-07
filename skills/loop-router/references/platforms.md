# Host compatibility and installation

`SKILL.md` uses the shared `name` and `description` fields, plain instructions, and relative references. It has no mandatory CLI, model, plugin, hook, or agent framework. `agents/openai.yaml` supplies optional Codex presentation metadata. Automatic selection is enabled by default; selection is contextual, not guaranteed on every prompt.

## Invocation

| Host | Explicit use | Local discovery |
| --- | --- | --- |
| Codex | Mention `$loop-router` or select the skill in the host's skill picker. | The current documented user directory is `~/.agents/skills/`; this desktop setup also exposes `~/.codex/skills/`. |
| Claude Code | `/loop-router` followed by the task, or ask to use loop-router. | Personal skills under `~/.claude/skills/`. |
| Cursor | Ask “Use loop-router for this task” or select it through the available skill UI. | `~/.agents/skills/` and `~/.cursor/skills/`, plus documented Claude/Codex compatibility locations. |

For another machine, copy the entire skill directory, including references, into an appropriate discoverable location. Keep one editable source and link discovery paths where supported; avoid independently edited copies. Local installation does not install the skill on remote machines or cloud agents. If a newly added skill is absent from the picker, reload or start a fresh session and check discovery.

## Execution capabilities

Use the tools exposed by the active host. Check availability before selecting an independent reviewer, parallel agents, a persistent runner, or a particular model. Role separation can run sequentially on every host. Report the loss of independence when a fresh evaluator context is unavailable.

Native goal commands, timers, hooks, agent teams, and named review commands are optional facilities. Verify their existence and contract before using them; names from a video are not portable APIs. This skill does not create a native Codex goal unless the user explicitly requests one, or a scheduled/background run unless requested. Do not launch another agent CLI to evade the current host's delegation or permission limits.

When the task already uses a test-first, review, or spec-queue workflow, let that workflow execute its stages. This router chooses loop structure and fills a missing stage only where useful. It has no dependency on particular skills such as `loop-factory`, `tdd`, or `blind-council`; consult installed skills only when their actual scope fits.

## Sources

Packaging and discovery checked on 2026-09-05 against [OpenAI's skill documentation](https://learn.chatgpt.com/docs/build-skills), [Claude Code's skill documentation](https://code.claude.com/docs/en/skills), and [Cursor's skill documentation](https://cursor.com/docs/skills). Check current official guidance when changing host integration.

The five-pattern vocabulary comes from the user-supplied transcript of [All The Types Of Claude Loops Explained In 13 Minutes](https://www.youtube.com/watch?v=8wsM0euQOvc): fixed-goal at 01:40, learning at 04:56, multi-agent review at 07:04, verification at 09:27, and workflow improvement at 11:25. The no-loop option, selection rules, budgets, and evidence requirements are design choices for this skill. Product claims and named commands from the transcript are not assumed to be verified host capabilities.
