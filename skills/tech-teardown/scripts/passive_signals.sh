#!/bin/bash
# passive_signals.sh - passive public-signal sweep of one domain, for the
# tech-teardown skill (~/.claude/skills/tech-teardown/SKILL.md).
#
# Reads only public records and public pages: DNS (with Team Cymru's DNS-based
# IP-owner lookup), robots.txt, the homepage, /.well-known/security.txt, one
# control URL for soft-404 detection, up to 8 status, trust and security
# URLs, the careers page when the homepage links one, the root of
# api.<domain>, app.<domain> and up to 2 app hosts the homepage links, and
# certificate-transparency logs (crt.sh, falling back to Cert Spotter). It
# uses www.<domain> when the bare domain has no address. It honours
# robots.txt for every path it requests on <domain>: the * rules (or a group
# naming tech-teardown) and every group naming Claude or Anthropic, and an
# unreachable robots.txt (no answer or HTTP 5xx) counts as full disallow
# (RFC 9309). It pauses between requests, stops requesting a host after its
# first bot check (a challenge page or HTTP 429), and never logs in, scans
# ports, or requests paths beyond the fixed list above. Token values in DNS
# records and headers are shortened to their first characters.
#
# Usage:   passive_signals.sh <domain> [--skip-ct] [--max-names N]
# Output:  plain text on stdout, one "== Section ==" block per signal type.
# Runtime: usually 20-150 s (crt.sh is the slow part); hard worst case ~8 min.
# Needs:   bash 3.2+, dig, curl, perl, python3 (standard library only).

set -u
export LC_ALL=C

UA='Mozilla/5.0 (compatible; tech-teardown/1.0; passive public-signal check)'
PAUSE=1          # seconds between requests to the company's hosts
MAX_NAMES=60     # certificate-transparency names to print
MAX_PROBES=8     # status, trust and security URLs to probe
SKIP_CT=0

usage() { awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"; }

DOMAIN_RAW=""
while [ $# -gt 0 ]; do
  case "$1" in
    --skip-ct) SKIP_CT=1 ;;
    --max-names) shift; MAX_NAMES="${1:-}" ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "passive_signals.sh: unknown option $1" >&2; exit 2 ;;
    *) DOMAIN_RAW="$1" ;;
  esac
  shift
done
case "$MAX_NAMES" in ''|*[!0-9]*) echo "passive_signals.sh: --max-names needs a number" >&2; exit 2 ;; esac
if [ -z "$DOMAIN_RAW" ]; then usage >&2; exit 2; fi

D=$(printf '%s' "$DOMAIN_RAW" | tr 'A-Z' 'a-z' | sed -E 's#^[a-z][a-z0-9+.-]*://##; s#[/?#].*$##; s#:[0-9]+$##; s#^www\.##; s#\.$##')
if ! printf '%s' "$D" | grep -Eq '^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$'; then
  echo "passive_signals.sh: '$DOMAIN_RAW' is not a domain name" >&2; exit 2
fi
for c in dig curl perl python3; do
  command -v "$c" >/dev/null 2>&1 || { echo "passive_signals.sh: needs $c on PATH" >&2; exit 3; }
done

WORK=$(mktemp -d "${TMPDIR:-/tmp}/tech-teardown.XXXXXX") || exit 3
trap 'rm -rf "$WORK"' EXIT
DATA="$WORK/data"            # downloaded, untrusted content lives only here
mkdir -p "$DATA"
LOG="$WORK/requests.log"; : > "$LOG"

# ---------------------------------------------------------------- helpers ---

# bounded <seconds> <command...>: hard time limit (macOS has no timeout(1)).
bounded() { perl -e 'my $s = shift @ARGV; alarm $s; exec { $ARGV[0] } @ARGV or exit 127;' "$@"; }
pause() { perl -e 'select(undef, undef, undef, $ARGV[0])' "${1:-$PAUSE}"; }
section() { printf '\n== %s ==\n' "$1"; }
indent() { sed 's/^/  /'; }

# dq <type> <name>: one DNS lookup, answers only.
dq() {
  echo "dns" >> "$LOG"
  bounded 15 dig +short +time=4 +tries=2 "$2" "$1" 2>/dev/null | sed '/^;;/d; /^$/d'
}

# fetch <url> <body-file> <header-file|-> <max-seconds> [extra curl args...]
# Prints "<http_code> <final_url> <bytes>"; code 000 means no HTTP answer.
fetch() {
  local url="$1" body="$2" hdr="$3" mt="$4" comp=""; shift 4
  # Only the public certificate logs get --compressed: curl's --max-filesize
  # counts compressed bytes, so a small gzip body from a hostile site could
  # inflate to gigabytes on disk.
  case "$url" in
    https://crt.sh/*|https://api.certspotter.com/*) echo "ct" >> "$LOG"; comp="--compressed" ;;
    *) echo "site" >> "$LOG" ;;
  esac
  [ "$hdr" = "-" ] && hdr="$WORK/discard.h"
  # shellcheck disable=SC2086
  curl -q -sS -L --max-redirs 5 $comp --max-time "$mt" --max-filesize 25000000 \
    -A "$UA" -D "$hdr" -o "$body" -w '%{http_code} %{url_effective} %{size_download}' \
    "$@" "$url" 2>/dev/null
  return 0
}

host_of() { printf '%s' "$1" | sed -E 's#^[a-zA-Z][a-zA-Z0-9+.-]*://##; s#[/:?#].*$##' | tr 'A-Z' 'a-z'; }

title_of() {
  perl -0777 -ne 'if (/<title[^>]*>(.*?)<\/title>/is) { my $t = $1; $t =~ s/\s+/ /g;
    $t =~ s/&amp;/&/g; $t =~ s/&#x27;|&#39;/\x27/g; $t =~ s/&quot;/"/g; $t =~ s/&lt;/</g; $t =~ s/&gt;/>/g;
    $t =~ s/^\s+|\s+$//g; print substr($t, 0, 90) }' "$1" 2>/dev/null
}

# Vendor names that status pages and trust centres reveal in headers or HTML.
vendor_hints() { # vendor_hints <header-file> <body-file>
  { grep -viE '^content-security-policy' "$1" 2>/dev/null; cat "$2" 2>/dev/null; } | grep -Eio 'statuspage\.io|atlassian statuspage|incident\.io|instatus|betteruptime|betterstack|status\.io|sorryapp|statuspal|uptimerobot|vanta|safebase|drata|conveyor|whistic|secureframe|trustcloud|sprinto|oneleet|onetrust|trustarc|hyperproof' \
    | tr 'A-Z' 'a-z' | sort -u | tr '\n' ' ' | sed 's/ $//'
}

