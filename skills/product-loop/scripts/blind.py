#!/usr/bin/env python3
"""Blind a bake-off draft before a judge sees it.

    python3 -I ~/.claude/skills/product-loop/scripts/blind.py <in.md> <out.md> [--headings <file>]

Removes what could tell a judge who wrote the draft, and nothing else:
  - self-identification ("As Claude, I ...", "I'm an AI ...", a "Written by GPT" byline), as whole sentences
  - colour math markup ($$\\color{...}{\\text{...}}$$); its plain sentence stays
  - emoji (check marks, crosses and stars stay: drafts use them in pass/fail tables)
  - harness and tool-log lines ([tool], model:, tools:, provider:, sandbox:, session id:, -------- ...)
  - trailing signatures ("-- Codex", "Best, Claude")
Technical vendor and product names stay: "Google Cloud Run" or "the OpenAI embeddings API" is design content.
Every removal is listed in <out.md>.removed.txt so the orchestrator can confirm nothing substantive went.

With --headings, every heading in the file (one per line) must appear in the draft, in order.
Exit codes: 0 OK; 2 a required heading is missing or out of order (the output is still written);
1 a usage or file error.
"""
import os
import re
import sys

MODEL = r"(?:Claude(?:\s+(?:Code|Opus|Sonnet|Haiku))?|ChatGPT|GPT[-\w.]*|Codex|Gemini|an?\s+AI(?:\s+(?:assistant|model|language\s+model))?|an?\s+(?:large\s+)?language\s+model|an?\s+LLM|an?\s+assistant)"
SELF_ID = [
    # a sentence that opens "As Claude, I recommend ..." or "As an AI language model, we ..."
    re.compile(r"^\W*as\s+" + MODEL + r"\s*,\s*(?:I|we)\b", re.I),
    # "I am Claude", "I'm an AI assistant", "I'm Codex"
    re.compile(r"\bI(?:\s+am|'m|’m)\s+" + MODEL + r"\b", re.I),
    # a sentence that opens "As an AI, ..." or "As a language model, ..."
    re.compile(r"^\W*as\s+an?\s+(?:AI|(?:large\s+)?language\s+model|LLM)\b[^,]{0,20},", re.I),
]
BYLINE = re.compile(
    r"^\W*(?:this\s+(?:design|draft|document|proposal)\s+(?:was\s+)?|draft\s+)?"
    r"(?:written|drafted|generated|authored|prepared|produced|created)\s+by\s+" + MODEL + r"\b[\w\s.()-]{0,30}\W*$", re.I)
SIGNATURE = re.compile(
    r"^\s*(?:(?:[-–—]{1,2}|~)\s*" + MODEL + r"\b.*|(?:best|regards|cheers|thanks|signed|sincerely)[,.!]?\s+" + MODEL + r"\b.*|" + MODEL + r"\s*\((?:Anthropic|OpenAI|Google)\)\s*)$", re.I)
TOOL_LOG = re.compile(
    r"^\s*(?:\[tool\]|model:\s|tools:\s|provider:\s|approval:\s|sandbox:\s|reasoning effort:\s|reasoning summaries:\s|"
    r"session id:\s|workdir:\s|result:\s*(?:ok|error)\b|tokens used\b|OpenAI Codex v|-{8,}\s*$)")
COLOUR = re.compile(r"\$\$\s*\\color\{[^}]*\}\s*\{\s*\\text\{(.*?)\}\s*\}\s*\$\$")
LATEX_ESCAPES = [("\\$", "$"), ("\\%", "%"), ("\\&", "&"), ("\\#", "#"), ("\\_", "_"), ("\\{", "{"), ("\\}", "}")]
KEEP_SYMBOLS = {0x2713, 0x2714, 0x2717, 0x2718, 0x2605, 0x2606}   # ✓ ✔ ✗ ✘ ★ ☆
EMOJI_RANGES = [(0x1F000, 0x1FAFF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0x1F1E6, 0x1F1FF), (0xFE00, 0xFE0F),
                (0x200D, 0x200D), (0x20E3, 0x20E3), (0x231A, 0x231B), (0x23E9, 0x23FA), (0x24C2, 0x24C2),
                (0x25AA, 0x25AB), (0x25B6, 0x25B6), (0x25C0, 0x25C0), (0x25FB, 0x25FE), (0x3030, 0x3030),
                (0x303D, 0x303D), (0x3297, 0x3299)]


def is_emoji(ch):
    code = ord(ch)
    if code in KEEP_SYMBOLS:
        return False
    return any(lo <= code <= hi for lo, hi in EMOJI_RANGES)


