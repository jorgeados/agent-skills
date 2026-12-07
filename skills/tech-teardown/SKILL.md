---
name: tech-teardown
description: Tech-stack and architecture teardown of a competitor from passive public signals. Use for a tech teardown or "what is <company> built with", or to fill the Tech stack signals field in startup-design's competitor wave and product-loop step 5.
---

# Tech Teardown

Work out what a competitor runs on, layer by layer, from what it publishes about itself. The output is only as good as its grading. Every Evidence row carries a **strength**: strong (disclosed by the company), medium (detected from outside) or weak (hinted). Every inference carries a **confidence**: high, medium or low. A disclosure beats a detection, and a detection beats a guess. The rubric is [references/grading.md](references/grading.md).

The teardown is **passive**: it reads only what a visitor or a search engine could read.

## Inputs and output

`/tech-teardown <domain> [<domain> ...] [github=<org>] [run=<dir>]`

- **Domains**: one or more. `<domain>` always means the bare form: lowercase, with no scheme, path, port or leading `www.` (`https://www.Linear.app/x` becomes `linear.app`). Use that form in every file name, in the title and in `--domain`; the script's first line (`# passive_signals.sh linear.app`) shows it. Given a company name instead, find its domain with one search, and ask the user which company is meant when two share the name.
- **`github=`**: optional. For one domain, `github=<org>`. For several, `github=<domain>:<org>,<domain>:<org>`. Without it, use the organisation that the homepage links (the script lists it). Either way, confirm it as Open source in [references/sources.md](references/sources.md) describes; with no confirmed organisation, record "none confirmed" and move on.
- **`run=`**: optional run folder, such as product-loop's `./product-loop/<slug>/`. A folder whose path contains spaces comes in double quotes: `run="<dir>"`.

| Mode | Teardown file | Raw signals |
|---|---|---|
| `run=<dir>` | `<dir>/competitors/teardown-<domain>.md` | `<dir>/competitors/raw/` |
| standalone | `./teardowns/teardown-<domain>.md` | `./teardowns/raw/` |

Call the teardown folder `<out>`. The file follows [references/teardown-template.md](references/teardown-template.md) exactly, with six sections: Summary; Evidence; Stack by layer; Inferred architecture; Tech stack signals; Gaps and next checks. Other skills read those headings, so keep them. This skill writes only `<out>/teardown-<domain>.md` and files in `<out>/raw/`. A caller, such as product-loop step 5 or startup-design's competitor wave, pastes the Tech stack signals paragraph into its own competitor profile.

Cost per domain: about 25 to 40 HTTP requests, half of them made by the scripts. The scripts usually finish within a minute each; a slow crt.sh or Wayback Machine can stretch one to 9 minutes. Reading and writing take longer.

## Stay passive

Read public pages and public records the way a visitor would: a few requests per site, at least a second apart, within the request budget and the robots rules in [references/sources.md](references/sources.md). The scripts pace themselves and honour robots.txt. Fetch only URLs that a page, a search result or a documented public API points to, such as a status page's `/api/v2/incidents.json`; the script's fixed probes are the only guessed paths. Hard limits: no port scans, vulnerability probes, login or sign-up attempts, or crawling.

A bot check is a challenge page that asks you to prove you are human (a Cloudflare or Vercel checkpoint, for example) or an HTTP 429. A plain 401, 403 or 404 from an API root is normal and is not a bot check. At the first bot check, stop requesting that host and record it in Gaps. A page you fetch by hand that answers 401 or 403 is closed to you: record it in Gaps and never retry it with another tool. A second such answer from the same host counts as a bot check. A bot check stops only the host that sent it: every other source stays open, including other hosts of the company, job boards, GitHub, DeepWiki, npm, PyPI, certificate logs and search.

Use company-level sources: postings, docs, repositories and DNS. Leave individual employees' profiles out. The vendor name is the finding, so keep token values, cookie values and keys out of the teardown file. The raw files may keep what the scripts print, because the scripts cut long token values to six characters. BuiltWith, Wappalyzer and Crunchbase are paid sources, so they stay optional: name one in Gaps as a possible next check. Use one only when its tool is connected and the user agrees to the cost, and never inside a product-loop run.

