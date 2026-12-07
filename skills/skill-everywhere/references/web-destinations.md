# Web destinations

Facts checked on 2026-10-10. When a vendor page has changed, trust the page and update this file.

## claude.ai

- Page: https://claude.ai/customize/skills. Choose Add, then Upload skill, then pick `NAME.zip`. The account scans the upload, then lists the skill with an on/off switch.
- One upload follows the account: claude.ai on the web, the Claude desktop app, and the mobile apps. Claude Code on the Mac keeps reading `~/.claude/skills`, so it needs no upload.
- Upload rules, from Anthropic's skill validator: exactly one `SKILL.md`; frontmatter keys limited to `name`, `description`, `license`, `allowed-tools`, `metadata`, `compatibility`; `name` in lowercase words joined by hyphens, at most 64 characters; `description` at most 1024 characters, without `<` or `>`. `package` moves every other key under `metadata`, in the zip copy only.
- A browser upload needs a tool that can attach a local file to the page's file picker, such as Claude in Chrome's `file_upload`.
- Check it landed: in Claude, the `ListSkills` tool (claude.ai account skills) names it; anywhere else, the skills page shows it.

## Codex web and Claude Code on the web

- A cloud task sees the repository checkout and whatever the environment's setup script installs. Skills on the Mac stay on the Mac.
- Codex reads `.agents/skills` in every folder from the working folder up to the repository root, and `~/.agents/skills` for the user ([OpenAI: Build skills](https://learn.chatgpt.com/docs/build-skills)). Claude Code reads `.claude/skills` in the project.
- Repository route: unzip `cloud-repository.zip` at the repository root, commit `.agents/skills/NAME` and `.claude/skills/NAME`, push a branch, and open a pull request. Every cloud task on that repository then has the skill. Pushing is outward-facing: get the user's yes on the repository and the branch first.
- Environment route: paste all of `cloud-setup.sh` into the cloud environment's setup script, keeping the lines already there. The script checks its own SHA-256 hash, installs into `~/.agents/skills/NAME`, and links `~/.claude/skills/NAME`. Every task in that environment then has the skill.
- Check it landed: start a cloud task and ask it to use the skill by name.

## ChatGPT web

- Standalone skills run in the ChatGPT desktop app, the Codex CLI, and the IDE extension. ChatGPT chat on the web, desktop, and mobile loads skills only when a plugin bundles them (same OpenAI page).
- Plugin route: Codex's built-in `plugin-creator` skill can wrap skills in a plugin. Publishing a plugin is a separate decision for the user; leave `chatgpt_web` at `not supported for standalone skills` unless they choose it.
