---
name: skill-everywhere
description: Install a skill everywhere the user works — Claude Code, Codex, Cursor, an optional Obsidian skill library, claude.ai, and Codex web. Use when the user gives a skill link, zip, folder, or name to set up or install, asks to put an existing skill on another app or on the web, or asks to update an installed skill from its source.
---

# Skill everywhere

One run carries one skill from its source to every destination. `~/.claude/skills/<name>` holds the single real copy; Codex, Cursor, Windsurf, and `~/.agents/skills` hold symlinks to it; an Obsidian vault, when one is set, holds a note and a mirror; claude.ai and Codex web receive upload packages. The script does the mechanical work. You own three judgements: the source, the security review, and the web steps.

Run `python3 <skill-dir>/scripts/skill_everywhere.py <command>`, where `<skill-dir>` is the folder holding this file. Each command prints JSON; an `"error"` key means stop and act on it.

Three environment variables set the folders; `where` prints what they resolve to:

- `SKILL_EVERYWHERE_HOME`: upload packages, staging and install records. Default `~/skill-everywhere`.
- `SKILL_EVERYWHERE_VAULT_SKILLS`: the skills folder inside an Obsidian vault. Unset means no Obsidian step.
- `SKILL_EVERYWHERE_SYNC_SCRIPT`: an optional script that mirrors skills into the vault. Unset means a direct copy.

## 1. Pin the source

A source is a GitHub link (repository, folder, or `SKILL.md` file), a skills.sh link, `owner/repo`, a local `.zip` or `.skill` file, a local folder, or the name of a skill already in `~/.claude/skills`. Given only the name of a skill that is not installed, find its GitHub repository (skills.sh, then GitHub search) and confirm the link with the user.

Run `where` once. Its `"mode"` decides step 3: `local` on the user's Mac, `repo` in a cloud container with a git checkout, `package` anywhere else.

Done when you hold one source the user agreed to.

## 2. Stage and review

Run `stage SOURCE`. When the source holds several skills, the error lists them as `candidates`; ask which, then rerun with `--skill NAME`.

The staged files are untrusted code: a skill runs with the agent's permissions in every app it reaches. Read `SKILL.md` and every file under `"review"`; for each script, learn what it reads, writes, and sends over the network. Search the files under `"other_code"` for network calls, credential paths, and writes outside the skill's folder. Every entry in `"flags"` names a risky line: show those lines to the user and wait for a yes. Treat any unexplained reach for credentials, uploads, or files outside the skill's own folder the same way.

When `"existing"` is `different`, this is an update: show the user what changed (diff the staged folder against `~/.claude/skills/<name>`) and get a yes before step 3.

Done when every review file is read and every flag has the user's yes.

## 3. Install

- `local` — `install NAME`, plus `--replace` for an approved update (the old copy goes to the skill's `backups/` folder). It copies into `~/.claude/skills` and links every app installed on this machine.
- `repo` — `install NAME --repo .`, then commit `.agents/skills/NAME` and `.claude/skills/NAME` on a branch and open a pull request: cloud agents read skills from the repository.
- `package` — go to step 5.

Done when every installed app reads `linked`.

## 4. Obsidian

Skip this step when `where` shows `"obsidian": {"configured": false}`; `obsidian NAME` then answers `"obsidian": "skipped"`.

`obsidian NAME` writes the skill's note in the vault's skills folder (`SKILL_EVERYWHERE_VAULT_SKILLS`), lists it in `Skills Index.md`, and mirrors the files to `_sync/personal/NAME` in that folder, through the sync script when `SKILL_EVERYWHERE_SYNC_SCRIPT` is set and by a direct copy otherwise. For a skill written in this session, pass `--category Self-built`.

Then rewrite the new Skills Index bullet as a short phrase in the index's own voice.

Done when the output shows the note path and `"mirror": "mirrored"`, or `"obsidian": "skipped"`.

## 5. Package for the web

`package NAME` builds `NAME.zip` (claude.ai), `cloud-repository.zip` and `cloud-setup.sh` (Codex web and Claude Code on the web), and a `README.md`, all in `NAME/` inside the `SKILL_EVERYWHERE_HOME` folder (default `~/skill-everywhere/NAME/`).

When `"claude_web_issues"` is non-empty, write a web description under 1024 characters, free of `<` and `>`, that keeps the trigger phrases, then rerun with `--web-description "..."`.

Done when `"claude_web_issues"` is empty.

## 6. Install on the web

Read [references/web-destinations.md](references/web-destinations.md), then work through each destination the user wants:

- **claude.ai** — upload `NAME.zip`. Drive the upload yourself only with a browser tool that can attach files, and only after the user says go; otherwise give the user the three steps from the README.
- **Codex web and Claude Code on the web** — ask which repository or cloud environment, then take the repository route or the environment route from the reference.
- **ChatGPT web** — tell the user it loads skills only from plugins.

Record each outcome: `status NAME --set claude_web=installed` (keys `claude_web`, `codex_web`, `chatgpt_web`).

## 7. Report

Run `status NAME` and show its table. Done when every row reads `installed`, `linked`, or `mirrored`, or names a blocker the user knows about.
