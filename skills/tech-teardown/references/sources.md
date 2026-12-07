# Source list

The free sources, in order of strength, with where to find each one and how to read it. Collect the strong sources before the medium ones: a disclosure settles what detection can only suggest. Every shell command below was run for real on 24-25 Oct 2026; the search queries are templates.

The signal list builds on a practitioner guide to finding a company's stack for free; its author sells technographics data, so allow for bias ([Bloomberry](https://bloomberry.com/blog/how-to-find-any-companys-tech-stack-without-paying-for-it/)).

## Request budget

Per competitor: the two scripts, plus at most 10 more page fetches on hosts the company runs, at least one second apart. The cap counts every fetch of a page on the company's domain or subdomains, and of its status page or trust centre even when a vendor hosts them, whichever tool makes it (curl, WebFetch or `web_fetch_exa`). Search calls and job-board APIs do not count. When the cap binds, spend it in this order: sub-processor list or trust centre, security and data-residency pages, API reference, self-hosting or deployment docs, status incidents, the newest architecture posts on the engineering blog, then the changelog; list what was left in Gaps. Keep 3 of the 10 for Step 3 when its postings sit on the company's own careers pages: read a posting from the text that `web_search_exa` returns where it carries the posting, and fetch only the postings it lacks. Postings on a job-board host, such as Workday's, do not count. The user may raise the cap.

Third-party services (job boards, npm, PyPI, GitHub, crt.sh, archive.org) get the same one-second spacing. A bot check (a challenge page or HTTP 429, as SKILL.md defines it) stops all requests to that host.

Robots rules for pages you fetch by hand. On the company's main domain, a page must be allowed both by the `*` rules and by any Claude or Anthropic group that the script's robots section prints. When that section ends its rules with `... N more`, fetch `https://<domain>/robots.txt` once and test each page against the full rules. When it says robots.txt was unreachable, fetch no page on that host by hand in this run. Before you read pages on another host the company runs, such as a docs or blog subdomain, fetch that host's robots.txt once and apply the same test; robots.txt fetches do not count toward the cap. A status page's documented JSON API and a vendor-hosted trust centre need no robots check.

## Strong: what the company disclosed

### DNS records
`passive_signals.sh` prints the TXT records, SPF senders, MX, NS, CAA and DMARC records, the `www` and apex addresses with their IP owners, and the `api.` and `app.` hosts. Map them with `fingerprints.md`. A verification token proves an account with that vendor, nothing more (rule 1 in `grading.md`).

### Sub-processor list
It names every outside service that handles personal data, often with its purpose and region: cloud, email, support, analytics and AI vendors.
- Find it in the script's links of interest and probes (`/subprocessors`, `/legal/sub-processors`, the trust centre). The DPA (data processing agreement) usually links it from its sub-processor section. Search `site:<domain> subprocessors OR "sub-processors"`.
- Read one Evidence row per vendor, with its stated purpose; the purpose decides the layer.
- Trust centres from Vanta, SafeBase, Drata, Conveyor and similar vendors render in JavaScript, so curl and WebFetch often get an empty shell (trust.linear.app returned an 8 KB shell). Try Exa's `web_fetch_exa` when Exa is present. Otherwise record "trust centre exists (vendor), list not readable without a browser" in Gaps and suggest that the user open it.
- On a soft-404 site (the script's control check says so), a 200 answer proves nothing: linear.app/subprocessors answers 200 with the generic title "Linear". Trust the page title and content.

### Trust centre and security pages
They state certifications (SOC 2, ISO 27001), the hosting provider and regions, encryption, and sub-processors. Read the ones that the script's probes, the homepage links or a search result show, such as `trust.<domain>`, `security.<domain>` and `/security` (vercel.com's homepage links `security.vercel.com`). The script's hints name the trust-centre vendor.