# Bot checks. A host that answers one gets no further requests from this run.
BLOCKED=" "
is_blocked() { case "$BLOCKED" in *" $1 "*) return 0 ;; esac; return 1; }
block_host() { is_blocked "$1" || BLOCKED="$BLOCKED$1 "; }

# bot_check <http-code> <header-file> <body-file>: exit 0 when the answer is a
# bot check: HTTP 429, a challenge header, or an error page whose title or
# headers belong to a bot-protection service. A plain 401, 403 or 404 is not.
bot_check() {
  local code="$1" hdr="$2" body="$3" t
  [ "$code" = "429" ] && return 0
  if tr -d '\r' < "$hdr" 2>/dev/null | grep -Eqi '^(cf-mitigated|x-vercel-mitigated):[[:space:]]*challenge|^x-amzn-waf-action:[[:space:]]*(challenge|captcha)'; then
    return 0
  fi
  case "$code" in
    202|401|403|405|503)
      tr -d '\r' < "$hdr" 2>/dev/null | grep -Eqi '^(x-datadome|x-sucuri-block):' && return 0
      t=$(title_of "$body")
      printf '%s' "$t" | grep -Eqi 'just a moment|attention required|security checkpoint|checking (your browser|if the site connection is secure)|verify(ing)? (that )?you are (a )?human|are you a robot|access denied|access to this page has been denied|pardon our interruption|request unsuccessful|captcha|ddos-guard|bot (check|protection|detection)' && return 0
      ;;
  esac
  return 1
}

# note_bot_check <host> <url> <http-code>: report it and block the host (the
# bare domain and www count as one site).
note_bot_check() {
  printf '  BOT CHECK  %s answered HTTP %s with a bot check; no further requests go to %s (record it in Gaps)\n' "$2" "$3" "$1"
  block_host "$1"
  case "$1" in "$D"|"www.$D") block_host "$D"; block_host "www.$D" ;; esac
}

# --------------------------------------------------------- inline programs ---

# Robots.txt evaluation with longest-match semantics (RFC 9309 and Google).
# Modes: "check <file> <agent> <path>..." prints "<path>\tallow|deny";
#        "show <file> <agent>" prints the rules that apply to <agent>.
# A path is allowed only when the group for <agent> (else the * group) and
# the combined rules of every group naming Claude or Anthropic both allow it,
# because the skill runs as Claude.
IFS= read -r -d '' PY_ROBOTS <<'PY' || true
import re, sys
mode, path, agent = sys.argv[1], sys.argv[2], sys.argv[3].lower()
try:
    text = open(path, encoding="utf-8", errors="replace").read()
except OSError:
    text = ""
groups, agents, rules, in_rules, sitemaps = [], [], [], False, []
for raw in text.splitlines():
    line = raw.split("#", 1)[0].strip()
    if ":" not in line:
        continue
    key, val = line.split(":", 1)
    key, val = key.strip().lower(), val.strip()
    if key == "user-agent":
        if in_rules:
            groups.append((agents, rules))
            agents, rules, in_rules = [], [], False
        agents.append(val.lower())
    elif key in ("allow", "disallow") and agents:
        in_rules = True
        rules.append((key == "allow", val))
    elif key == "sitemap":
        sitemaps.append(val)
if agents:
    groups.append((agents, rules))
own = [r for a, r in groups if any(x not in ("", "*") and x in agent for x in a)]
chosen = [x for r in own for x in r] if own else [x for a, r in groups if "*" in a for x in r]
ai = [(a, r) for a, r in groups if any(re.search(r"claude|anthropic", x) for x in a)]
ai_rules = [x for a, r in ai for x in r]
def hit(pattern, p):
    end = pattern.endswith("$")
    body = pattern[:-1] if end else pattern
    rx = "^" + ".*".join(re.escape(s) for s in body.split("*")) + ("$" if end else "")
    return re.match(rx, p) is not None
def allowed(rules, p):
    best = None
    for allow, pat in rules:
        if pat and hit(pat, p):
            if best is None or len(pat) > best[0] or (len(pat) == best[0] and allow):
                best = (len(pat), allow)
    return best is None or best[1]
if mode == "show":
    who = "rules for tech-teardown" if own else "rules for all agents (*)"
    shown = [r for r in chosen if r[1]]
    print(f"{who}: {len(shown)} non-empty")
    for allow, pat in shown[:20]:
        print(("Allow:    " if allow else "Disallow: ") + pat)
    if len(shown) > 20:
        print(f"... {len(shown) - 20} more")
    for s in sitemaps[:3]:
        print("Sitemap:  " + s)
    for a, r in ai[:8]:
        rr = [x for x in r if x[1]]
        print(f"AI-agent group ({', '.join(a)}): {len(rr)} non-empty rules, obeyed by this run too")
        for allow, pat in rr[:40]:
            print(("  Allow:    " if allow else "  Disallow: ") + pat)
        if len(rr) > 40:
            print(f"  ... {len(rr) - 40} more")
    if len(ai) > 8:
        print(f"... {len(ai) - 8} more AI-agent groups")
    if not ai:
        print("AI-agent groups: none name Claude or Anthropic")
else:
    for p in sys.argv[4:]:
        print(p + "\t" + ("allow" if allowed(chosen, p) and allowed(ai_rules, p) else "deny"))
PY

