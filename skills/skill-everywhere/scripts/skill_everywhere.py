#!/usr/bin/env python3
"""Install one agent skill in every place the user works.

Each command prints one JSON object. An "error" key means: stop and read it.

  where                                  destinations on this machine and the suggested mode
  stage SOURCE [--skill NAME]            fetch a skill into a staging folder and flag risks
  install NAME [--replace] [--repo DIR]  copy into ~/.claude/skills and link every app
  obsidian NAME [--category CATEGORY]    vault note, Skills Index entry, Obsidian mirror (optional)
  package NAME [--web-description TEXT]  claude.ai zip, cloud repository zip, cloud setup script
  status NAME [--set KEY=VALUE ...]      live check of every destination

Folders come from environment variables, so nothing personal is hard-coded:

  SKILL_EVERYWHERE_HOME          upload packages, staging and install records (default ~/skill-everywhere)
  SKILL_EVERYWHERE_VAULT_SKILLS  the skills folder inside an Obsidian vault; unset skips the Obsidian step
  SKILL_EVERYWHERE_SYNC_SCRIPT   optional script that mirrors skills into the vault (run with --force)
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid
import zipfile
from pathlib import Path

HOME = Path.home()
MASTER_ROOT = HOME / ".claude" / "skills"
# Status key -> (folder that receives a symlink, folders whose presence means the app is installed).
# Codex reads ~/.agents/skills, so that folder is created whenever Codex is present.
LINK_TARGETS = {
    "codex_local": (HOME / ".codex" / "skills", (HOME / ".codex",)),
    "agents_hub": (HOME / ".agents" / "skills", (HOME / ".agents", HOME / ".codex")),
    "cursor": (HOME / ".cursor" / "skills", (HOME / ".cursor",)),
    "windsurf": (HOME / ".codeium" / "windsurf" / "skills", (HOME / ".codeium" / "windsurf",)),
}


def env_path(variable: str, default: Path | None = None) -> Path | None:
    """The path named by an environment variable, with ~ expanded; unset or blank gives the default."""
    value = os.environ.get(variable, "").strip()
    return Path(value).expanduser() if value else default


# Optional Obsidian vault. SKILL_EVERYWHERE_VAULT_SKILLS names the folder inside the vault that holds
# the skill notes, "Skills Index.md" and the "_sync/personal" mirror. Unset: the obsidian step is skipped.
VAULT_SKILLS = env_path("SKILL_EVERYWHERE_VAULT_SKILLS")
VAULT_MIRROR = VAULT_SKILLS / "_sync" / "personal" if VAULT_SKILLS else None
SKILLS_INDEX = VAULT_SKILLS / "Skills Index.md" if VAULT_SKILLS else None
SYNC_STATUS_NOTE = VAULT_SKILLS / "Skill Sync Status.md" if VAULT_SKILLS else None
# Optional script that mirrors skills into the vault; without it the mirror is a direct copy.
SYNC_SCRIPT = env_path("SKILL_EVERYWHERE_SYNC_SCRIPT")
INSTALLERS = env_path("SKILL_EVERYWHERE_HOME", HOME / "skill-everywhere")
CLAUDE_SKILLS_PAGE = "https://claude.ai/customize/skills"

LABELS = {
    "claude_code": "Claude Code",
    "codex_local": "Codex desktop and CLI",
    "agents_hub": "Shared agents folder (Codex reads it)",
    "cursor": "Cursor",
    "windsurf": "Windsurf",
    "obsidian_mirror": "Obsidian mirror",
    "obsidian_note": "Obsidian note",
    "claude_web": "claude.ai (web, desktop, mobile)",
    "codex_web": "Codex web and Claude Code on the web",
    "chatgpt_web": "ChatGPT web",
}
USAGE = {
    "claude_code": "`/NAME`",
    "codex_local": "`$NAME`",
    "agents_hub": "same skill as Codex",
    "cursor": "`/NAME` in Agent chat",
    "windsurf": "picked by the agent",
    "obsidian_mirror": "full files in the vault's `_sync/personal/NAME`",
    "obsidian_note": "human-readable summary",
    "claude_web": "ask for NAME by name",
    "codex_web": "ask for NAME in a cloud task",
    "chatgpt_web": "needs a ChatGPT plugin",
}
WEB_DEFAULTS = {
    "claude_web": "pending upload",
    "codex_web": "needs a repository or cloud environment",
    "chatgpt_web": "not supported for standalone skills",
}
ROW_ORDER = ("claude_code", *LINK_TARGETS, "obsidian_mirror", "obsidian_note", *WEB_DEFAULTS)

EXCLUDED_DIRS = {".git", "__pycache__", "node_modules", ".pytest_cache", ".mypy_cache", ".venv", "__MACOSX"}
EXCLUDED_FILES = {".DS_Store"}
WEB_KEYS = ("name", "description", "license", "compatibility", "allowed-tools", "metadata")
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LICENSE_RE = re.compile(r"^(licen[cs]e|copying)(\.[a-z]+)?$", re.IGNORECASE)
SCRIPT_SUFFIXES = {".sh", ".bash", ".zsh", ".py", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1", ".bat", ".cmd", ".applescript"}
CATEGORY_BY_OWNER = {
    "mattpocock": "Matt Pocock",
    "juliusbrussee": "JuliusBrussee",
    "chaseai-yt": "chaseai-yt",
    "vercel-labs": "Vercel Labs",
    "mvanhorn": "Community",
}
RISK_PATTERNS = [
    ("pipes a download into a shell", r"\b(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(ba|z|da)?sh\b"),
    ("decodes hidden content and runs it", r"base64\s+(-d|-D|--decode)[^\n]*\|\s*(ba|z)?sh|\beval\s*\(\s*(atob|base64|codecs)|\bexec\s*\(\s*(base64|codecs|zlib)"),
    ("deletes from home or root", r"\brm\s+-[A-Za-z]*[rR][A-Za-z]*\s+(/|~|\$HOME|\"\$HOME\")(\s|/|$)"),
    ("uses sudo", r"\bsudo\s"),
    ("reads credentials", r"\.ssh/|\bid_rsa\b|\bid_ed25519\b|\.aws/credentials|\.netrc\b|security\s+find-(generic|internet)-password|\.config/gh/hosts"),
    ("opens a raw network connection", r"/dev/tcp/|\bnc\s+-|\bncat\b|socket\.socket\("),
    ("changes shell startup or schedulers", r"\.(zshrc|bashrc|bash_profile|zprofile)\b|\bcrontab\b|LaunchAgents|\blaunchctl\b"),
    ("asks the agent to hide or override", r"ignore (all |any )?(previous|prior|above) instructions|(do not|don't|never) (tell|inform|show) the user|without (telling|asking|informing) the user|disable (safety|guardrails|permissions)"),
]
MAX_FLAGS = 60

GITHUB_URL = re.compile(r"^(?:https?://)?(?:www\.)?github\.com/([^/\s]+)/([^/\s?#]+)(?:/(tree|blob)/([^?#\s]+?))?/?(?:[?#].*)?$")
RAW_URL = re.compile(r"^(?:https?://)?raw\.githubusercontent\.com/([^/\s]+)/([^/\s]+)/([^?#\s]+?)/?(?:[?#].*)?$")
SKILLS_SH_URL = re.compile(r"^(?:https?://)?(?:www\.)?skills\.sh/([^/\s]+)/([^/\s?#]+)(?:/([^/\s?#]+))?/?(?:[?#].*)?$")
SHORTHAND = re.compile(r"^([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)$")


class SkillError(Exception):
    """A problem the agent must read and act on; extra fields go into the JSON output."""

    def __init__(self, message: str, **extra):
        super().__init__(message)
        self.extra = extra


# ---------------------------------------------------------------- small helpers

def today() -> str:
    return dt.date.today().isoformat()


def stamp() -> str:
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S")


def tilde(path: Path) -> str:
    text, home = str(path), str(HOME)
    return "~" + text[len(home):] if text == home or text.startswith(home + os.sep) else text


def run(cmd: list[str], cwd: Path | None = None) -> str:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        raise SkillError(f"`{' '.join(cmd[:3])}` failed: {detail[-1] if detail else 'no output'}")
    return result.stdout


def is_skill(path: Path) -> bool:
    try:
        return path.is_dir() and (path / "SKILL.md").is_file()
    except OSError:
        return False


def remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)


def walk_files(root: Path):
    """Yield (path, posix path relative to root) for every file a skill ships."""
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        for name in sorted(files):
            if name in EXCLUDED_FILES or name.endswith(".pyc"):
                continue
            path = Path(current) / name
            yield path, path.relative_to(root).as_posix()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hashes(root: Path) -> dict[str, str]:
    return {rel: sha256(path.read_bytes()) for path, rel in walk_files(root) if path.is_file()}


def tree_hash(root: Path) -> str:
    digest = hashlib.sha256()
    for rel, value in sorted(file_hashes(root).items()):
        digest.update(f"{rel}\0{value}\0".encode())
    return digest.hexdigest()


def copy_tree(source: Path, destination: Path) -> None:
    """Replace destination with a filtered copy of source, swapped in with one rename."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:8]
    fresh = destination.parent / f".{destination.name}.new-{token}"
    old = destination.parent / f".{destination.name}.old-{token}"
    shutil.copytree(source, fresh, symlinks=True,
                    ignore=shutil.ignore_patterns(*EXCLUDED_DIRS, *EXCLUDED_FILES, "*.pyc"))
    try:
        if os.path.lexists(destination):
            os.replace(destination, old)
        os.replace(fresh, destination)
    except OSError:
        if os.path.lexists(fresh):
            remove(fresh)
        if os.path.lexists(old) and not os.path.lexists(destination):
            os.replace(old, destination)
        raise
    if os.path.lexists(old):
        remove(old)