## Step 0: check the tools

Run ToolSearch for each family below. A family is present only when a returned tool's name contains the text in the third column, because ToolSearch returns unrelated tools when the one you want is missing.

| Family | ToolSearch query | Present when a tool name contains | Fallback |
|---|---|---|---|
| Exa | `exa web search` | `web_search_exa` | WebSearch, then WebFetch |
| DeepWiki | `deepwiki read_wiki_structure` | `read_wiki_structure` (its question tool is `ask_question` or `ask_wiki_question`, depending on the server version) | README and file tree through gh |
| Hugging Face | `hugging face hub repo search` | `hub_repo_search` or `model_search` | the Hub API with curl |
| Built-in web | `select:WebSearch,WebFetch` | `WebSearch` | none; note it in Gaps |

GitHub data comes from the gh CLI. `gh auth status >/dev/null 2>&1` exits 0 when gh is ready; read only the exit code. When it is not ready, call the GitHub REST API with curl, which allows 60 requests an hour without login.

Done when each family is marked present or absent and you know which fallback each later step will use.

## Step 1: passive signals

```bash
mkdir -p "<out>/raw"
perl -e 'alarm 590; exec @ARGV' bash ~/.claude/skills/tech-teardown/scripts/passive_signals.sh <domain> > "<out>/raw/<domain>-signals.txt"
```

Give the Bash call a 600000 ms timeout. The script usually takes under a minute, but a slow crt.sh can stretch it. It runs first because it also finds the status page, trust centre, job board and GitHub organisation that later steps read. A line that starts with `BOT CHECK` names a URL that answered with a bot check; the script sent that host nothing more, and your own fetches skip it too. The last line of the output lists every such host, or says `bot checks met: none`. Read the output beside [references/fingerprints.md](references/fingerprints.md). Log Evidence rows E1, E2 ... as you go: signal, finding, command, strength, and the date from the output's second line, `date_checked: YYYY-MM-DD`.

If the output shows no NS record and no address for both `<domain>` and `www.<domain>`, stop and ask the user to confirm the domain. If the HTTP section prints `final URL is on another domain: <d>` (toyota.co.jp redirects to global.toyota), also run the script on the registrable domain of `<d>` and save it as `<out>/raw/<d>-signals.txt`. Log rows from both outputs, name the host in each Finding, and say in the Summary which domain serves the product; the teardown file keeps the input domain's name.

Done when every non-empty section of the output has become Evidence rows or a "checked with no finding" note (the template says where those go), and every unrecognised TXT token, SPF include, header, CSP host and asset host has had one search; list in Gaps any that the search did not identify. A name is unrecognised when neither `fingerprints.md` lists it nor the name itself says what it is (`api.github.com` is GitHub's API, `pbs.twimg.com` is X's image host). Outbound-link, inline-code and certificate names need a search only when they look like infrastructure or a vendor rather than a customer or a social network.

## Step 2: disclosed sources

Read the strongest sources, using the URLs that the script found and the searches in [references/sources.md](references/sources.md). There are seven disclosed sources: the sub-processor list, the trust centre, the status page (components and incident history), the company's own docs, the engineering blog, the changelog, and talks by its staff. Own docs means four pages, each checked on its own: security, data residency, self-hosting, and the API reference, which Step 5's data model sketch needs.

Done when each of the seven disclosed sources, and each of the four kinds of own docs, has an Evidence row with its URL or a Gaps line that says what you tried.

## Step 3: job postings

Give every `job_signals.py` call a 600000 ms Bash timeout.

1. Take the board and token from the script's careers section. When it names no board, use `auto` with the domain's first label as the token (`linear` for linear.app), and accept a board only when its `ownership` line shows most roles naming the company. For any other board it names (Workday, SmartRecruiters and the like), go to the search fallback in step 6.
2. Run:
   ```bash
   perl -e 'alarm 590; exec @ARGV' python3 -I -B ~/.claude/skills/tech-teardown/scripts/job_signals.py <greenhouse|lever|ashby|auto> <token> --domain <domain> --cache "<out>/raw/<domain>-postings.json" --json "<out>/raw/<domain>-jobs.json" > "<out>/raw/<domain>-jobs.txt"
   ```