# Certificate-transparency summary. Args: crtsh|certspotter <domain> <cap> <file>...
IFS= read -r -d '' PY_CT <<'PY' || true
import collections, json, re, sys
src, dom, cap, files = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4:]
names, issuers, rows = set(), collections.Counter(), 0
for f in files:
    try:
        data = json.load(open(f, encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        continue
    for row in data if isinstance(data, list) else []:
        rows += 1
        if src == "crtsh":
            vals = str(row.get("name_value", "")).split("\n")
            m = re.search(r'O=(?:"([^"]+)"|([^,]+))', str(row.get("issuer_name", "")))
            if m:
                issuers[(m.group(1) or m.group(2)).strip()] += 1
        else:
            vals = row.get("dns_names") or []
            iss = row.get("issuer") or {}
            if iss.get("friendly_name"):
                issuers[iss["friendly_name"]] += 1
        for n in vals:
            n = n.strip().lower()
            if n.startswith("*."):
                n = n[2:]
            if n == dom or n.endswith("." + dom):
                names.add(n)
order = sorted(names, key=lambda n: (n.count("."), n))
print(f"certificates read: {rows}; unique names under {dom}: {len(order)}; showing {min(cap, len(order))} (shallowest first)")
if issuers:
    print("issuers: " + ", ".join(f"{k} x{v}" for k, v in issuers.most_common(5)))
for n in order[:cap]:
    print(n)
PY

# Status-page components (Atlassian Statuspage API shape, also served by
# incident.io and some others). Args: <file> <cap>
IFS= read -r -d '' PY_COMPONENTS <<'PY' || true
import json, sys
try:
    d = json.load(open(sys.argv[1], encoding="utf-8", errors="replace"))
except (OSError, ValueError):
    print("no components JSON at /api/v2/components.json"); sys.exit(0)
comps = d.get("components") if isinstance(d, dict) else None
if not isinstance(comps, list):
    print("no components JSON at /api/v2/components.json"); sys.exit(0)
cap = int(sys.argv[2])
groups = {c.get("id"): c.get("name") for c in comps if c.get("group")}
leaf = [c for c in comps if not c.get("group")]
page = d.get("page", {}).get("name") if isinstance(d.get("page"), dict) else None
print(f"{len(leaf)} components in {len(groups)} groups" + (f" on status page '{page}'" if page else ""))
for c in leaf[:cap]:
    g = groups.get(c.get("group_id"))
    desc = (c.get("description") or "").strip().replace("\n", " ")
    print("- " + (g + " > " if g else "") + str(c.get("name")) + (f"  ({desc[:80]})" if desc else ""))
if len(leaf) > cap:
    print(f"... {len(leaf) - cap} more")
PY

# TXT records: join quoted strings, shorten long token values (values carry no
# signal; the key names the vendor). SPF and DMARC stay whole.
IFS= read -r -d '' PL_TXT <<'PL' || true
chomp; next unless length;
my @p = (/"((?:[^"\\]|\\.)*)"/g);
my $v = @p ? join('', @p) : $_;
$v =~ s/\\"/"/g;
if ($v !~ /^v=(?:spf1|DMARC1)\b/i) {
  # key=value and key:value
  $v =~ s/([=:])([^\s;=:"]{16,})/$1 . substr($2, 0, 6) . "..."/ge;
  # key and value joined by _ or - (ZOOM_verify_..., SFMC-..., ahrefs-site-verification_...)
  $v =~ s/((?:verify|verification|validation|SFMC)[_-])([^\s;=:"]{12,})/$1 . substr($2, 0, 6) . "..."/gei;
  # a bare random string with no key
  $v =~ s/^(_?)([A-Za-z0-9]{20,})$/$1 . substr($2, 0, 6) . "..."/e;
  $v = substr($v, 0, 56) . "..." if length($v) > 72;
}
print "$v\n";
PL

# Header values: shorten signed tokens (JWT-like) and long random strings.
IFS= read -r -d '' PL_CLEAN <<'PL' || true
sub clean {
  my $v = shift;
  $v =~ s/\beyJ[A-Za-z0-9_-]{8,}(?:\.[A-Za-z0-9_-]*){0,2}/eyJ...(token shortened)/g;
  # a long run of letters and digits; runs with more than two hyphens are
  # word slugs (how-we-built-...-2023), not tokens, and stay whole
  $v =~ s/(?<![A-Za-z0-9_-])(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])([A-Za-z0-9_-]{40,})/(($1 =~ tr|-||) > 2) ? $1 : substr($1, 0, 6) . "..."/ge;
  return $v;
}
PL

# Response headers: redirect hops, then the final response. Cookie values and
# the (separately parsed) CSP body are not printed.
IFS= read -r -d '' PL_HEADERS <<'PL' || true
local $/; my $t = <STDIN>; $t = '' unless defined $t; $t =~ s/\r//g;
my @blocks = grep { /^HTTP\// && !/^HTTP\/\S+ 1\d\d\b/ } split /\n\n+/, $t;
if (!@blocks) { print "  no HTTP response\n"; exit 0 }
my $n = 0;
for my $blk (@blocks[0 .. $#blocks - 1]) {
  my ($status) = $blk =~ /^(HTTP\/\S+ \d+)/;
  my ($loc) = $blk =~ /^location:\s*(.+)$/mi;
  printf "  hop %d: %s -> %s\n", ++$n, $status, defined $loc ? clean($loc) : '?';
}
my @lines = split /\n/, $blocks[-1];
print "  final: $lines[0]\n";
my %skip = map { $_ => 1 } qw(date content-length etag age expires last-modified accept-ranges);
for my $l (@lines[1 .. $#lines]) {
  my ($k, $v) = $l =~ /^([^:]+):\s*(.*)$/ or next;
  my $lk = lc $k;
  next if $skip{$lk};
  if ($lk eq 'set-cookie') { my ($name) = $v =~ /^([^=;]+)/; print "  set-cookie: $name (value hidden)\n"; next }
  if ($lk =~ /^content-security-policy/) { printf "  %s: (%d chars; domains below)\n", $lk, length $v; next }
  $v = clean($v);
  $v = substr($v, 0, 200) . '...' if length($v) > 200;
  print "  $lk: $v\n";
}
PL

# CSP header values (one per line on STDIN) -> hosts. Arg: first-party list.
IFS= read -r -d '' PL_CSP <<'PL' || true
my @fp = split /,/, (shift @ARGV);
my %seen;
while (my $line = <STDIN>) {
  for my $tok (split /[\s;,]+/, $line) {
    $tok = lc $tok; $tok =~ s/^['"]+|['"]+$//g;
    next if $tok =~ /^(?:self|none|unsafe-|strict-dynamic|nonce-|sha\d+-|report-sample|wasm-unsafe-eval)/;
    $tok =~ s{^[a-z][a-z0-9+.-]*://}{};
    $tok =~ s{/.*$}{};
    $tok =~ s{:(?:\d+|\*)$}{};
    next unless $tok =~ /^[a-z0-9*][a-z0-9.*-]*\.[a-z0-9-]+$/;
    next if $tok =~ /^\d{1,3}(?:\.\d{1,3}){3}$/ || $tok =~ /^localhost/;
    $seen{$tok}++;
  }
}
sub fp { my $h = shift; $h =~ s/^\*\.//; for my $d (@fp) { return 1 if $h eq $d || $h =~ /\.\Q$d\E$/ } return 0 }
my @third = grep { !fp($_) } sort keys %seen;
my @first = grep { fp($_) } sort keys %seen;
if (!@third && !@first) { print "  (no hosts in the policy)\n"; exit 0 }
printf "  third-party hosts (%d):\n", scalar @third;
print "    $_\n" for @third;
printf "  first-party hosts (%d): %s\n", scalar @first, join(', ', @first);
PL

# HTML extraction. Args: <mode> <html-file> <first-party list> <final host>
# Modes: assets | anchors | inline | interest | github | ats | careers | apphosts | metacsp
IFS= read -r -d '' PL_HTML <<'PL' || true
my ($mode, $file, $fplist, $final) = @ARGV;
my @fp = split /,/, $fplist;
local $/; open(my $fh, '<', $file) or exit 0; my $h = <$fh>; close $fh; $h = '' unless defined $h;
sub fp { my $x = shift; for my $d (@fp) { return 1 if $x eq $d || $x =~ /\.\Q$d\E$/ } return 0 }
sub host { my $u = shift; return ($u =~ m{^\s*(?:https?:)?//([a-z0-9.-]+\.[a-z0-9-]+)}i) ? lc $1 : '' }
my (%asset, %atag, %anchor);
while ($h =~ /<(script|link|img|iframe|source|embed|video|audio)\b([^>]*)>/gi) {
  my ($t, $a) = (lc $1, $2);
  while ($a =~ /\b(?:src|href|data-src)\s*=\s*["']?\s*((?:https?:)?\/\/[^"'\s>]+)/gi) {
    my $x = host($1); next unless $x;
    $asset{$x}++; $atag{$x}{$t} = 1;
  }
}
my @hrefs;
while ($h =~ /<a\b[^>]*?\bhref\s*=\s*["']\s*([^"'#]+)/gi) { push @hrefs, $1 }
for my $u (@hrefs) { my $x = host($u); $anchor{$x}++ if $x }
if ($mode eq 'assets') {
  for my $x (sort { fp($a) <=> fp($b) || $asset{$b} <=> $asset{$a} || $a cmp $b } keys %asset) {
    printf "  %s %4d  %s  (%s)\n", fp($x) ? '1st' : '3rd', $asset{$x}, $x, join(',', sort keys %{$atag{$x}});
  }
  print "  (none)\n" unless %asset;
} elsif ($mode eq 'anchors') {
  my @k = grep { !fp($_) } sort { $anchor{$b} <=> $anchor{$a} || $a cmp $b } keys %anchor;
  printf "  %4d  %s\n", $anchor{$_}, $_ for @k[0 .. ($#k < 29 ? $#k : 29)];
  print "  ... " . (@k - 30) . " more\n" if @k > 30;
  print "  (none)\n" unless @k;
} elsif ($mode eq 'inline') {
  my %c;
  while ($h =~ m{https?:(?://|\\/\\/|\\u002[fF]\\u002[fF])([a-z0-9][a-z0-9.-]*\.[a-z]{2,})}gi) { $c{lc $1}++ }
  my %stop = map { $_ => 1 } qw(www.w3.org w3.org schema.org ogp.me purl.org xmlns.com json-schema.org);
  my @k = grep { !$asset{$_} && !$anchor{$_} && !$stop{$_} && !fp($_) } sort { $c{$b} <=> $c{$a} || $a cmp $b } keys %c;
  printf "  %4d  %s\n", $c{$_}, $_ for @k[0 .. ($#k < 29 ? $#k : 29)];
  print "  ... " . (@k - 30) . " more\n" if @k > 30;
  print "  (none)\n" unless @k;
} elsif ($mode eq 'interest') {
  my (%seen, @out);
  my $kw = qr{status|trust|secur|sub-?processor|\bdpa\b|privacy|legal|compliance|soc-?2|gdpr|career|jobs|hiring|docs|developer|\bapi\b|blog|engineering|changelog|release-notes|open-?source|github\.com/|community}i;
  for my $u (@hrefs) {
    next if $u =~ /^\s*(?:mailto|tel|javascript):/i;
    my $abs = $u;
    if ($abs =~ m{^//}) { $abs = "https:$abs" } elsif ($abs !~ m{^https?://}i) { $abs =~ s{^\./}{}; $abs = "https://$final" . ($abs =~ m{^/} ? '' : '/') . $abs }
    $abs =~ s{\s+$}{}; $abs =~ s{/$}{} if $abs =~ m{^https?://[^/]+/.+/$};
    next unless $abs =~ $kw;
    next if $abs =~ m{/(?:changelog|blog|news|posts|articles|now)/[^/?]+}i;  # skip individual posts
    next if $abs =~ m{/docs/[^/]+/[^/]+}i;                                  # and deep doc pages
    push @out, $abs unless $seen{lc $abs}++;
  }
  print "  $_\n" for @out[0 .. ($#out < 39 ? $#out : 39)];
  print "  ... " . (@out - 40) . " more\n" if @out > 40;
  print "  (none)\n" unless @out;
} elsif ($mode eq 'github') {
  my %skip = map { $_ => 1 } qw(features pricing about login join signup sponsors enterprise topics marketplace orgs apps collections site security explore trending readme customer-stories solutions resources team why-github contact settings notifications new);
  my %o;
  for my $u (@hrefs) { $o{lc $1}++ if $u =~ m{github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})(?:[/?#"]|$)}i && !$skip{lc $1} }
  print "  github.com/$_ (linked $o{$_}x)\n" for sort { $o{$b} <=> $o{$a} || $a cmp $b } keys %o;
  print "  (none)\n" unless %o;
} elsif ($mode eq 'ats') {
  my @pat = (
    [greenhouse => qr{greenhouse\.io/embed/job_board(?:/js)?\?for=([A-Za-z0-9_-]+)}i],
    [greenhouse => qr{(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?!embed\b)([A-Za-z0-9_-]+)}i],
    [greenhouse => qr{boards-api\.greenhouse\.io/v1/boards/([A-Za-z0-9_-]+)}i],
    [lever => qr{jobs\.(?:eu\.)?lever\.co/([A-Za-z0-9_-]+)}i],
    [lever => qr{api\.(?:eu\.)?lever\.co/v0/postings/([A-Za-z0-9_-]+)}i],
    [ashby => qr{jobs\.ashbyhq\.com/([A-Za-z0-9_.-]+)}i],
    [ashby => qr{api\.ashbyhq\.com/posting-api/job-board/([A-Za-z0-9_.-]+)}i],
    [workable => qr{apply\.workable\.com/(?:api/v\d/(?:widget/)?accounts/)?([A-Za-z0-9_-]+)}i],
    [smartrecruiters => qr{(?:jobs|careers)\.smartrecruiters\.com/([A-Za-z0-9_-]+)}i],
    [recruitee => qr{([a-z0-9-]+)\.recruitee\.com}i],
    [bamboohr => qr{([a-z0-9-]+)\.bamboohr\.com}i],
    [teamtailor => qr{([a-z0-9-]+)\.teamtailor\.com}i],
    [workday => qr{([a-z0-9-]+)\.wd\d+\.myworkdayjobs\.com}i],
    [personio => qr{([a-z0-9-]+)\.jobs\.personio\.(?:de|com)}i],
  );
  my %skip = map { $_ => 1 } qw(api v1 v0 embed www static assets cdn js css careers jobs app);
  my %c;
  for my $p (@pat) { my ($board, $rx) = @$p; while ($h =~ /$rx/g) { my $tk = $1; next if $skip{lc $tk}; $c{"$board\t$tk"}++ } }
  for my $key (sort { $c{$b} <=> $c{$a} || $a cmp $b } keys %c) { my ($board, $tk) = split /\t/, $key; printf "  %-15s token=%s (seen %dx)\n", $board, $tk, $c{$key} }
  print "  (none)\n" unless %c;
} elsif ($mode eq 'careers') {
  for my $u (@hrefs) {
    my $abs = $u; $abs = "https://$final$abs" if $abs =~ m{^/[^/]};
    next unless $abs =~ m{^https?://([^/]+)(/[^?#]*)?}i;
    my ($hh, $pp) = (lc $1, $2 // '/');
    next unless fp($hh) && $pp =~ m{^/(?:[a-z-]+/)?(?:careers|jobs|join-us|join|work-with-us|hiring)(?:/|$)}i;
    print "$abs\n"; last;
  }
} elsif ($mode eq 'apphosts') {
  my (%seen, @out);
  while ($h =~ /<a\b[^>]*?\bhref\s*=\s*["']\s*([^"'#]+)["'][^>]*>(.*?)<\/a>/gis) {
    my ($u, $txt) = ($1, $2);
    $txt =~ s/<[^>]+>/ /g;
    my $x = host($u); next unless $x && fp($x);
    next if $x eq $fp[0] || $x eq "www.$fp[0]" || $x =~ /^(?:api|app)\.\Q$fp[0]\E$/;
    next unless "$u $txt" =~ /log ?in|sign ?in|sign ?up|dashboard|console|portal|open app|go to app|\bapp\b/i;
    push @out, $x unless $seen{$x}++;
  }
  print "$_\n" for @out[0 .. ($#out < 1 ? $#out : 1)];
} elsif ($mode eq 'metacsp') {
  while ($h =~ /<meta\b[^>]*http-equiv\s*=\s*["']?content-security-policy["']?[^>]*>/gi) {
    my $m = $&; print "$1\n" if $m =~ /\bcontent\s*=\s*"([^"]*)"/i || $m =~ /\bcontent\s*=\s*'([^']*)'/i;
  }
}
PL

cleanv() { # cleanv <text>: the text with token-like values shortened
  printf '%s' "$1" | perl -e "$PL_CLEAN"'local $/; my $v = <STDIN>; print clean(defined $v ? $v : "")'
}

robots_allows() { # robots_allows <path>: exit 0 when robots.txt allows us
  [ "${ROBOTS_DENY_ALL:-0}" = 1 ] && return 1
  [ "${ROBOTS_OK:-0}" = 1 ] || return 0
  local r
  r=$(bounded 20 python3 -I -c "$PY_ROBOTS" check "$DATA/robots.txt" tech-teardown "$1" 2>/dev/null | cut -f2)
  [ "$r" != "deny" ]
}

asn_of() { # asn_of <ipv4>: owner of the IP, from Team Cymru's DNS service
  local rev o asn n
  rev=$(printf '%s' "$1" | awk -F. '{print $4"."$3"."$2"."$1}')
  o=$(dq TXT "$rev.origin.asn.cymru.com" | head -1 | tr -d '"')
  asn=$(printf '%s' "$o" | awk -F'|' '{split($1, a, " "); print a[1]}')
  case "$asn" in ''|*[!0-9]*) echo "owner unknown"; return ;; esac
  n=$(dq TXT "AS$asn.asn.cymru.com" | head -1 | tr -d '"' | awk -F'|' '{gsub(/^ +| +$/, "", $5); print $5}')
  echo "AS$asn ${n:-?}"
}

dns_host_line() { # dns_host_line <name>: CNAME chain or A records with owners
  local name="$1" cn a ip
  cn=$(dq CNAME "$name" | head -3 | tr '\n' ' ')
  a=$(dq A "$name" | grep -E '^[0-9.]+$' | head -2)
  if [ -z "$cn" ] && [ -z "$a" ]; then echo "  $name: no A or CNAME record"; return 1; fi
  [ -n "$cn" ] && echo "  $name CNAME $cn"
  for ip in $a; do echo "  $name A $ip ($(asn_of "$ip"))"; done
  return 0
}

# ------------------------------------------------------------------- main ---

echo "# passive_signals.sh $D"
echo "date_checked: $(date -u +%Y-%m-%d) ($(date -u +%H:%M) UTC)"
echo "scope: public DNS, public pages on $D and linked status/trust hosts, public certificate logs"

section "DNS: TXT records on $D (long token values shortened; the key names the vendor)"
TXT=$(dq TXT "$D")
if [ -n "$TXT" ]; then
  TXT_SHORT=$(printf '%s\n' "$TXT" | perl -ne "$PL_TXT" | sort -f)
  printf '%s\n' "$TXT_SHORT" | indent
  SPF=$(printf '%s\n' "$TXT_SHORT" | grep -i '^v=spf1' | head -1)
  if [ -n "$SPF" ]; then
    echo "  -- SPF senders:"
    printf '%s\n' "$SPF" | tr ' ' '\n' | grep -Ei '^[-+~?]?(include:|redirect=|exists:)' | sed 's/^/     /'
  fi
else
  echo "  (none)"
fi

section "DNS: MX, NS, CAA, DMARC, www, apex"
MX=$(dq MX "$D" | sort -n); [ -n "$MX" ] && printf '%s\n' "$MX" | sed 's/^/  MX    /' || echo "  MX    (none)"
NS=$(dq NS "$D" | sort); [ -n "$NS" ] && printf '%s\n' "$NS" | sed 's/^/  NS    /' || echo "  NS    (none)"
CAA=$(dq CAA "$D"); [ -n "$CAA" ] && printf '%s\n' "$CAA" | sed 's/^/  CAA   /' || echo "  CAA   (none: any certificate authority may issue)"
DMARC=$(dq TXT "_dmarc.$D" | perl -ne "$PL_TXT" | sed -E 's/mailto:[^@,; ]+@/mailto:...@/g')
[ -n "$DMARC" ] && printf '%s\n' "$DMARC" | sed 's/^/  DMARC /' || echo "  DMARC (none)"
WWW_OK=0; APEX_OK=0
dns_host_line "www.$D" && WWW_OK=1
dns_host_line "$D" && APEX_OK=1
# The host every HTTP check below uses: the bare domain, else www, else none.
if [ "$APEX_OK" = 1 ]; then HOME_HOST="$D"; elif [ "$WWW_OK" = 1 ]; then HOME_HOST="www.$D"; else HOME_HOST=""; fi
[ "$HOME_HOST" = "www.$D" ] && echo "  $D has no address: the HTTP checks below use www.$D"

section "robots.txt"
ROBOTS_OK=0; ROBOTS_DENY_ALL=0
: > "$DATA/robots.txt"
if [ -z "$HOME_HOST" ]; then
  echo "  skipped: neither $D nor www.$D has an A or CNAME record, so every HTTP check on them is skipped"
else
  pause
  R=$(fetch "https://$HOME_HOST/robots.txt" "$DATA/robots.txt" "$DATA/robots.h" 12)
  RCODE=${R%% *}
  if bot_check "$RCODE" "$DATA/robots.h" "$DATA/robots.txt"; then
    : > "$DATA/robots.txt"
    note_bot_check "$HOME_HOST" "https://$HOME_HOST/robots.txt" "$RCODE"
  elif [ "$RCODE" = "200" ] && grep -Eqi '^[[:space:]]*(user-agent|disallow|allow|sitemap)[[:space:]]*:' "$DATA/robots.txt" 2>/dev/null; then
    ROBOTS_OK=1
    echo "  present: https://$HOME_HOST/robots.txt"
    bounded 20 python3 -I -c "$PY_ROBOTS" show "$DATA/robots.txt" tech-teardown 2>/dev/null | indent
  else
    : > "$DATA/robots.txt"
    case "${RCODE:-000}" in
      000|5[0-9][0-9])
        ROBOTS_DENY_ALL=1
        echo "  robots.txt unreachable (HTTP ${RCODE:-000}): assuming full disallow (RFC 9309), so no page on $HOME_HOST is requested below; rerun later" ;;
      *) echo "  absent or not a robots file (HTTP $RCODE): no crawl rules published" ;;
    esac
  fi
fi

section "HTTP: https://${HOME_HOST:-$D}/ (redirects followed)"
HOME_OK=0
FINAL_HOST="${HOME_HOST:-$D}"
if [ -z "$HOME_HOST" ]; then
  echo "  skipped: no A or CNAME record"
elif is_blocked "$HOME_HOST"; then
  echo "  skipped: bot check on robots.txt"
elif robots_allows "/"; then
  pause
  HOMEPAGE=$(fetch "https://$HOME_HOST/" "$DATA/home.html" "$DATA/home.h" 20)
  HCODE=${HOMEPAGE%% *}
  FINAL_URL=$(printf '%s' "$HOMEPAGE" | awk '{print $2}')
  if [ "$HCODE" = "000" ]; then
    echo "  no HTTP answer from https://$HOME_HOST/ within 20 s"
  else
    FINAL_HOST=$(host_of "$FINAL_URL")
    echo "  final URL: $(cleanv "$FINAL_URL") (HTTP $HCODE, $(wc -c < "$DATA/home.html" | tr -d ' ') bytes of HTML)"
    perl -e "$PL_CLEAN$PL_HEADERS" < "$DATA/home.h"
    T=$(title_of "$DATA/home.html"); [ -n "$T" ] && echo "  page title: $T"
    if bot_check "$HCODE" "$DATA/home.h" "$DATA/home.html"; then
      note_bot_check "$HOME_HOST" "https://$HOME_HOST/" "$HCODE"
      block_host "$FINAL_HOST"
      echo "  the headers above still count as evidence; the HTML checks below are skipped"
    else
      HOME_OK=1
    fi
  fi
elif [ "$ROBOTS_DENY_ALL" = 1 ]; then
  echo "  skipped: robots.txt was unreachable, so every path counts as disallowed: HTML-based checks skipped"
else
  echo "  robots.txt disallows / for this run (the * rules or a Claude or Anthropic group): HTML-based checks skipped"
fi
FP="$D"
FINAL_BASE=$(printf '%s' "$FINAL_HOST" | sed 's/^www\.//')
case "$FINAL_BASE" in
  "$D"|*."$D") ;;
  *) FP="$D,$FINAL_BASE"
     echo "  final URL is on another domain: $FINAL_BASE (the DNS, robots.txt, probe and certificate checks in this output cover $D only; run this script on $FINAL_BASE too)" ;;
esac

section "Content-Security-Policy hosts (what the page is allowed to load; not proof of use)"
if [ "$HOME_OK" = 1 ]; then
  {
    tr -d '\r' < "$DATA/home.h" | awk 'BEGIN{IGNORECASE=1} /^HTTP\//{buf=""} {buf=buf $0 "\n"} END{printf "%s", buf}' \
      | grep -i '^content-security-policy' | sed -E 's/^[^:]*:[[:space:]]*//'
    perl -e "$PL_HTML" metacsp "$DATA/home.html" "$FP" "$FINAL_HOST"
  } > "$DATA/csp.txt"
  if [ -s "$DATA/csp.txt" ]; then perl -e "$PL_CSP" "$FP" < "$DATA/csp.txt"; else echo "  (no CSP header or meta tag)"; fi
else
  echo "  (skipped: no homepage)"
fi

section "HTML: asset hosts (script, link, img, iframe, source tags; count, tags)"
[ "$HOME_OK" = 1 ] && perl -e "$PL_HTML" assets "$DATA/home.html" "$FP" "$FINAL_HOST" || echo "  (skipped: no homepage)"

section "HTML: outbound link hosts (<a href>, third-party only, top 30)"
[ "$HOME_OK" = 1 ] && perl -e "$PL_HTML" anchors "$DATA/home.html" "$FP" "$FINAL_HOST" || echo "  (skipped: no homepage)"

section "HTML: other hosts referenced in inline code or data (top 30)"
[ "$HOME_OK" = 1 ] && perl -e "$PL_HTML" inline "$DATA/home.html" "$FP" "$FINAL_HOST" || echo "  (skipped: no homepage)"

section "HTML: links of interest (status, trust, security, legal, careers, docs, engineering)"
if [ "$HOME_OK" = 1 ]; then
  perl -e "$PL_HTML" interest "$DATA/home.html" "$FP" "$FINAL_HOST" | tee "$DATA/interest.txt"
else
  echo "  (skipped: no homepage)"; : > "$DATA/interest.txt"
fi

section "HTML: GitHub organisations linked from the homepage"
[ "$HOME_OK" = 1 ] && perl -e "$PL_HTML" github "$DATA/home.html" "$FP" "$FINAL_HOST" || echo "  (skipped: no homepage)"

section "security.txt"
if [ -z "$HOME_HOST" ] || is_blocked "$HOME_HOST"; then
  echo "  skipped: no reachable host, or a bot check earlier"
elif robots_allows "/.well-known/security.txt"; then
  pause
  S=$(fetch "https://$HOME_HOST/.well-known/security.txt" "$DATA/security.txt" "$DATA/security.h" 12)
  if bot_check "${S%% *}" "$DATA/security.h" "$DATA/security.txt"; then
    note_bot_check "$HOME_HOST" "https://$HOME_HOST/.well-known/security.txt" "${S%% *}"
  elif [ "${S%% *}" = "200" ] && grep -Eqi '^(contact|policy|expires|hiring|acknowledgments|canonical|encryption|preferred-languages)[[:space:]]*:' "$DATA/security.txt" 2>/dev/null; then
    echo "  present: https://$HOME_HOST/.well-known/security.txt"
    grep -Ei '^(contact|policy|hiring|acknowledgments|canonical|expires)[[:space:]]*:' "$DATA/security.txt" | head -8 | cut -c1-160 | indent
  else
    echo "  absent or not a security.txt file (HTTP ${S%% *})"
  fi
else
  echo "  robots.txt disallows /.well-known/security.txt: skipped"
fi

section "Soft-404 control (does $D answer 200 for a path that cannot exist?)"
SOFT404=0
CONTROL_PATH="/tech-teardown-control-404"
if [ "$HOME_OK" = 1 ] && ! is_blocked "$HOME_HOST" && robots_allows "$CONTROL_PATH"; then
  pause
  C=$(fetch "https://$HOME_HOST$CONTROL_PATH" "$DATA/control.html" "$DATA/control.h" 12)
  CCODE=${C%% *}
  if bot_check "$CCODE" "$DATA/control.h" "$DATA/control.html"; then
    note_bot_check "$HOME_HOST" "https://$HOME_HOST$CONTROL_PATH" "$CCODE"
  elif [ "$CCODE" = "200" ]; then
    SOFT404=1
    echo "  HTTP 200 for $CONTROL_PATH: this site answers 200 for unknown paths, so a 200 below proves nothing; judge by the title"
  else
    echo "  HTTP $CCODE for $CONTROL_PATH: status codes on $D are meaningful"
  fi
else
  echo "  skipped"
fi

section "Status, trust and security pages (linked ones first, then fixed guesses)"
: > "$DATA/candidates.txt"
grep -Ei 'status|trust|sub-?processor|compliance|security\.|/security$' "$DATA/interest.txt" 2>/dev/null \
  | sed 's/^ *//' | grep -E '^https?://' | grep -viE 'github\.com|/blog/|/changelog/' | head -4 >> "$DATA/candidates.txt"
LINKED_STATUS=$(grep -ci 'status' "$DATA/candidates.txt")
LINKED_TRUST=$(grep -ci 'trust' "$DATA/candidates.txt")
GUESSES="https://status.$D https://trust.$D"
# path guesses on the domain need a homepage that answered
[ "$HOME_OK" = 1 ] && GUESSES="$GUESSES https://$HOME_HOST/security https://$HOME_HOST/trust https://$HOME_HOST/subprocessors https://$HOME_HOST/legal/sub-processors"
for g in $GUESSES; do
  # a linked page of the same kind makes the guess redundant
  case "$g" in
    "https://status.$D") [ "$LINKED_STATUS" -gt 0 ] && continue ;;
    "https://trust.$D"|"https://$HOME_HOST/trust") [ "$LINKED_TRUST" -gt 0 ] && continue ;;
  esac
  echo "$g" >> "$DATA/candidates.txt"
done
awk '{k=tolower($0); sub(/\/$/, "", k); if (!seen[k]++) print}' "$DATA/candidates.txt" | head -"$MAX_PROBES" > "$DATA/candidates.uniq"
STATUS_HOST=""
while IFS= read -r url <&3; do
  [ -z "$url" ] && continue
  h=$(host_of "$url")
  if is_blocked "$h"; then echo "  skip  $url (bot check earlier on $h)"; continue; fi
  path=$(printf '%s' "$url" | sed -E 's#^[a-zA-Z]+://[^/]+##'); [ -z "$path" ] && path="/"
  if [ "$h" = "$D" ] || [ "$h" = "www.$D" ]; then
    if ! robots_allows "$path"; then echo "  skip  $url (disallowed by robots.txt)"; continue; fi
  fi
  pause
  P=$(fetch "$url" "$DATA/probe.html" "$DATA/probe.h" 10)
  pc=${P%% *}; pf=$(printf '%s' "$P" | awk '{print $2}')
  if [ "$pc" = "000" ]; then echo "  ---   $url (no answer)"; continue; fi
  fh=$(host_of "$pf")
  if bot_check "$pc" "$DATA/probe.h" "$DATA/probe.html"; then
    note_bot_check "$h" "$url" "$pc"; block_host "$fh"; continue
  fi
  line="  $pc   $url"
  [ "$(printf '%s' "$pf" | sed 's#/$##')" != "$(printf '%s' "$url" | sed 's#/$##')" ] && line="$line -> $(cleanv "$pf")"
  t=$(title_of "$DATA/probe.html"); [ -n "$t" ] && line="$line  title=\"$t\""
  vh=$(vendor_hints "$DATA/probe.h" "$DATA/probe.html"); [ -n "$vh" ] && line="$line  hints: $vh"
  if [ "$SOFT404" = 1 ] && [ "$pc" = "200" ]; then
    case "$fh" in "$D"|"www.$D") line="$line  [soft-404 site: trust the title, not the code]" ;; esac
  fi
  echo "$line"
  first_label=$(printf '%s' "$fh" | sed 's/^www\.//' | cut -d. -f1)
  if [ -z "$STATUS_HOST" ] && [ "$pc" = "200" ]; then
    case "$first_label" in *status*) STATUS_HOST="$fh" ;; esac
  fi
done 3< "$DATA/candidates.uniq"

section "Status-page components"
if [ -n "$STATUS_HOST" ] && is_blocked "$STATUS_HOST"; then
  echo "  skipped: bot check earlier on $STATUS_HOST"
elif [ -n "$STATUS_HOST" ]; then
  echo "  source: https://$STATUS_HOST/api/v2/components.json"
  pause
  SC=$(fetch "https://$STATUS_HOST/api/v2/components.json" "$DATA/components.json" "$DATA/components.h" 12)
  if bot_check "${SC%% *}" "$DATA/components.h" "$DATA/components.json"; then
    note_bot_check "$STATUS_HOST" "https://$STATUS_HOST/api/v2/components.json" "${SC%% *}"
  elif [ "${SC%% *}" = "200" ]; then
    bounded 20 python3 -I -c "$PY_COMPONENTS" "$DATA/components.json" 40 2>/dev/null | indent
  else
    echo "  no components JSON (HTTP ${SC%% *}); read the status page itself"
  fi
else
  echo "  no status page found among the probes"
fi

section "Careers page and job-board hints"
if [ "$HOME_OK" = 1 ]; then
  ATS=$(perl -e "$PL_HTML" ats "$DATA/home.html" "$FP" "$FINAL_HOST")
  CAREERS=$(perl -e "$PL_HTML" careers "$DATA/home.html" "$FP" "$FINAL_HOST" | head -1)
  if printf '%s' "$ATS" | grep -q 'token='; then
    echo "  from the homepage:"; printf '%s\n' "$ATS"
  elif [ -n "$CAREERS" ]; then
    cpath=$(printf '%s' "$CAREERS" | sed -E 's#^[a-zA-Z]+://[^/]+##'); [ -z "$cpath" ] && cpath="/"
    chost=$(host_of "$CAREERS")
    if is_blocked "$chost"; then
      echo "  careers page $CAREERS skipped: bot check earlier on $chost"
    elif robots_allows "$cpath"; then
      pause
      CR=$(fetch "$CAREERS" "$DATA/careers.html" "$DATA/careers.h" 15)
      if bot_check "${CR%% *}" "$DATA/careers.h" "$DATA/careers.html"; then
        note_bot_check "$chost" "$CAREERS" "${CR%% *}"
      else
        echo "  careers page: $CAREERS (HTTP ${CR%% *})"
        perl -e "$PL_HTML" ats "$DATA/careers.html" "$FP" "$FINAL_HOST"
      fi
    else
      echo "  careers page $CAREERS is disallowed by robots.txt: skipped"
    fi
  else
    echo "  no job-board link and no careers link on the homepage"
  fi
else
  echo "  (skipped: no homepage)"
fi

EXTRA="api.$D app.$D"
if [ "$HOME_OK" = 1 ]; then
  for h in $(perl -e "$PL_HTML" apphosts "$DATA/home.html" "$FP" "$FINAL_HOST"); do
    case " $EXTRA " in *" $h "*) ;; *) EXTRA="$EXTRA $h" ;; esac
  done
fi
section "Extra hosts: $(printf '%s' "$EXTRA" | sed 's/ /, /g') (DNS, then one HEAD request each)"
echo "  (api. and app. always; other hosts only when the homepage links them as login, dashboard or console)"
for name in $EXTRA; do
  if dns_host_line "$name"; then
    if is_blocked "$name"; then echo "    skipped: bot check earlier on $name"; continue; fi
    pause
    echo "site" >> "$LOG"
    curl -q -sS -I --max-time 10 -A "$UA" "https://$name/" 2>/dev/null | tr -d '\r' > "$DATA/extra.h"
    ec=$(awk '/^HTTP\//{c=$2} END{print c}' "$DATA/extra.h")
    if bot_check "${ec:-000}" "$DATA/extra.h" /dev/null; then
      note_bot_check "$name" "https://$name/" "${ec:-000}"
      continue
    fi
    grep -viE '^(date|content-length|etag|expires|last-modified|age|accept-ranges|vary|content-security-policy[^:]*):' "$DATA/extra.h" \
      | perl -ne "$PL_CLEAN"'chomp; next unless length; if (/^set-cookie:\s*([^=;]+)/i) { print "    set-cookie: $1 (value hidden)\n"; next } $_ = clean($_); $_ = substr($_, 0, 160) . "..." if length > 160; print "    $_\n"' \
      | head -18
  fi
done

section "Certificate transparency (subdomain names from public certificate logs)"
if [ "$SKIP_CT" = 1 ]; then
  echo "  skipped (--skip-ct)"
else
  CT_DONE=0
  for attempt in 1 2; do
    t0=$(date +%s)
    CR=$(fetch "https://crt.sh/?q=%25.$D&output=json&exclude=expired" "$DATA/crtsh.json" - 75)
    t1=$(date +%s)
    if [ "${CR%% *}" = "200" ] && head -c 1 "$DATA/crtsh.json" 2>/dev/null | grep -q '\['; then
      echo "  source: crt.sh, unexpired certificates (https://crt.sh/?q=%25.$D)"
      bounded 60 python3 -I -c "$PY_CT" crtsh "$D" "$MAX_NAMES" "$DATA/crtsh.json" 2>/dev/null | indent
      CT_DONE=1; break
    fi
    echo "  crt.sh attempt $attempt: HTTP ${CR%% *} after $((t1 - t0)) s"
    [ "${CR%% *}" = "429" ] && break      # rate limit: no retry
    [ $((t1 - t0)) -gt 20 ] && break      # slow failure: do not hammer it again
    pause 5
  done
  if [ "$CT_DONE" = 0 ]; then
    CS1=$(fetch "https://api.certspotter.com/v1/issuances?domain=$D&include_subdomains=true&expand=dns_names&expand=issuer" "$DATA/cs1.json" - 30)
    if [ "${CS1%% *}" = "200" ]; then
      CS_FILES=("$DATA/cs1.json")
      last=$(bounded 20 python3 -I -c 'import json,sys; d=json.load(open(sys.argv[1])); print(d[-1]["id"] if isinstance(d, list) and len(d) == 100 else "")' "$DATA/cs1.json" 2>/dev/null)
      if [ -n "$last" ]; then
        pause
        CS2=$(fetch "https://api.certspotter.com/v1/issuances?domain=$D&include_subdomains=true&expand=dns_names&expand=issuer&after=$last" "$DATA/cs2.json" - 30)
        [ "${CS2%% *}" = "200" ] && CS_FILES+=("$DATA/cs2.json")
      fi
      echo "  source: Cert Spotter fallback, first pages only (https://api.certspotter.com/v1/issuances?domain=$D)"
      bounded 60 python3 -I -c "$PY_CT" certspotter "$D" "$MAX_NAMES" "${CS_FILES[@]}" 2>/dev/null | indent
    else
      echo "  Cert Spotter: HTTP ${CS1%% *}. Certificate logs unavailable now; try https://crt.sh/?q=%25.$D later"
    fi
  fi
fi

section "Requests made"
printf '  to the company and its linked hosts: %s; to certificate logs: %s; DNS lookups: %s\n' \
  "$(grep -c '^site$' "$LOG")" "$(grep -c '^ct$' "$LOG")" "$(grep -c '^dns$' "$LOG")"
if [ "$BLOCKED" != " " ]; then
  echo "  bot checks met on:$BLOCKED(nothing further was sent to them; record each in Gaps)"
else
  echo "  bot checks met: none"
fi