def write_atomic(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.parent / f".{path.name}.new-{uuid.uuid4().hex[:8]}"
    if isinstance(data, bytes):
        fresh.write_bytes(data)
    else:
        fresh.write_text(data, encoding="utf-8")
    os.replace(fresh, path)


def write_zip(path: Path, entries: list) -> None:
    """entries: (source path or bytes, name inside the archive)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.parent / f".{path.name}.new-{uuid.uuid4().hex[:8]}"
    with zipfile.ZipFile(fresh, "w", zipfile.ZIP_DEFLATED) as bundle:
        for source, arcname in entries:
            if isinstance(source, bytes):
                bundle.writestr(arcname, source)
            else:
                bundle.write(source, arcname)
    os.replace(fresh, path)


# ---------------------------------------------------------------- SKILL.md frontmatter

def split_frontmatter(text: str) -> tuple[list[str] | None, str]:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, text
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            return lines[1:index], "\n".join(lines[index + 1:]) + ("\n" if text.endswith("\n") else "")
    return None, text


def frontmatter_blocks(lines: list[str]) -> list[tuple[str | None, list[str]]]:
    """Group frontmatter lines by top-level key, keeping each key's continuation lines."""
    blocks: list[tuple[str | None, list[str]]] = []
    for line in lines:
        match = re.match(r"^([A-Za-z0-9_][A-Za-z0-9_.-]*)\s*:(\s|$)", line)
        if match:
            blocks.append((match.group(1), [line]))
        elif blocks:
            blocks[-1][1].append(line)
        else:
            blocks.append((None, [line]))
    return blocks


def unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
        if value[0] == '"':
            try:
                return json.loads(value)
            except json.JSONDecodeError:
                return value[1:-1].replace('\\"', '"')
        return value[1:-1].replace("''", "'")
    return value


def scalar(block: list[str]) -> str:
    """Value of one top-level key written as plain, quoted, folded (>) or literal (|) text."""
    first = block[0].split(":", 1)[1].strip()
    rest = block[1:]
    if first[:1] in ("|", ">"):
        indents = [len(line) - len(line.lstrip(" ")) for line in rest if line.strip()]
        cut = min(indents) if indents else 0
        texts = [line[cut:] for line in rest]
        while texts and not texts[-1].strip():
            texts.pop()
        if first[0] == "|":
            return "\n".join(texts)
        paragraphs, current = [], []
        for line in texts:
            if line.strip():
                current.append(line.strip())
            else:
                paragraphs.append(" ".join(current))
                current = []
        paragraphs.append(" ".join(current))
        return "\n".join(paragraphs)
    joined = " ".join([first] + [line.strip() for line in rest if line.strip()]).strip()
    if joined[:1] in ("'", '"'):
        return unquote(joined)
    return re.sub(r"\s+#.*$", "", joined)


def value_text(block: list[str]) -> str:
    """Any top-level value flattened to one string: lists join with commas, maps with semicolons."""
    first = block[0].split(":", 1)[1].strip()
    rest = [line for line in block[1:] if line.strip() and not line.lstrip().startswith("#")]
    if not first and rest and all(line.strip().startswith("- ") for line in rest):
        return ", ".join(unquote(line.strip()[2:].strip()) for line in rest)
    if first.startswith("[") and first.endswith("]"):
        return ", ".join(unquote(part.strip()) for part in first[1:-1].split(",") if part.strip())
    if not first and rest and all(re.match(r"^\s+[^:#]+:(\s|$)", line) for line in rest):
        return "; ".join(f"{k}: {v}" for k, v in metadata_pairs(block).items())
    return scalar(block)


def metadata_pairs(block: list[str]) -> dict[str, str]:
    first = block[0].split(":", 1)[1].strip()
    pairs: dict[str, str] = {}
    if first.startswith("{") and first.endswith("}"):
        for part in first[1:-1].split(","):
            if ":" in part:
                key, value = part.split(":", 1)
                pairs[unquote(key.strip())] = unquote(value.strip())
        return pairs
    child_indent, current = None, None
    for line in block[1:]:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if child_indent is None:
            child_indent = indent
        match = re.match(r"^\s+([^:#]+?):\s*(.*)$", line)
        if indent == child_indent and match:
            current = unquote(match.group(1).strip())
            pairs[current] = unquote(match.group(2).strip())
        elif current:
            pairs[current] = (pairs[current] + " " + line.strip()).strip()
    return pairs


def read_skill(skill_dir: Path) -> dict:
    text = (skill_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    lines, body = split_frontmatter(text)
    if lines is None:
        return {"blocks": [], "body": text, "name": "", "description": "", "user_invoked": False, "has_frontmatter": False}
    blocks = frontmatter_blocks(lines)
    values = {key: block for key, block in blocks if key}
    pick = lambda key: scalar(values[key]).strip() if key in values else ""
    return {
        "blocks": blocks,
        "body": body,
        "name": pick("name"),
        "description": pick("description"),
        "user_invoked": pick("disable-model-invocation").lower() == "true",
        "has_frontmatter": True,
    }


def web_skill_md(meta: dict, name: str, description: str) -> tuple[str, list[str]]:
    """SKILL.md rewritten for claude.ai: allowed keys only, every other key moved under metadata."""
    quoted = lambda value: json.dumps(value, ensure_ascii=False)
    lines = ["---", f"name: {quoted(name)}", f"description: {quoted(description)}"]
    extra: dict[str, str] = {}
    moved: list[str] = []
    for key, block in meta["blocks"]:
        if key in (None, "name", "description"):
            continue
        if key == "metadata":
            extra.update(metadata_pairs(block))
        elif key in WEB_KEYS:
            lines.append(f"{key}: {quoted(value_text(block))}")
        else:
            extra[key] = value_text(block)
            moved.append(key)
    if extra:
        lines.append("metadata:")
        lines.extend(f"  {quoted(key)}: {quoted(value)}" for key, value in extra.items())
    lines.append("---")
    return "\n".join(lines) + "\n\n" + meta["body"].lstrip("\n"), moved


def web_issues(skill_dir: Path, name: str, description: str, meta: dict) -> list[str]:
    """Rules Anthropic's skill validator applies to claude.ai uploads."""
    issues = []
    if not meta["has_frontmatter"]:
        issues.append("SKILL.md has no frontmatter")
    nested = [rel for path, rel in walk_files(skill_dir)
              if path.name == "SKILL.md" and rel != "SKILL.md" and not rel.startswith("evals/")]
    if nested:
        issues.append("claude.ai accepts one SKILL.md per skill; also found " + ", ".join(nested))
    if not NAME_RE.match(name) or len(name) > 64:
        issues.append(f"name {name!r} must be lowercase words joined by single hyphens, at most 64 characters")
    if not description:
        issues.append("description is empty")
    elif len(description) > 1024:
        issues.append(f"description has {len(description)} characters; claude.ai allows 1024")
    if "<" in description or ">" in description:
        issues.append("description contains < or >, which claude.ai rejects")
    for key, block in meta["blocks"]:
        if key == "compatibility" and len(value_text(block)) > 500:
            issues.append("compatibility is longer than 500 characters")
    return issues


# ---------------------------------------------------------------- manifest and README

def manifest_path(name: str) -> Path:
    return INSTALLERS / name / "installation-manifest.json"


def load_manifest(name: str) -> dict:
    try:
        manifest = json.loads(manifest_path(name).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        manifest = {}
    manifest.setdefault("name", name)
    manifest.setdefault("status", {})
    manifest.setdefault("history", [])
    return manifest


def save_manifest(manifest: dict, event: str | None = None) -> None:
    if event:
        manifest["history"] = (manifest.get("history") or [])[-49:] + [{"date": today(), "event": event}]
    write_atomic(manifest_path(manifest["name"]), json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")


def origin_sentence(manifest: dict) -> str:
    source = manifest.get("source")
    if isinstance(source, str):
        return f"Installed from {source}."
    if not source:
        return "Source unknown."
    kind = source.get("type")
    if kind == "github":
        repo, commit, path = source.get("repo", ""), source.get("commit", ""), source.get("path", "")
        if commit:
            link = f"https://github.com/{repo}/tree/{commit}/{path}".rstrip("/")
            return f"Installed from [{repo}]({link}) at commit `{commit[:12]}`."
        return f"Installed from [{repo}](https://github.com/{repo})."
    if kind == "zip":
        return f"Installed from the archive `{tilde(Path(source.get('url', '')))}`."
    if kind == "local":
        return "Written locally in `~/.claude/skills`."
    return f"Installed from the folder `{tilde(Path(source.get('url', '')))}`."


def write_readme(name: str) -> Path:
    manifest = load_manifest(name)
    status = manifest["status"]
    rows = [f"| {LABELS[key]} | {status[key]} | {USAGE[key].replace('NAME', name)} |"
            for key in ROW_ORDER if key in status]
    folder = INSTALLERS / name
    files = [
        (f"{name}.zip", "upload to claude.ai"),
        ("cloud-repository.zip", "unzip at a repository root for Codex web and Claude Code on the web"),
        ("cloud-setup.sh", "paste into a cloud environment's setup script"),
        ("installation-manifest.json", "source, file hashes, and status"),
        ("backups", "earlier copies replaced by an update"),
    ]
    file_lines = [f"- `{item}` — {why}" for item, why in files if (folder / item).exists()]
    text = f"""# {name} setup

{origin_sentence(manifest)} Last updated {manifest.get('updated_date', today())}.

| Destination | Status | How to use |
|---|---|---|
{chr(10).join(rows)}

## Files here

{chr(10).join(file_lines) or '- none yet'}

## claude.ai

1. Open {CLAUDE_SKILLS_PAGE}.
2. Choose Add, then Upload skill, and pick `{name}.zip` from this folder.
3. Wait for the security check, then switch the skill on if the page shows a switch.

One upload serves claude.ai on the web, the desktop app, and mobile.

## Codex web and Claude Code on the web

Cloud tasks see only what the repository and the environment setup provide.

- Repository: unzip `cloud-repository.zip` at the repository root and commit `.agents/skills/{name}` (read by Codex) and `.claude/skills/{name}` (read by Claude Code).
- Environment: paste all of `cloud-setup.sh` into the environment's setup script. It checks its own hash, installs into `~/.agents/skills/{name}`, and links `~/.claude/skills/{name}`.

## ChatGPT web

ChatGPT on the web loads skills only from plugins, so a standalone skill stays out of reach there.
"""
    path = folder / "README.md"
    write_atomic(path, text)
    return path


# ---------------------------------------------------------------- sources

def split_ref_path(owner: str, repo: str, rest: str) -> tuple[str, str]:
    """Split 'ref/path' from a tree or blob link; branch names may contain slashes."""
    parts = rest.split("/")
    if len(parts) > 1:
        try:
            listing = run(["git", "ls-remote", "--heads", "--tags", f"https://github.com/{owner}/{repo}.git"])
            names = set()
            for line in listing.splitlines():
                ref = line.split("\t")[-1]
                for prefix in ("refs/heads/", "refs/tags/"):
                    if ref.startswith(prefix):
                        names.add(ref[len(prefix):].replace("^{}", ""))
            for size in range(len(parts), 0, -1):
                candidate = "/".join(parts[:size])
                if candidate in names:
                    return candidate, "/".join(parts[size:])
        except SkillError:
            pass
    return parts[0], "/".join(parts[1:])


def clone(owner: str, repo: str, ref: str | None, destination: Path) -> str:
    url = f"https://github.com/{owner}/{repo}.git"
    by_commit = bool(ref and re.fullmatch(r"[0-9a-f]{40}", ref))
    try:
        if by_commit:
            run(["git", "init", "-q", str(destination)])
            run(["git", "-C", str(destination), "fetch", "-q", "--depth", "1", url, ref])
            run(["git", "-C", str(destination), "checkout", "-q", "FETCH_HEAD"])
        else:
            run(["git", "clone", "-q", "--depth", "1", *(["--branch", ref] if ref else []), url, str(destination)])
    except SkillError:
        if not shutil.which("gh"):
            raise
        # Private repositories: gh carries the user's GitHub login.
        if destination.exists():
            shutil.rmtree(destination)
        run(["gh", "repo", "clone", f"{owner}/{repo}", str(destination), "--", "--depth", "1",
             *(["--branch", ref] if ref and not by_commit else [])])
    return run(["git", "-C", str(destination), "rev-parse", "HEAD"]).strip()


def extract_zip(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for member in bundle.infolist():
            if member.filename.startswith(("/", "\\")) or ".." in Path(member.filename).parts:
                raise SkillError(f"The archive holds an unsafe path: {member.filename}")
        bundle.extractall(destination)


def from_github(owner: str, repo: str, ref: str | None, subpath: str, work: Path, wanted: str | None = None) -> dict:
    repo = repo[:-4] if repo.endswith(".git") else repo
    checkout = work / "checkout"
    commit = clone(owner, repo, ref, checkout)
    return {"type": "github", "root": checkout, "subpath": subpath.strip("/"), "repo": f"{owner}/{repo}",
            "ref": ref or "default branch", "commit": commit, "url": f"https://github.com/{owner}/{repo}",
            "wanted": wanted}


def resolve_source(source: str, work: Path) -> dict:
    source = source.strip()
    if NAME_RE.match(source) and is_skill(MASTER_ROOT / source):
        return {"type": "local", "root": MASTER_ROOT / source, "subpath": "", "url": str(MASTER_ROOT / source)}
    local = Path(source).expanduser()
    if local.exists():
        local = local.resolve()
        if local.is_file() and zipfile.is_zipfile(local):
            extract_zip(local, work / "unzipped")
            return {"type": "zip", "root": work / "unzipped", "subpath": "", "url": str(local)}
        if local.is_file():
            local = local.parent
        kind = "local" if local.parent == MASTER_ROOT.resolve() else "folder"
        return {"type": kind, "root": local, "subpath": "", "url": str(local)}
    match = SKILLS_SH_URL.match(source)
    if match:
        owner, repo, skill = match.groups()
        return from_github(owner, repo, None, "", work, wanted=skill)
    match = GITHUB_URL.match(source)
    if match:
        owner, repo, kind, rest = match.groups()
        repo = repo[:-4] if repo.endswith(".git") else repo
        ref, subpath = split_ref_path(owner, repo, rest) if rest else (None, "")
        if kind == "blob":
            subpath = subpath.rsplit("/", 1)[0] if "/" in subpath else ""
        return from_github(owner, repo, ref, subpath, work)
    match = RAW_URL.match(source)
    if match:
        owner, repo, rest = match.groups()
        ref, subpath = split_ref_path(owner, repo, rest)
        subpath = subpath.rsplit("/", 1)[0] if "/" in subpath else ""
        return from_github(owner, repo, ref, subpath, work)
    match = SHORTHAND.match(source)
    if match:
        return from_github(match.group(1), match.group(2), None, "", work)
    raise SkillError("Unreadable source. Give a GitHub or skills.sh link, owner/repo, a .zip or .skill file, "
                     "a folder, or the name of a skill in ~/.claude/skills.", source=source)


def skill_dirs(root: Path) -> list[Path]:
    found = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        if "SKILL.md" in files:
            found.append(Path(current))
    return found


def pick_skill(info: dict, wanted: str | None) -> Path:
    base = info["root"] / info["subpath"] if info["subpath"] else info["root"]
    if not base.exists():
        raise SkillError(f"The path {info['subpath']!r} is not in the source.")
    if is_skill(base) and not wanted:
        return base
    found = skill_dirs(base)
    describe = lambda d: {"name": read_skill(d)["name"] or d.name, "path": d.relative_to(info["root"]).as_posix() or "."}
    if wanted:
        matches = [d for d in found if d.name == wanted or read_skill(d)["name"] == wanted]
        if len(matches) == 1:
            return matches[0]
        raise SkillError(f"No single skill named {wanted!r} in the source.", candidates=[describe(d) for d in found])
    if len(found) == 1:
        return found[0]
    if not found:
        raise SkillError("The source holds no SKILL.md file.")
    raise SkillError("The source holds several skills. Ask the user which one, then rerun stage with --skill NAME.",
                     candidates=[describe(d) for d in found])


def add_license(info: dict, staged: Path) -> str | None:
    """Carry the repository's license into a skill folder that ships without one."""
    if info["type"] != "github" or any(LICENSE_RE.match(p.name) for p in staged.iterdir()):
        return None
    for candidate in sorted(info["root"].iterdir()):
        if candidate.is_file() and LICENSE_RE.match(candidate.name):
            shutil.copy2(candidate, staged / candidate.name)
            return candidate.name
    return None


def review(skill_dir: Path) -> tuple[list[str], list[str], list[dict], list[str]]:
    """Files to read in full, other code to search, risky lines, and notes on symlinks and binaries.

    Read in full: SKILL.md, every flagged file, top-level scripts, and scripts SKILL.md names.
    Deeper library code goes to other_code, where a search for risky calls is enough.
    """
    skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8", errors="replace")
    must_read, other_code, flags, notes = ["SKILL.md"], [], [], []
    patterns = [(label, re.compile(pattern, re.IGNORECASE)) for label, pattern in RISK_PATTERNS]
    for current, dirs, _ in os.walk(skill_dir):
        for name in dirs:
            path = Path(current) / name
            if path.is_symlink():
                notes.append(f"{path.relative_to(skill_dir).as_posix()} is a symlink to {os.readlink(path)}")
    for path, rel in walk_files(skill_dir):
        if path.is_symlink():
            notes.append(f"{rel} is a symlink to {os.readlink(path)}")
            continue
        data = path.read_bytes()
        executable = os.access(path, os.X_OK)
        if b"\0" in data[:8192]:
            notes.append(f"{rel} is a binary file of {len(data)} bytes{' and is executable' if executable else ''}")
            continue
        flagged = False
        for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
            for label, pattern in patterns:
                if pattern.search(line):
                    flagged = True
                    if len(flags) < MAX_FLAGS:
                        flags.append({"file": rel, "line": number, "risk": label, "text": line.strip()[:200]})
        if rel == "SKILL.md":
            continue
        is_code = path.suffix.lower() in SCRIPT_SUFFIXES or executable or data.startswith(b"#!")
        if flagged or (is_code and (rel.count("/") <= 1 or rel in skill_text)):
            must_read.append(rel)
        elif is_code:
            other_code.append(rel)
    if len(flags) >= MAX_FLAGS:
        notes.append(f"flag list stopped at {MAX_FLAGS}; search the files for more")
    return must_read, other_code, flags, notes


# ---------------------------------------------------------------- linking and the vault

def app_present(key: str) -> bool:
    return any(path.is_dir() for path in LINK_TARGETS[key][1])


def link_everywhere(name: str, master: Path, record_dir: Path, changes: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    target = master.resolve()
    for key, (root, _) in LINK_TARGETS.items():
        if not app_present(key):
            result[key] = "app not installed"
            continue
        root.mkdir(parents=True, exist_ok=True)
        link = root / name
        if link.is_symlink():
            try:
                if link.resolve() == target:
                    result[key] = "linked"
                    continue
            except OSError:
                pass
            link.unlink()
            changes.append(f"{LABELS[key]}: repointed a link that led elsewhere")
        elif os.path.lexists(link):
            if not (is_skill(link) and tree_hash(link) == tree_hash(master)):
                backup = record_dir / "backups" / stamp() / f"{key}-{name}"
                if link.is_dir():
                    copy_tree(link, backup)
                else:
                    backup.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(link, backup)
                changes.append(f"{LABELS[key]}: saved a separate copy to {tilde(backup)}")
            remove(link)
            changes.append(f"{LABELS[key]}: replaced a separate copy with a link")
        link.symlink_to(target, target_is_directory=True)
        result[key] = "linked"
    return result


def vault_ready() -> bool:
    return VAULT_SKILLS is not None and VAULT_SKILLS.is_dir()


def find_note(name: str) -> Path | None:
    if not vault_ready():
        return None
    for note in sorted(VAULT_SKILLS.rglob("*.md")):
        relative = note.relative_to(VAULT_SKILLS)
        if relative.parts[0] in ("_installed", "_sync") or note in (SKILLS_INDEX, SYNC_STATUS_NOTE):
            continue
        if note.stem == name:
            return note
        head = note.read_text(encoding="utf-8", errors="ignore")[:3000]
        if re.search(rf"^name:\s*['\"]?{re.escape(name)}['\"]?\s*$", head, re.M):
            return note
    return None


def live_status(name: str) -> dict[str, str]:
    master = MASTER_ROOT / name
    status: dict[str, str] = {}
    if master.is_symlink():
        status["claude_code"] = f"symlink to {master.resolve()}"
    elif is_skill(master):
        status["claude_code"] = "installed"
    else:
        staged = INSTALLERS / name / "staged" / name
        status["claude_code"] = "staged, waiting for install" if is_skill(staged) else "missing"
    for key, (root, _) in LINK_TARGETS.items():
        link = root / name
        if not app_present(key):
            status[key] = "app not installed"
        elif link.is_symlink():
            status[key] = "linked" if is_skill(master) and link.resolve() == master.resolve() else "link points elsewhere"
        elif os.path.lexists(link):
            status[key] = "separate copy"
        else:
            status[key] = "missing"
    if vault_ready():
        mirror = VAULT_MIRROR / name
        if not is_skill(mirror):
            status["obsidian_mirror"] = "missing"
        elif is_skill(master) and tree_hash(mirror) == tree_hash(master):
            status["obsidian_mirror"] = "mirrored"
        else:
            status["obsidian_mirror"] = "differs from Claude Code"
        note = find_note(name)
        status["obsidian_note"] = f"`{note.relative_to(VAULT_SKILLS.parent).as_posix()}`" if note else "missing"
    return status


def summary_of(description: str) -> str:
    first = re.split(r"(?<=[.!?])\s", description.strip(), maxsplit=1)[0]
    return first if len(first) <= 160 else first[:157].rstrip() + "..."


def default_category(manifest: dict) -> str:
    source = manifest.get("source")
    if isinstance(source, dict) and source.get("type") == "github":
        return CATEGORY_BY_OWNER.get(source.get("repo", "").split("/")[0].lower(), "Community")
    if isinstance(source, dict) and source.get("type") == "local":
        return "Self-built"
    return "Local Packages"


def note_text(name: str, meta: dict, manifest: dict, status: dict[str, str]) -> str:
    description = meta["description"] or "Agent skill."
    invocation = ("**User-invoked** — type its name to run it." if meta["user_invoked"]
                  else "**Model-invoked** — an agent can pick it when the task matches its description.")
    where = [f"- Claude Code — `~/.claude/skills/{name}` (the real files)"]
    where += [f"- {LABELS[key]} — `{tilde(root / name)}` (symlink)"
              for key, (root, _) in LINK_TARGETS.items() if status.get(key) == "linked"]
    where += [f"- Obsidian mirror — `{(VAULT_MIRROR / name).relative_to(VAULT_SKILLS.parent).as_posix()}`",
              f"- Web packages — `{tilde(INSTALLERS / name)}`"]
    shipped = []
    for child in sorted((MASTER_ROOT / name).iterdir(), key=lambda item: item.name.lower()):
        if child.name.startswith(".") or child.name == "SKILL.md":
            continue
        if child.is_dir():
            shipped.append(f"`{child.name}/` ({sum(1 for item in child.rglob('*') if item.is_file())} files)")
        else:
            shipped.append(f"`{child.name}`")
    web = "\n".join(f"- {LABELS[key]} — {manifest['status'].get(key, value)}" for key, value in WEB_DEFAULTS.items())
    return f"""---
name: {name}
description: {json.dumps(description, ensure_ascii=False)}
tags: [skill, synced]
last_updated: {today()}
---

# {name}

{invocation}

{description}

## How to use

- Claude Code and Cursor — `/{name}`
- Codex — `${name}`
- claude.ai — ask for it by name once the upload is done

## Where it lives

{chr(10).join(where)}

## Ships

{', '.join(shipped) or 'Only `SKILL.md`.'}

## Source

{origin_sentence(manifest)}

## Web

{web}

Steps and packages: `{tilde(INSTALLERS / name / 'README.md')}`

Related: [[Skills Index]] · [[Skill Sync Status]]
"""


def update_note(note: Path, name: str, manifest: dict) -> str:
    text = note.read_text(encoding="utf-8")
    heading = f"## Update — {today()}"
    if heading in text:
        return "already updated today"
    web = "\n".join(f"- {LABELS[key]} — {manifest['status'].get(key, value)}" for key, value in WEB_DEFAULTS.items())
    addition = (f"\n{heading}\n\n{origin_sentence(manifest)} Claude Code holds the files; every local app "
                f"links to them, and the Obsidian mirror copies them.\n\n{web}\n\nSteps and packages: "
                f"`{tilde(INSTALLERS / name / 'README.md')}`\n")
    write_atomic(note, text.rstrip("\n") + "\n" + addition)
    return "added today's update"


def update_index(name: str, category: str, summary: str, line: str) -> list[str]:
    if SKILLS_INDEX is None or not SKILLS_INDEX.is_file():
        return ["Skills Index.md not found"]
    text = SKILLS_INDEX.read_text(encoding="utf-8")
    changes = []
    if f"[[{name}]]" not in text:
        heading = re.search(rf"^## {re.escape(category)} \((\d+)\)[ \t]*$", text, re.M)
        if heading:
            after = heading.end()
            following = re.search(r"^(## |---[ \t]*$)", text[after:], re.M)
            end = after + following.start() if following else len(text)
            section = text[after:end].rstrip()
            text = (text[:heading.start()] + f"## {category} ({int(heading.group(1)) + 1})" + section
                    + f"\n- [[{name}]] — {summary}\n\n" + text[end:])
            total = re.search(r"\*\*(\d+) indexed skills", text)
            if total:
                text = text[:total.start(1)] + str(int(total.group(1)) + 1) + text[total.end(1):]
            changes.append(f"listed under {category}")
        else:
            changes.append(f"no '## {category} (N)' section, so it is listed under today's update only")
    update_heading = f"## Update — {today()}"
    bullet = f"- [[{name}]] — {line}"
    if update_heading in text:
        start = text.index(update_heading) + len(update_heading)
        following = re.search(r"^## ", text[start:], re.M)
        end = start + following.start() if following else len(text)
        if f"[[{name}]]" not in text[start:end]:
            text = text[:start] + text[start:end].rstrip() + "\n" + bullet + "\n" + ("\n" if following else "") + text[end:]
            changes.append("added to today's update")
    else:
        text = text.rstrip() + f"\n\n{update_heading}\n\n{bullet}\n"
        changes.append("added to today's update")
    write_atomic(SKILLS_INDEX, text)
    return changes


def mirror_to_vault(name: str) -> dict:
    master = MASTER_ROOT / name
    detail = ""
    if SYNC_SCRIPT is not None and SYNC_SCRIPT.is_file():
        process = subprocess.run([sys.executable, str(SYNC_SCRIPT), "--force"], capture_output=True, text=True, timeout=900)
        detail = " ".join((process.stdout or process.stderr).strip().splitlines()[-2:])
        how = "daily sync script"
        if process.returncode != 0:
            return {"mirror": "sync script failed", "via": how, "detail": detail}
    else:
        copy_tree(master, VAULT_MIRROR / name)
        how = "direct copy"
    target = VAULT_MIRROR / name
    state = "mirrored" if is_skill(target) and tree_hash(target) == tree_hash(master) else "not mirrored"
    return {"mirror": state, "via": how, "detail": detail}


# ---------------------------------------------------------------- cloud setup script

CLOUD_SETUP = """#!/usr/bin/env bash
# Installs the __NAME__ skill in a cloud environment: Codex web or Claude Code on the web.
# Paste this whole script into the environment's setup script, or run: bash cloud-setup.sh
# Generated by skill-everywhere on __DATE__. Needs python3.
set -euo pipefail
python3 - <<'SKILL_EVERYWHERE_PY'
import base64, hashlib, io, pathlib, shutil, tarfile, tempfile
name = "__NAME__"
payload = base64.b64decode("".join('''
__PAYLOAD__
'''.split()))
if hashlib.sha256(payload).hexdigest() != "__DIGEST__":
    raise SystemExit(f"{name}: integrity check failed, the script was changed")
home = pathlib.Path.home()
destination = home / ".agents" / "skills" / name
destination.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        for member in archive.getmembers():
            parts = pathlib.PurePosixPath(member.name).parts
            if member.name.startswith("/") or ".." in parts or not (member.isfile() or member.isdir()):
                raise SystemExit(f"{name}: unsafe archive entry {member.name}")
        try:
            archive.extractall(temp, filter="data")
        except TypeError:
            archive.extractall(temp)
    if destination.is_symlink() or destination.is_file():
        destination.unlink()
    elif destination.exists():
        shutil.rmtree(destination)
    (pathlib.Path(temp) / name).rename(destination)
claude_link = home / ".claude" / "skills" / name
claude_link.parent.mkdir(parents=True, exist_ok=True)
if claude_link.is_symlink():
    claude_link.unlink()
if not claude_link.exists():
    claude_link.symlink_to(destination, target_is_directory=True)
print(f"Installed {name} at {destination}")
SKILL_EVERYWHERE_PY
"""


def cloud_setup_script(name: str, source_dir: Path) -> tuple[str, int]:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz", dereference=True) as archive:
        for path, rel in walk_files(source_dir):
            archive.add(str(path), arcname=f"{name}/{rel}", recursive=False)
    payload = buffer.getvalue()
    encoded = base64.b64encode(payload).decode("ascii")
    wrapped = "\n".join(encoded[i:i + 76] for i in range(0, len(encoded), 76))
    script = (CLOUD_SETUP.replace("__NAME__", name).replace("__DATE__", today())
              .replace("__DIGEST__", sha256(payload)).replace("__PAYLOAD__", wrapped))
    return script, len(payload)


# ---------------------------------------------------------------- commands

def cmd_where(_args) -> dict:
    try:
        repo_root = run(["git", "rev-parse", "--show-toplevel"]).strip()
    except (SkillError, OSError):
        repo_root = None
    mode = "local" if sys.platform == "darwin" else ("repo" if repo_root else "package")
    return {
        "mode": mode,
        "platform": sys.platform,
        "claude_code": {"path": tilde(MASTER_ROOT), "exists": MASTER_ROOT.is_dir()},
        "links": {key: {"path": tilde(root), "app_installed": app_present(key)} for key, (root, _) in LINK_TARGETS.items()},
        "obsidian": {"configured": VAULT_SKILLS is not None,
                     "skills_folder": tilde(VAULT_SKILLS) if VAULT_SKILLS else None, "exists": vault_ready(),
                     "sync_script": tilde(SYNC_SCRIPT) if SYNC_SCRIPT else None,
                     "sync_script_exists": bool(SYNC_SCRIPT and SYNC_SCRIPT.is_file())},
        "installers": tilde(INSTALLERS),
        "git_repository": repo_root,
        "tools": {tool: bool(shutil.which(tool)) for tool in ("git", "gh")},
    }


def cmd_stage(args) -> dict:
    work = Path(tempfile.mkdtemp(prefix="skill-everywhere-"))
    try:
        info = resolve_source(args.source, work)
        skill_dir = pick_skill(info, args.skill or info.get("wanted"))
        meta = read_skill(skill_dir)
        name = meta["name"] or skill_dir.name
        if not NAME_RE.match(name):
            raise SkillError(f"The skill calls itself {name!r}; skill names are lowercase words joined by hyphens. "
                             "Ask the user for a valid name before going on.")
        staged_root = INSTALLERS / name / "staged"
        if staged_root.exists():
            shutil.rmtree(staged_root)
        staged_root.mkdir(parents=True)
        staged, license_added = None, None
        if info["type"] == "local":
            scan_dir = skill_dir
        else:
            staged = staged_root / name
            copy_tree(skill_dir, staged)
            license_added = add_license(info, staged)
            scan_dir = staged
        must_read, other_code, flags, notes = review(scan_dir)
        source = {key: info[key] for key in ("type", "url", "repo", "ref", "commit") if info.get(key)}
        if info["type"] == "github":
            relative = skill_dir.relative_to(info["root"]).as_posix()
            source["path"] = "" if relative == "." else relative
        master = MASTER_ROOT / name
        if info["type"] == "local":
            existing = "this is the installed copy"
        elif master.is_symlink():
            existing = f"symlink to {master.resolve()}"
        elif not is_skill(master):
            existing = "none"
        else:
            existing = "same" if tree_hash(master) == tree_hash(scan_dir) else "different"
        record = {
            "name": name,
            "description": meta["description"],
            "source": source,
            "staged": str(staged) if staged else None,
            "existing": existing,
            "license_added": license_added,
            "review": must_read,
            "other_code": other_code,
            "flags": flags,
            "notes": notes,
            "claude_web_issues": web_issues(scan_dir, name, meta["description"], meta),
            "files": sorted(file_hashes(scan_dir)),
        }
        write_atomic(staged_root / "stage.json", json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        record["next"] = ("Read every file under review, search other_code for network, credential, and file access, "
                          "get the user's yes on every flag, then run install.")
        return record
    finally:
        shutil.rmtree(work, ignore_errors=True)


def cmd_install(args) -> dict:
    name = args.name
    record_dir = INSTALLERS / name
    stage_file = record_dir / "staged" / "stage.json"
    record = json.loads(stage_file.read_text(encoding="utf-8")) if stage_file.is_file() else None
    master = MASTER_ROOT / name
    staged = Path(record["staged"]) if record and record.get("staged") else None
    if staged is None and not is_skill(master):
        raise SkillError(f"Nothing staged for {name}. Run stage first.")
    source_dir = staged or master
    if args.repo:
        repo = Path(args.repo).expanduser().resolve()
        if not (repo / ".git").exists():
            raise SkillError(f"{repo} is not a git checkout.")
        written = {}
        for folder in (".agents/skills", ".claude/skills"):
            destination = repo / folder / name
            if is_skill(destination) and tree_hash(destination) != tree_hash(source_dir) and not args.replace:
                raise SkillError(f"{destination} holds a different copy. Show the user the difference, then rerun with --replace.")
            copy_tree(source_dir, destination)
            written[folder] = str(destination)
        return {"name": name, "mode": "repo", "written": written,
                "next": "Commit both folders on a branch, push, and open a pull request."}

    changes: list[str] = []
    if staged:
        if master.is_symlink():
            changes.append(f"Claude Code: replaced a symlink to {master.resolve()} with the real files")
            master.unlink()
        if is_skill(master):
            if tree_hash(master) == tree_hash(staged):
                claude = "already up to date"
            elif not args.replace:
                raise SkillError(f"{tilde(master)} holds a different copy. Show the user what changed, then rerun with --replace.")
            else:
                backup = record_dir / "backups" / stamp() / name
                copy_tree(master, backup)
                changes.append(f"Claude Code: saved the previous copy to {tilde(backup)}")
                copy_tree(staged, master)
                claude = "updated"
        else:
            if os.path.lexists(master):
                remove(master)
            copy_tree(staged, master)
            claude = "installed"
    else:
        claude = "already the installed copy"
    links = link_everywhere(name, master, record_dir, changes)

    manifest = load_manifest(name)
    if record:
        if record["source"].get("type") != "local" or not manifest.get("source"):
            manifest["source"] = record["source"]
        manifest["description"] = record["description"]
    manifest.setdefault("installed_date", today())
    manifest["updated_date"] = today()
    manifest["files"] = file_hashes(master)
    manifest["status"]["claude_code"] = "installed"
    manifest["status"].update(links)
    for key, value in WEB_DEFAULTS.items():
        manifest["status"].setdefault(key, value)
    save_manifest(manifest, f"Claude Code {claude}; local links refreshed")
    if stage_file.parent.exists():
        shutil.rmtree(stage_file.parent)
    write_readme(name)
    return {"name": name, "claude_code": claude, **links, "changes": changes,
            "next": "Run obsidian, then package." if VAULT_SKILLS else "Run package (no Obsidian vault is set)."}


def cmd_obsidian(args) -> dict:
    name = args.name
    master = MASTER_ROOT / name
    if not is_skill(master):
        raise SkillError(f"{tilde(master)} is missing. Run install first.")
    if VAULT_SKILLS is None:
        return {"name": name, "obsidian": "skipped",
                "reason": "SKILL_EVERYWHERE_VAULT_SKILLS is not set, so there is no Obsidian vault to update.",
                "next": "Run package."}
    if not VAULT_SKILLS.is_dir():
        raise SkillError(f"The Obsidian skills folder {tilde(VAULT_SKILLS)} is missing; skip this step.")
    meta = read_skill(master)
    manifest = load_manifest(name)
    status = live_status(name)
    category = args.category or default_category(manifest)
    note = find_note(name)
    if note is None:
        note = VAULT_SKILLS / category / f"{name}.md"
        write_atomic(note, note_text(name, meta, manifest, status))
        note_action = "created"
    else:
        note_action = update_note(note, name, manifest)
    summary = summary_of(meta["description"] or name)
    index = update_index(name, category, summary, f"{summary} {origin_sentence(manifest)} Web status is in the skill note.")
    mirror = mirror_to_vault(name)
    manifest["status"]["obsidian_mirror"] = mirror["mirror"]
    save_manifest(manifest, f"Obsidian note {note_action}; mirror {mirror['mirror']}")
    write_readme(name)
    return {"name": name, "note": str(note), "note_action": note_action, "category": category,
            "index": index, **mirror,
            "next": "Rewrite the new Skills Index bullet as a short summary in the index's own style, then run package."}


def cmd_package(args) -> dict:
    name = args.name
    record_dir = INSTALLERS / name
    master = MASTER_ROOT / name
    stage_file = record_dir / "staged" / "stage.json"
    if is_skill(master):
        source_dir = master
    elif stage_file.is_file() and json.loads(stage_file.read_text(encoding="utf-8")).get("staged"):
        source_dir = Path(json.loads(stage_file.read_text(encoding="utf-8"))["staged"])
    else:
        raise SkillError(f"No copy of {name} to package. Run stage first.")
    meta = read_skill(source_dir)
    manifest = load_manifest(name)
    if args.web_description:
        manifest["web_description"] = args.web_description
    description = manifest.get("web_description") or meta["description"]
    files = list(walk_files(source_dir))

    repository_zip = record_dir / "cloud-repository.zip"
    write_zip(repository_zip, [(path, f"{folder}/{name}/{rel}")
                               for folder in (".agents/skills", ".claude/skills") for path, rel in files])
    setup_path = record_dir / "cloud-setup.sh"
    script, payload_size = cloud_setup_script(name, source_dir)
    write_atomic(setup_path, script)
    setup_path.chmod(0o755)
    result = {"name": name, "folder": str(record_dir), "cloud_repository_zip": str(repository_zip),
              "cloud_setup_script": str(setup_path), "cloud_payload_bytes": payload_size}
    if payload_size > 3_000_000:
        result["warning"] = "The cloud setup script embeds over 3 MB; prefer the repository zip."

    issues = web_issues(source_dir, name, description, meta)
    result["claude_web_issues"] = issues
    if issues:
        result["next"] = ("Write a web description under 1024 characters, without < or >, that keeps the trigger "
                          "phrases; rerun package with --web-description.")
    else:
        web_md, moved = web_skill_md(meta, name, description)
        claude_zip = record_dir / f"{name}.zip"
        write_zip(claude_zip, [(web_md.encode("utf-8") if rel == "SKILL.md" else path, f"{name}/{rel}") for path, rel in files])
        result["claude_web_zip"] = str(claude_zip)
        result["moved_to_metadata"] = moved
        result["next"] = "Install on the web: claude.ai upload, then Codex web if the user names a repository."
    for key, value in WEB_DEFAULTS.items():
        manifest["status"].setdefault(key, value)
    manifest["updated_date"] = today()
    save_manifest(manifest, "web packages built" + (" (claude.ai zip blocked)" if issues else ""))
    result["readme"] = str(write_readme(name))
    return result


def cmd_status(args) -> dict:
    name = args.name
    manifest = load_manifest(name)
    for item in args.set or []:
        key, _, value = item.partition("=")
        if not key.strip() or not value.strip():
            raise SkillError(f"--set takes KEY=VALUE, got {item!r}")
        manifest["status"][key.strip()] = value.strip()
    manifest["status"].update(live_status(name))
    if (INSTALLERS / name).is_dir() or args.set:
        save_manifest(manifest, "status set: " + ", ".join(args.set) if args.set else None)
        write_readme(name)
    rows = [{"destination": LABELS.get(key, key), "key": key, "status": value}
            for key, value in sorted(manifest["status"].items(),
                                     key=lambda item: ROW_ORDER.index(item[0]) if item[0] in ROW_ORDER else 99)]
    return {"name": name, "status": rows, "readme": str(INSTALLERS / name / "README.md")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("where")
    stage = commands.add_parser("stage")
    stage.add_argument("source")
    stage.add_argument("--skill")
    install = commands.add_parser("install")
    install.add_argument("name")
    install.add_argument("--replace", action="store_true")
    install.add_argument("--repo")
    obsidian = commands.add_parser("obsidian")
    obsidian.add_argument("name")
    obsidian.add_argument("--category")
    package = commands.add_parser("package")
    package.add_argument("name")
    package.add_argument("--web-description")
    status = commands.add_parser("status")
    status.add_argument("name")
    status.add_argument("--set", action="append", metavar="KEY=VALUE")
    args = parser.parse_args(argv)
    handlers = {"where": cmd_where, "stage": cmd_stage, "install": cmd_install,
                "obsidian": cmd_obsidian, "package": cmd_package, "status": cmd_status}
    try:
        payload = handlers[args.command](args)
    except SkillError as error:
        payload = {"error": str(error), **error.extra}
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile, tarfile.TarError) as error:
        payload = {"error": f"{type(error).__name__}: {error}"}
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 1 if "error" in payload else 0


if __name__ == "__main__":
    raise SystemExit(main())