### Status page
Components show product surfaces and often regions: Vercel lists 59 components, including its edge regions, and Linear splits US and EU regions. Incident write-ups name upstream vendors.
- Components: the script prints them from `/api/v2/components.json`, which Atlassian Statuspage and incident.io both serve.
- Incidents: `curl -q -sS --max-time 20 https://<status-host>/api/v2/incidents.json` returns recent incidents with their updates. Search the text for vendor names, then read each matching incident before you cite it. A vendor can appear because a partner integration failed, not because the product runs on it: Linear's 10 Aug 2026 incident names OpenAI because its Codex integration failed, and its other outages blame an unnamed "upstream provider".

### Own docs
- Security, privacy and data-residency pages state the hosting provider, regions and encryption.
- Self-hosting, on-premises and enterprise-deployment guides list exact dependencies: database, cache, queue, object storage, Kubernetes version. When such a guide exists, it is one of the best sources.
- API reference and SDK docs: what the docs state is strong; what the API's shape implies is medium (see API shape).
- Use the links of interest (`/docs`, `docs.<domain>`, `developers.<domain>` when the homepage links them) or search results: `site:<domain> (self-hosted OR "on-premise" OR "deployment guide" OR "system requirements")`. Fetch only URLs that a page or a search result points to.

### Engineering blog and changelog
Architecture write-ups, migrations, post-mortems and performance work.
- Use the links of interest (the blog and changelog links the script lists) and search results: `site:<domain> (architecture OR "how we built" OR migrated OR "post-mortem")` and `"<company>" engineering blog`.
- Date every row: an old post is strong evidence about its own date.

### Talks by staff
Conference talks, podcasts and recorded meetups where an employee describes the system. Search `"<company>" (talk OR keynote OR podcast) (architecture OR infrastructure OR "how we")`. A talk is strong only when the speaker works there and describes the company's own system. Show that the speaker works there with the company's own page (a blog post that embeds the talk counts) or the event's speaker listing; leave personal profiles out. When neither shows it, grade the talk weak. Write the finding without the speaker's name ("a co-founder's talk"); the URL may contain it.

## Medium: what can be detected

### Headers, CSP and HTML
The script prints the redirect chain, the final headers (cookie names only), the CSP hosts split into first-party and third-party, asset hosts by tag, outbound link hosts, and hosts referenced in inline code. Map them with `fingerprints.md`. Rules 2 and 3 in `grading.md` apply.

When ProjectDiscovery's `httpx` or `whatweb` is already on PATH, one run adds detections from a fingerprint database: `perl -e 'alarm 60; exec @ARGV' httpx -u https://<domain> -td -silent` or `perl -e 'alarm 60; exec @ARGV' whatweb -a 1 https://<domain>` (one page load each). Grade their front-end detections medium and their back-end guesses weak, as rule 9 in `grading.md` does for paid detectors. Use them only when they are already installed; the script reads the same headers, CSP and asset hosts without them ([httpx](https://github.com/projectdiscovery/httpx); [WhatWeb](https://github.com/urbanadventurer/WhatWeb)). Neither tool was installed on 25 Oct 2026, so these two commands are the only ones in this file not yet run.

### Certificate transparency
Public certificate logs list subdomain names. The script queries crt.sh for unexpired certificates and falls back to Cert Spotter when crt.sh fails (crt.sh answered 502 for vercel.com twice on 24 Oct 2026, then answered later). It prints the shallowest names first, with the issuing authorities. Names reveal products, regions (`admin-api-us-central1`), internal tools and vendors (`zendesk-dev.`, `customerio.`). A name proves that a certificate was issued; it does not prove that the host serves anything today.

