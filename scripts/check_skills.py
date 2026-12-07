#!/usr/bin/env python3
"""Check the skills in this repository before they are published.

1. Every folder in skills/ has a SKILL.md whose front matter names the folder and has a description.
2. No published file holds a generic leak: a home-folder path with a user name in it, an email
   address, a common API key or private key format, a __pycache__ folder or a .DS_Store file.

The leak patterns are generic on purpose; this file holds no list of private names.
Standard library only. Run from anywhere: python3 scripts/check_skills.py
Exit code 0 when every check passes, 1 when any fails.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"
NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

LEAKS = [
    ("a home folder path", re.compile(r"(?<![\w.$~-])/(?:Users|home)/[A-Za-z0-9._-]+")),
    ("a home folder path", re.compile(r"\b[A-Za-z]:\\+Users\\+[A-Za-z0-9._ -]+")),
    ("an email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("an API key", re.compile(r"(?<![\w-])sk-(?=[A-Za-z0-9_-]*\d)[A-Za-z0-9_-]{20,}")),
    ("an API key", re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}")),
    ("a GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{20,}")),
    ("an AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("a Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("a Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("a Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
JUNK_PARTS = {"__pycache__", "node_modules"}
JUNK_NAMES = {".DS_Store"}
JUNK_SUFFIXES = (".pyc", ".pyo")


def published_files() -> list[str]:
    """Files git would publish (tracked, plus new files that .gitignore does not exclude);
    without git, every file outside .git."""
    try:
        out = subprocess.run(["git", "ls-files", "-z", "-co", "--exclude-standard"], cwd=ROOT,
                             capture_output=True, check=True).stdout.decode("utf-8")
        files = [f for f in out.split("\0") if f]
        if files:
            return sorted(f for f in files if (ROOT / f).is_file())
    except (OSError, subprocess.CalledProcessError):
        pass
    found = []
    for folder, dirs, names in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in names:
            path = Path(folder, name)
            if name != ".git":
                found.append(path.relative_to(ROOT).as_posix())
    return sorted(found)


def front_matter(text: str) -> dict[str, str] | None:
    match = re.match(r"---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    if not match:
        return None
    fields = {}
    for line in match.group(1).splitlines():
        key, sep, value = line.partition(":")
        if sep and key and not key.startswith((" ", "\t", "#")):
            fields[key.strip()] = value.strip().strip("'\"")
    return fields


def check_skills() -> list[str]:
    problems = []
    if not SKILLS.is_dir():
        return ["skills/ is missing"]
    folders = sorted(p for p in SKILLS.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not folders:
        problems.append("skills/ holds no skill folders")
    for folder in folders:
        where = f"skills/{folder.name}"
        skill_md = folder / "SKILL.md"
        if not skill_md.is_file():
            problems.append(f"{where}: no SKILL.md")
            continue
        fields = front_matter(skill_md.read_text(encoding="utf-8"))
        if fields is None:
            problems.append(f"{where}/SKILL.md: no front matter between --- lines at the top")
            continue
        name = fields.get("name", "")
        if name != folder.name:
            problems.append(f"{where}/SKILL.md: name is {name!r}, but the folder is {folder.name!r}")
        elif not NAME_RE.match(name):
            problems.append(f"{where}/SKILL.md: name {name!r} is not lowercase words joined by hyphens")
        if not fields.get("description"):
            problems.append(f"{where}/SKILL.md: description is missing or empty")
    return problems


def check_leaks(files: list[str]) -> list[str]:
    problems = []
    for rel in files:
        parts = rel.split("/")
        if JUNK_PARTS.intersection(parts) or parts[-1] in JUNK_NAMES or rel.endswith(JUNK_SUFFIXES):
            problems.append(f"{rel}: generated or system file; remove it")
            continue
        try:
            text = (ROOT / rel).read_text(encoding="utf-8")
        except UnicodeDecodeError:
            problems.append(f"{rel}: not UTF-8 text; this repository holds text files only")
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            for label, pattern in LEAKS:
                if pattern.search(line):
                    problems.append(f"{rel}:{number}: looks like {label}")
    return problems


def main() -> int:
    files = published_files()
    problems = check_skills() + check_leaks(files)
    for problem in problems:
        print("FAIL " + problem)
    skills = len([p for p in SKILLS.iterdir() if p.is_dir()]) if SKILLS.is_dir() else 0
    print(f"{'FAILED' if problems else 'OK'}: {skills} skills, {len(files)} files scanned, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
