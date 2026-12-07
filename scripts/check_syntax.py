#!/usr/bin/env python3
"""Syntax-check every published Python, shell and JavaScript file. Runs nothing else.

  *.py  python3 -m py_compile  (compiled files go to a temporary folder, not the repository)
  *.sh  bash -n
  *.js  node --check

A Claude Code Workflow script (it starts with `export const meta` and ends with a top-level
`return await main()`) is not a valid module or script on its own, so node checks a temporary
copy wrapped the way a workflow runs: inside an async function, with `export` removed.
Standard library only. Exit code 0 when every file passes, 1 when any fails.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_skills import ROOT, published_files  # noqa: E402

WORKFLOW_HEAD = re.compile(r"\s*export const meta\b")
WORKFLOW_RETURN = re.compile(r"^return await main\(\)\s*$", re.M)


def run(cmd: list[str], env: dict | None = None) -> tuple[bool, str]:
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    return result.returncode == 0, (result.stderr or result.stdout).strip()


def main() -> int:
    files = published_files()
    temp = Path(tempfile.mkdtemp(prefix="check-syntax-"))
    env = dict(os.environ, PYTHONPYCACHEPREFIX=str(temp / "pycache"))
    counts = {"py": 0, "sh": 0, "js": 0}
    failures = []
    try:
        for rel in files:
            path = ROOT / rel
            kind = path.suffix.lstrip(".")
            if kind not in counts:
                continue
            counts[kind] += 1
            note = ""
            if kind == "py":
                ok, out = run([sys.executable, "-m", "py_compile", str(path)], env)
            elif kind == "sh":
                ok, out = run(["bash", "-n", str(path)])
            else:
                text = path.read_text(encoding="utf-8")
                target = path
                if WORKFLOW_HEAD.match(text) and WORKFLOW_RETURN.search(text):
                    target = temp / (path.stem + ".workflow-check.js")
                    body = WORKFLOW_HEAD.sub("const meta", text, count=1)
                    target.write_text("(async function workflow(args) {\n" + body + "\n})\n", encoding="utf-8")
                    note = " (checked as a Workflow script; error line numbers are one higher)"
                ok, out = run(["node", "--check", str(target)])
            print(f"{'ok  ' if ok else 'FAIL'} {rel}{note}")
            if not ok:
                failures.append(rel)
                print("     " + out.replace("\n", "\n     "))
    finally:
        shutil.rmtree(temp, ignore_errors=True)
    total = sum(counts.values())
    print(f"{'FAILED' if failures else 'OK'}: {total} files ({counts['py']} Python, {counts['sh']} shell, "
          f"{counts['js']} JavaScript), {len(failures)} failed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
