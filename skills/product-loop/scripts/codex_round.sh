#!/usr/bin/env bash
# product-loop: read-only Codex calls under a process-group watchdog.
#   codex_round.sh start  <run> <prompt-file> <round>                review round 1, new thread
#   codex_round.sh resume <run> <thread-uuid> <prompt-file> <round>  later rounds, same thread
#   codex_round.sh once   <run> <prompt-file> <out-file>             one-shot, ephemeral (builder check, fallback judge)
# Relative prompt and out paths are read from <run>. Every mode runs from <run>, because
# `codex exec resume` only finds threads started in the same folder.
# Env: PL_CODEX_TIMEOUT (seconds, default 1800); PL_CODEX_EFFORT (unset keeps ~/.codex/config.toml,
#      else adds -c model_reasoning_effort="<value>"); PL_CODEX_MODEL (unset keeps the config model,
#      else adds -m <name>, for a login that refuses the config model).
# The last line printed is exactly one status line:
#   OK round=<r> verdict=APPROVED|REVISE|MISSING thread=<uuid|none> sha256=<h12|none> time=<s>s
#   FAILED round=<r> reason=<text>
#   TIMEOUT round=<r> after=<s>s
# Exit: 0 only for OK, 1 FAILED, 124 TIMEOUT, 2 usage error.
#
# Read-only flags copied from codex-review (verified there on 2026-06-04); keep them in sync with it:
# `codex exec` gets -s read-only; `codex exec resume` rejects -s, so it gets -c sandbox_mode="read-only",
# or it would inherit config.toml's sandbox and could write. The prompt goes on stdin ("-"), which also
# avoids the non-TTY stdin hang. Never --last (parallel sessions), and no -m unless PL_CODEX_MODEL is set (the config model is the user's).
# Isolation flags, the same as idea-tournament's CODEX_ISOLATION (workflow/tournament.js) and
# blind-council's codex seat: the read-only sandbox covers only Codex's own shell and patch tools, while
# plugins, ChatGPT apps, MCP servers, image generation, hooks and the notify command run outside it. So
# every mode turns them all off, --ignore-rules drops exec-policy rules that could let a command run
# unsandboxed, the reviewer's shell inherits only core environment variables (PATH, HOME and the like),
# and the skills list stays out of its instructions. tests/test_codex_round.py checks every mode.
# Portable to macOS bash 3.2: no arrays, no coreutils `timeout`.
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
TIMEOUT="${PL_CODEX_TIMEOUT:-1800}"
EFFORT="${PL_CODEX_EFFORT:-}"
MODEL="${PL_CODEX_MODEL:-}"
UUID_RE='^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
ROUND="?"
CODEX_OFF="--disable plugins --disable apps --disable image_generation --disable hooks"

usage() {
  sed -n '2,5p' "$0" | sed 's/^# \{0,1\}//'
  echo "env: PL_CODEX_TIMEOUT (default 1800 s), PL_CODEX_EFFORT (default: the config's effort),"
  echo "     PL_CODEX_MODEL (default: the config's model)"
}

failed() { echo "FAILED round=$ROUND reason=$*"; exit 1; }

MODE="${1:-}"
[ $# -ge 1 ] && shift
case "$MODE" in
  start)  [ $# -eq 3 ] || { usage >&2; exit 2; }; RUN="$1"; PROMPT="$2"; ROUND="$3" ;;
  resume) [ $# -eq 4 ] || { usage >&2; exit 2; }; RUN="$1"; THREAD="$2"; PROMPT="$3"; ROUND="$4" ;;
  once)   [ $# -eq 3 ] || { usage >&2; exit 2; }; RUN="$1"; PROMPT="$2"; OUT="$3"; ROUND="once" ;;
  -h|--help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac
case "$ROUND" in once) ;; ''|*[!0-9]*|0) echo "ERROR: round must be a positive whole number" >&2; exit 2 ;; esac
case "$TIMEOUT" in ''|*[!0-9]*|0) echo "ERROR: PL_CODEX_TIMEOUT must be a positive whole number of seconds" >&2; exit 2 ;; esac
if [ -n "$EFFORT" ]; then
  case "$EFFORT" in *[!a-z]*) echo "ERROR: PL_CODEX_EFFORT must be a lowercase word, such as high" >&2; exit 2 ;; esac