### Packages on npm, PyPI and Hugging Face
- A scope's packages, exactly and without login: `curl -q -sS --max-time 20 https://registry.npmjs.org/-/org/<scope>/package` (it listed 193 packages for `@vercel`). The search API's `scope:` qualifier returned nothing on 24 Oct 2026, so use this endpoint.
- One package: `curl -q -sS --max-time 20 https://registry.npmjs.org/<name>`, with `/` written as `%2F` in scoped names. It gives versions, dependencies and the repository URL.
- PyPI has no search API. Check likely names with `curl -q -sS --max-time 15 https://pypi.org/pypi/<name>/json`, then read `info.project_urls`.
- Hugging Face shows an AI competitor's model choices. Use the Hugging Face tools when Step 0 found them; otherwise list the organisation's models without login with `curl -q -sS --max-time 20 'https://huggingface.co/api/models?author=<org>&limit=50'`, and its datasets and Spaces with the same call on `/api/datasets` and `/api/spaces` (all three answered on 25 Oct 2026). Accept an organisation only when the company's site, docs or GitHub organisation links to it. Grade it like a GitHub repository: strong about itself, at most medium for the closed product.
- A package counts only when its repository or homepage points to the company's domain or GitHub organisation. `linear-api` exists on PyPI; check before you credit it to Linear.
- Dependencies show architecture: a GraphQL library means a GraphQL API; a Stainless, Speakeasy or Fern header means an SDK generated from an OpenAPI spec.

### API shape
Read the public API reference; send no requests to the API itself. Note GraphQL, REST or gRPC; where the schema or OpenAPI file is published; ID formats; pagination; webhooks; rate-limit headers; and auth methods (OAuth, API keys, SAML, SCIM). The main types or resources and their relations become the data model sketch.

### Job postings
- Board and token: the script's careers section. It reads the homepage, then the careers page.
- Count: `python3 -I -B ~/.claude/skills/tech-teardown/scripts/job_signals.py <greenhouse|lever|ashby|auto> <token> --domain <domain> --cache FILE [--wayback N] [--terms "A,B"] [--show "A,B"] [--json FILE]`. Its `years` column gives the span of the roles that name each technology: first-published years for open roles, capture years for archived ones. `--terms` counts names the script does not list; `--show` prints every mention of the named technologies with full dates. `--cache` keeps the fetched postings, so a rerun the same day sends no request except a new `--wayback` phase. Exit code 4 means no public board for the token, 5 a network failure on every board tried, and 6 an HTTP 429 from a board.
- The public endpoints, for calls by hand:
  - Greenhouse: `https://boards-api.greenhouse.io/v1/boards/<token>/jobs?content=true`
  - Lever: `https://api.lever.co/v0/postings/<company>?mode=json` (EU accounts use `api.eu.lever.co`)
  - Ashby: `https://api.ashbyhq.com/posting-api/job-board/<name>` (the name ignores case)
- No board named in the careers section: run `job_signals.py auto <first label of the domain> --domain <domain>`. Accept the board only when its `ownership` line shows most roles naming the company; a Greenhouse board also prints its `board company name`.
- No public board, or another system (Workday, SmartRecruiters, Workable, Personio): search `"<company>" jobs (engineer OR developer)` with `web_search_exa` or WebSearch. Read 8 to 10 engineering postings, count by hand, and state N. Postings on the company's own careers pages count toward the request budget.
- Few open roles: `--wayback 15` reads archived postings from the Wayback Machine, newest captures first. Its index can take a minute, and it is sometimes offline (503 on 24 Oct 2026, back within the hour). On failure the script says so and carries on; at an HTTP 429 or a bot-check page, or after two failed requests in a row, it stops the archive phase and says so.

## Weak: hints

Single postings; StackShare, BuiltWith and Wappalyzer free pages; G2 integration lists; Crunchbase and TheirStack profiles; DeepWiki summaries before you confirm them in the repository; anything inferred. A hint tells you where to look next. Cite what you find there.

## Optional paid sources

Use one only when its tool is connected and the user agrees to the cost. Grade its output per rule 9 in `grading.md`.
- BuiltWith MCP: live detection and related sites; costs API credits per lookup.
- Wappalyzer MCP: `lookup_site`; API plans start at $250 a month.
- Crunchbase MCP: funding and company data; needs a Crunchbase subscription.