3. From that one output, choose every extra flag at once: `--wayback 15` when "distinct roles counted" is below 10; `--terms "<name>,<name>"` for each name in a `stack sentences` passage that has no row in the table (`styled-components` and `StyleX` in Linear's postings); `--show "<name>,<name>"` for each count you will cite whose example, or a count near 8, leaves doubt about which mentions belong to the stack, including the `--terms` names.
4. If step 3 chose any flag, rerun once with the step-2 flags plus all of them, writing `<domain>-jobs-final.txt` and `<domain>-jobs-final.json` and keeping the first files. The cache answers the board, so only `--wayback` sends requests (to archive.org); the archive phase stops itself after 400 seconds or at a rate limit and says so. Without extra flags, the first files are the final ones.
5. Read the final output with the job-postings rules in [references/grading.md](references/grading.md): drop the mentions they exclude (customer logos, partner clouds, integrations, rival products, the company's own products), regrade by hand, and cite each stack paragraph as one statement. Cite counts only from the final file. Its `departments` line also answers the separate Job postings field of startup-design's competitor profile (engineering-heavy hiring means building, sales-heavy means scaling), so quote it in your reply.
6. Search fallback, when no board answers or belongs to the company: count postings by hand (Job postings in [references/sources.md](references/sources.md)). Exit code 4 means no public board for that token, and 6 means a board answered HTTP 429 (record it in Gaps). Exit code 5 means a network failure on every board tried: run step 2 once more first.

Done when the final output is saved and each technology you will cite has its role count, grade and example checked.

## Step 4: open source and packages

Confirm the GitHub organisation and list its repositories and languages. Read the manifests of the 3 most important repositories: the product's client, SDK or core library, not examples. Look for AI coding files. Ask DeepWiki about the most important repository when its tools exist. Check the npm scope, likely PyPI names and the company's Hugging Face organisation. The commands are under Open source and Packages in [references/sources.md](references/sources.md).

Done when the organisation is confirmed or recorded as none, the main manifests are read, DeepWiki was asked or recorded as absent, and npm, PyPI and Hugging Face were checked.

## Step 5: grade and infer

Grade every Evidence row with [references/grading.md](references/grading.md). Fill the ten layers of Stack by layer. Then infer the architecture: the request path from edge to application to data, the regions, the data model where the API shows it, and the riskiest outside dependency. Give each claim a confidence.

Done when every row has a strength, every layer has entries or "no public signal", and every inference cites Evidence IDs and states a confidence that the rubric allows.

## Step 6: write the teardown

If `<out>/teardown-<domain>.md` already exists, move it to `<out>/raw/teardown-<domain>-<its checked date>.md` first, and end the new Summary with one sentence on what changed since that date. Write `<out>/teardown-<domain>.md` from [references/teardown-template.md](references/teardown-template.md), then check it against the contract:

```bash
python3 -I -B ~/.claude/skills/tech-teardown/scripts/check_teardown.py "<out>/teardown-<domain>.md"
```

Fix every failure it prints and run it again. Then work through the template's checklist items that need judgement. Report the file path, and put the Tech stack signals paragraph in your reply so the caller can use it at once.

Done when the checker's output starts with `PASS` and the judgement items hold. On failure it prints `FAIL` and one ` - ` line per problem.

## Several domains

With three or more domains and the Agent tool available, give each domain a fresh subagent, and pass `model: "opus"` on every Agent call (the user's convention from claudex-loop). Run up to three at a time. Each competitor is a different site; the runs share crt.sh, archive.org and GitHub, which is fine while gh is logged in (5,000 requests an hour). Without a gh login, run them one at a time. Pass each subagent this file's path, its domain, `<out>`, the Step 0 results and any `github=` value; it runs Steps 1 to 6. Run `check_teardown.py` on each returned file. If a subagent returns no file, or one round of fixes does not make its file pass, run that domain yourself once; if it fails again, report `not assessed: <reason>` for that domain. For each domain, report the file path, the Tech stack signals paragraph and the `departments` line. With fewer domains, run the steps one domain at a time.