fi
if [ -n "$MODEL" ]; then
  case "$MODEL" in *[!A-Za-z0-9._-]*) echo "ERROR: PL_CODEX_MODEL must be a plain model name" >&2; exit 2 ;; esac
fi

# Refuse a bad thread id before any call: a garbage id can silently resume the newest session.
if [ "$MODE" = resume ] && ! printf '%s' "$THREAD" | grep -Eq "$UUID_RE"; then
  failed "malformed thread id '$THREAD'; resume only the UUID saved in .codex/thread.txt"
fi

[ -d "$RUN" ] || failed "run folder $RUN not found"
cd "$RUN" || failed "cannot enter $RUN"
RUN_ABS="$(pwd -P)"
abspath() { case "$1" in /*) printf '%s\n' "$1" ;; *) printf '%s/%s\n' "$RUN_ABS" "$1" ;; esac; }
PROMPT_ABS="$(abspath "$PROMPT")"
[ -s "$PROMPT_ABS" ] || failed "prompt file $PROMPT is missing or empty"
command -v codex >/dev/null 2>&1 || failed "codex CLI not found on PATH"

plan_hash() { python3 -I "$SCRIPT_DIR/state.py" hash "$RUN_ABS" PLAN.md 2>/dev/null | awk '{print $1}'; }
SHA=""; SHA12="none"
if [ "$MODE" != once ]; then
  [ -f PLAN.md ] || failed "PLAN.md not found in $RUN_ABS"
  SHA="$(plan_hash)"
  [ -n "$SHA" ] || failed "cannot hash PLAN.md"
  SHA12="$(printf '%s' "$SHA" | cut -c1-12)"
  echo "PLAN.md sha256=$SHA (pass it to state.py approve --expect)"
elif [ -f PLAN.md ]; then
  SHA="$(plan_hash)"; SHA12="$(printf '%s' "$SHA" | cut -c1-12)"
fi
mkdir -p .codex || failed "cannot create $RUN_ABS/.codex"

# Prints the name of each MCP server Codex would start for the reviewer, one per line (as in
# blind-council's codex seat). config.toml can hold tokens, so the fallback prints section names only.
codex_mcp_servers() {
  codex mcp list --json $CODEX_OFF 2>/dev/null \
    | python3 -I -c 'import json, sys
for server in json.load(sys.stdin):
    if isinstance(server, dict) and server.get("enabled") and server.get("name"):
        print(server["name"])' 2>/dev/null && return 0
  sed -n 's/^\[mcp_servers\.\([^].]*\)\][[:space:]]*$/\1/p' "${CODEX_HOME:-$HOME/.codex}/config.toml" 2>/dev/null
  return 0
}
MCP_OFF=""
while IFS= read -r name; do
  [ -n "$name" ] || continue
  case "$name" in
    *[!A-Za-z0-9_-]*)   # a -c override cannot name it, and a server left on runs outside the sandbox
      failed "the Codex MCP server '$name' cannot be turned off for the review; give it a name of letters, digits, - and _ in ~/.codex/config.toml" ;;
  esac
  MCP_OFF="$MCP_OFF $name"
done <<EOF
$(codex_mcp_servers)
EOF
echo "codex isolation: plugins, apps, image generation, hooks, notify, exec-policy rules and the skills list off; shell environment: core variables only; MCP servers off:${MCP_OFF:- none}"

case "$MODE" in
  start)
    VERDICT=".codex/verdict-$ROUND.txt"; EVENTS=".codex/events-$ROUND.jsonl"; ERRLOG=".codex/stderr-$ROUND.log"
    set -- exec -s read-only --skip-git-repo-check --json -o "$VERDICT" ;;
  resume)
    echo "resuming Codex thread $THREAD from $RUN_ABS"
    VERDICT=".codex/verdict-$ROUND.txt"; EVENTS=".codex/events-$ROUND.jsonl"; ERRLOG=".codex/stderr-$ROUND.log"
    set -- exec resume "$THREAD" -c 'sandbox_mode="read-only"' --skip-git-repo-check --json -o "$VERDICT" ;;
  once)
    VERDICT="$(abspath "$OUT")"; EVENTS="$VERDICT.log"; ERRLOG="$VERDICT.log"
    mkdir -p "$(dirname "$VERDICT")" || failed "cannot create the folder of $OUT"
    set -- exec -s read-only --skip-git-repo-check --ephemeral -o "$VERDICT" ;;
esac
set -- "$@" --ignore-rules $CODEX_OFF \
  -c skills.include_instructions=false -c 'notify=[]' -c 'shell_environment_policy.inherit="core"'
for name in $MCP_OFF; do set -- "$@" -c "mcp_servers.$name.enabled=false"; done
if [ -n "$EFFORT" ]; then set -- "$@" -c "model_reasoning_effort=\"$EFFORT\""; fi
if [ -n "$MODEL" ]; then set -- "$@" -m "$MODEL"; fi
set -- "$@" -
rm -f "$VERDICT"

# ---- watchdog: copied from blind-council's scripts/council.sh (run_limited); keep in sync ----
# idea-tournament's WATCHDOG (workflow/tournament.js) is the same code on one line.
# run_limited <seconds> <command...>: run the command in its own process group and cap
# its run time. On timeout, TERM the whole group and every descendant of the command,
# KILL them 5 s later, and exit 124. INT, TERM or HUP sent to the watchdog (Ctrl-C) stop
# them the same way. The group kill matters: the codex npm wrapper forwards only INT,
# TERM and HUP to its native binary, so killing the wrapper alone leaves codex running.
# The descendant kill matters too: codex starts each shell command in a process group of
# its own, which a group kill misses. The descendants are read from ps before any signal.
run_limited() {
  perl -e '
    use strict; use POSIX ":sys_wait_h";
    my $secs = shift @ARGV;
    my $pid = fork();
    die "watchdog: fork failed: $!\n" unless defined $pid;
    if ($pid == 0) {
      setpgrp(0, 0);
      exec { $ARGV[0] } @ARGV;
      print STDERR "cannot run $ARGV[0]: $!\n";
      POSIX::_exit(127);
    }
    setpgrp($pid, $pid);
    my ($status, $done, $timed_out) = (0, 0, 0);
    my $reap = sub {
      if (!$done && waitpid($pid, $_[0]) == $pid) { $status = $?; $done = 1; }
      return $done;
    };
    my $tree = sub {
      my (%kids, @all);
      for (`ps -A -o pid= -o ppid=`) { my ($p, $pp) = split " "; push @{ $kids{$pp} }, $p if defined $pp; }
      my @todo = ($pid);
      while (@todo) { my $p = shift @todo; for my $c (@{ $kids{$p} || [] }) { push @all, $c; push @todo, $c; } }
      return @all;
    };
    my $stop = sub {
      my @desc = $tree->();
      kill "TERM", -$pid, @desc;
      for (1 .. 50) { $reap->(WNOHANG); last unless kill 0, -$pid, @desc; select(undef, undef, undef, 0.1); }
      kill "KILL", -$pid, @desc;
    };
    $SIG{ALRM} = sub { $timed_out = 1; $stop->(); };
    $SIG{$_} = sub { $stop->(); $reap->(0); exit 130; } for qw(INT TERM HUP);
    alarm $secs;
    $reap->(0) until $done || $timed_out;
    alarm 0;
    $reap->(0) until $done;
    exit 124 if $timed_out;
    exit(($status & 127) ? 128 + ($status & 127) : $status >> 8);
  ' "$@"
}
# ---- end of the copied watchdog ----

thread_from_events() {
  python3 -I -c '
import json, sys
with open(sys.argv[1], encoding="utf-8", errors="replace") as handle:
    for line in handle:
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("type") == "thread.started" and event.get("thread_id"):
            print(event["thread_id"])
            break
' "$1" 2>/dev/null
}

verdict_of() {   # the last line that reads VERDICT: APPROVED or VERDICT: REVISE, ignoring bold or code marks
  local v
  [ -s "$1" ] || { echo MISSING; return; }
  v="$(sed -e 's/[[:space:]]*$//' -e 's/^[*_`[:space:]]*//' -e 's/[*_`]*$//' "$1" \
        | grep -E '^VERDICT: (APPROVED|REVISE)$' | tail -1 | sed 's/^VERDICT: //')"
  echo "${v:-MISSING}"
}

first_error() {   # one short error line from a log, with anything token-like masked
  grep -E -m1 '(^|[^a-z])(error|Error|ERROR)' "$1" 2>/dev/null | cut -c1-200 \
    | sed -E 's/(sk-|Bearer )[A-Za-z0-9._-]+/\1<masked>/g; s/[A-Za-z0-9_]{32,}/<masked>/g'
}

t0=$(date +%s)
if [ "$EVENTS" = "$ERRLOG" ]; then
  run_limited "$TIMEOUT" codex "$@" < "$PROMPT_ABS" > "$EVENTS" 2>&1
else
  run_limited "$TIMEOUT" codex "$@" < "$PROMPT_ABS" > "$EVENTS" 2> "$ERRLOG"
fi
rc=$?
secs=$(( $(date +%s) - t0 ))

if [ "$rc" -eq 124 ]; then echo "TIMEOUT round=$ROUND after=${secs}s"; exit 124; fi
[ "$rc" -eq 130 ] && failed "interrupted after ${secs}s"
if [ "$rc" -ne 0 ]; then
  err="$(first_error "$ERRLOG")"
  failed "codex exit $rc${err:+: $err}; see $ERRLOG"
fi
if [ "$MODE" != once ] && [ "$(plan_hash)" != "$SHA" ]; then
  failed "PLAN.md changed while the round ran; the round reviewed an older version, so run it again"
fi

case "$MODE" in
  start)
    tid="$(thread_from_events "$EVENTS")"
    if [ -z "$tid" ] && [ ! -s "$VERDICT" ]; then
      failed "no verdict file and no thread.started event; stop and check codex login and the model (see $ERRLOG)"
    fi
    [ -n "$tid" ] || failed "no thread.started event, so the thread cannot be resumed; the review text is in $VERDICT"
    printf '%s' "$tid" | grep -Eq "$UUID_RE" || failed "thread id '$tid' is not a UUID"
    [ -s "$VERDICT" ] || failed "no verdict file for thread $tid (see $ERRLOG)"
    printf '%s\n' "$tid" > .codex/thread.txt ;;
  resume)
    tid="$(thread_from_events "$EVENTS")"
    if [ -n "$tid" ] && [ "$tid" != "$THREAD" ]; then
      failed "codex resumed thread $tid, not the requested $THREAD"
    fi
    tid="$THREAD"
    [ -s "$VERDICT" ] || failed "no verdict file for thread $tid (see $ERRLOG)" ;;
  once)
    tid="none"
    [ -s "$VERDICT" ] || failed "no answer in $OUT (see $OUT.log)" ;;
esac
echo "OK round=$ROUND verdict=$(verdict_of "$VERDICT") thread=$tid sha256=$SHA12 time=${secs}s"
exit 0