## Open source

Take the organisation from `github=`, or from the homepage link that the script prints. Confirm it:

```bash
gh api orgs/<org> -q '{login, blog, is_verified, public_repos}'
```

`is_verified: true` with `blog` on the competitor's domain means GitHub verified that the organisation owns the domain: a strong link. Both `linear` and `vercel` are verified. An unverified organisation is confirmed when the company's own site or docs link to it, or when its `blog` field is the competitor's domain. With no link at all, search once (`gh search repos <company> --limit 10`, or the docs and npm `repository` fields), and accept an organisation only when it links back to the domain. Otherwise record "no confirmed GitHub organisation" under Checked with no finding; a namesake organisation is worse than none.

Repositories and languages, without forks or archived repositories, most stars first:

```bash
gh api --paginate 'orgs/<org>/repos?per_page=100&type=public' -q '.[] | select(.fork|not) | select(.archived|not) | [.name, (.language // "-"), .stargazers_count, .pushed_at[0:10]] | @tsv' | sort -t$'\t' -k3,3nr | head -25
gh api --paginate 'orgs/<org>/repos?per_page=100&type=public' -q '.[] | select(.fork|not) | select(.archived|not) | (.language // "none")' | sort | uniq -c | sort -rn
```

Pick the 3 most important repositories: the product's own client, SDK or core library, not examples, templates or demos. Then list their manifests and AI-tooling files, and read the ones that matter:

```bash
gh api 'repos/<org>/<repo>/git/trees/HEAD?recursive=1' -q '.tree[] | select(.type=="blob") | .path' | grep -Ei '(^|/)(package\.json|go\.mod|cargo\.toml|pyproject\.toml|requirements[^/]*\.txt|gemfile|pom\.xml|build\.gradle(\.kts)?|composer\.json|mix\.exs|dockerfile|docker-compose[^/]*\.ya?ml|[^/]+\.tf|claude\.md|agents\.md|\.cursorrules|copilot-instructions\.md|schema\.graphql|openapi[^/]*\.(json|ya?ml))$|^\.github/workflows/' | grep -v node_modules | head -40
gh api -H 'Accept: application/vnd.github.raw' repos/<org>/<repo>/contents/<path>
```

Manifests give languages and frameworks; workflows give CI and cloud targets; Dockerfiles and Terraform give infrastructure; `CLAUDE.md`, `AGENTS.md` and `.cursorrules` give AI coding tools. A repository is strong evidence about itself. Carry it to the closed product at most as medium, and only when the repository is the product's own client, its SDK, or a library the product ships.

Organisation-wide search for one file type: `gh search code --owner <org> --filename docker-compose.yml --limit 20 --json repository,path`. Most hits sit in `examples/` folders, which show what the company supports, not what it runs.

DeepWiki, when its tools exist: call its question tool (named `ask_question` or `ask_wiki_question`, depending on the server version) on the most important repository, passed as `owner/repo`, with "What are the main components, languages, data stores and external services, and how does a request flow through them?", and `read_wiki_structure` for the outline. Its answers are AI-written, so they stay weak until you confirm each named file in the repository. Without the tools, read the README and the file tree with gh. The deepwiki.com website answers scripts with a browser check (HTTP 429), so leave it alone.

## Search queries

Use `web_search_exa` when Exa is present, otherwise WebSearch. Fetch pages with `web_fetch_exa` or WebFetch, within the request budget.

- `site:<domain> subprocessors OR "sub-processors"`
- `site:<domain> (architecture OR "how we built" OR migrated OR "post-mortem")`
- `"<company>" engineering blog`
- `"<company>" (talk OR keynote OR podcast) (architecture OR infrastructure)`
- `"<company>" jobs engineer (stack OR "we use")`
- `site:<domain> (self-hosted OR "on-premise" OR "system requirements")`
