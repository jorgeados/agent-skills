# Builder check: <product>

<!-- Steps 7i and 7j append one section per check and never replace one. codex-build and to-tickets skip their own builder check when a section ends with the spec's current Spec hash, the output of git hash-object PLAN.md. -->

## PLAN.md, <YYYY-MM-DD>
Checked: sha256 <first 12 characters of PLAN.md's hash before the answers>
After answers: sha256 <first 12 characters after the answers>
Readers: <fresh subagent; Codex once, when it ran>
1. Q: <the reader's question> — Changes: <what its answer changes> — A: <the answer> — By: <run files, Claude's call, or the user>

<!-- When no reader had a question, the list is the single line NONE. -->
High-cost open: 0
Spec hash: <the output of git hash-object PLAN.md, run after the last edit>