def split_sentences(line):
    """Split a line into sentences, keeping the separators attached."""
    parts = re.split(r"(?<=[.!?])(\s+)", line)
    out, buf = [], ""
    for part in parts:
        buf += part
        if not part.strip():
            out.append(buf)
            buf = ""
    if buf:
        out.append(buf)
    return out


def unwrap_colour(match):
    text = match.group(1)
    for esc, plain in LATEX_ESCAPES:
        text = text.replace(esc, plain)
    return text


def blind(lines):
    out, removed, fence = [], [], False
    for number, raw in enumerate(lines, 1):
        line = raw.rstrip("\n")
        if re.match(r"^\s*(```|~~~)", line):
            fence = not fence
            out.append(line)
            continue
        if not fence and TOOL_LOG.match(line):
            removed.append("L%d tool-log line: %s" % (number, line.strip()))
            continue
        if not fence and BYLINE.match(line):
            removed.append("L%d byline: %s" % (number, line.strip()))
            continue
        new = COLOUR.sub(unwrap_colour, line)
        if new != line:
            removed.append("L%d colour markup (plain text kept): %s" % (number, line.strip()))
            line = new
        if not fence:
            kept = []
            for sentence in split_sentences(line):
                if any(p.search(sentence) for p in SELF_ID):
                    removed.append("L%d self-identification: %s" % (number, sentence.strip()))
                else:
                    kept.append(sentence)
            new = "".join(kept)
            if new != line and not new.strip():
                line = None
            else:
                line = new
        if line is None:
            continue
        stripped = "".join(ch for ch in line if not is_emoji(ch))
        if stripped != line:
            gone = "".join(ch for ch in line if is_emoji(ch))
            removed.append("L%d emoji: %s" % (number, gone))
            lead = len(stripped) - len(stripped.lstrip())
            line = (stripped[:lead] + re.sub(r"[ \t]{2,}", " ", stripped[lead:])).rstrip()
            if not line.strip() and raw.strip():
                continue
        out.append(line)
    # trailing signatures: the last non-empty lines
    while out and not out[-1].strip():
        out.pop()
    for _ in range(3):
        if out and SIGNATURE.match(out[-1]):
            removed.append("end signature: %s" % out[-1].strip())
            out.pop()
            while out and not out[-1].strip():
                out.pop()
    return out, removed


def norm_heading(text):
    text = re.sub(r"^#+\s*", "", text.strip())
    text = re.sub(r"^\d+[.)]?\s+", "", text)
    text = text.strip().rstrip(":").strip().lower()
    return " ".join(text.split())


def heading_problems(lines, required):
    found = [(i, norm_heading(l)) for i, l in enumerate(lines) if re.match(r"^#{1,6}\s+\S", l)]
    problems, pos = [], -1
    for req in required:
        want = norm_heading(req)
        hit = next((i for i, h in found if h == want or h.startswith(want)), None)
        if hit is None:
            problems.append("missing heading: %s" % req.strip())
        elif hit < pos:
            problems.append("heading out of order: %s" % req.strip())
        else:
            pos = hit
    return problems


def main(argv):
    args = list(argv)
    headings = None
    if "--headings" in args:
        i = args.index("--headings")
        if i + 1 >= len(args):
            print("usage: blind.py <in.md> <out.md> [--headings <file>]", file=sys.stderr)
            return 1
        headings = args[i + 1]
        del args[i:i + 2]
    if len(args) != 2:
        print("usage: blind.py <in.md> <out.md> [--headings <file>]", file=sys.stderr)
        return 1
    src, dst = args
    try:
        with open(src, encoding="utf-8", errors="replace") as handle:
            lines = handle.read().split("\n")
        required = []
        if headings:
            with open(headings, encoding="utf-8") as handle:
                required = [l for l in handle.read().split("\n") if l.strip()]
    except OSError as err:
        print("error: %s" % err, file=sys.stderr)
        return 1
    out, removed = blind(lines)
    os.makedirs(os.path.dirname(os.path.abspath(dst)), exist_ok=True)
    with open(dst, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out).rstrip("\n") + "\n")
    with open(dst + ".removed.txt", "w", encoding="utf-8") as handle:
        handle.write("\n".join(removed) + ("\n" if removed else "nothing removed\n"))
    print("blinded %s -> %s (%d removals listed in %s.removed.txt)" % (src, dst, len(removed), dst))
    problems = heading_problems(out, required) if required else []
    for p in problems:
        print(p)
    return 2 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
