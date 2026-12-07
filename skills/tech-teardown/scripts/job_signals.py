#!/usr/bin/env python3
"""job_signals.py - count technologies across a company's public job postings.

Part of the tech-teardown skill (~/.claude/skills/tech-teardown/SKILL.md).
Reads the public job-board APIs of Greenhouse, Lever and Ashby (no keys, no
logins). Optionally adds older postings archived by the Wayback Machine.
Prints, for each technology, how many distinct roles name it, graded with the
skill's rule: medium when named in at least --min roles (default 8), weak
below that. Raw postings stay out of the agent's context.

Usage:
  python3 -I job_signals.py <greenhouse|lever|ashby|auto> <board-token>
         [--domain example.com] [--wayback N] [--min 8] [--terms "Foo,Bar baz"]
         [--show "Jira,AWS"] [--json FILE] [--cache FILE]
Examples:
  python3 -I job_signals.py greenhouse vercel
  python3 -I job_signals.py ashby linear --wayback 15
  python3 -I job_signals.py auto acme --domain acme.io --terms "Temporal Cloud,Vitess"
--domain prints an ownership line: how many roles name the company, which
guards against a namesake company's board when the token was guessed.
--cache FILE saves the fetched postings (open, and archived ones once
--wayback has run) and reads them back on a rerun the same day, so a rerun
with --show or --terms sends no request.
The Wayback phase stops at the first HTTP 429 or bot-check page, and after
two failed requests in a row.
Exit codes: 0 ok, 2 bad arguments, 4 no public board or no postings,
5 network failure on every board tried, 6 a board answered HTTP 429 (rate
limit): try again later.
"""

import argparse
import collections
import datetime
import html
import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; tech-teardown/1.0; passive public-signal check)"
MAX_BYTES = 40_000_000
WAYBACK_PAUSE = 3.0   # seconds between Wayback page fetches
WAYBACK_CAP = 40      # hard cap on archived postings per run
WAYBACK_BUDGET = 400  # seconds for the whole archive phase, so a run ends in under 9 minutes

# (name, layer, pattern, flags). Layers match the teardown's "Stack by layer".
# Patterns are case-sensitive unless flagged, to keep common English words
# ("spring", "slack", "go") from counting as technologies.
I = re.I
TECH = [
    # frontend: web, desktop and mobile clients
    ("React", "frontend", r"\bReact(?:\.js|JS)?\b(?! Native)", 0),
    ("React Native", "frontend", r"\bReact Native\b", 0),
    ("Next.js", "frontend", r"\bNext\.?js\b", I),
    ("Vue", "frontend", r"\bVue(?:\.js|JS)?\b", 0),
    ("Nuxt", "frontend", r"\bNuxt(?:\.js)?\b", 0),
    ("Angular", "frontend", r"\bAngular(?:JS)?\b", 0),
    ("Svelte", "frontend", r"\bSvelte(?:Kit)?\b", 0),
    ("Remix", "frontend", r"\bRemix\b", 0),
    ("TypeScript", "frontend", r"\bTypeScript\b", I),
    ("JavaScript", "frontend", r"\bJavaScript\b", I),
    ("Tailwind CSS", "frontend", r"\bTailwind\b", 0),
    ("Redux", "frontend", r"\bRedux\b", 0),
    ("MobX", "frontend", r"\bMobX\b", 0),
    ("Vite", "frontend", r"\bVite\b", 0),
    ("Webpack", "frontend", r"\b[Ww]ebpack\b", 0),
    ("Electron", "frontend", r"\bElectron\b", 0),
    ("WebAssembly", "frontend", r"\bWebAssembly\b|\bWASM\b|\bWasm\b", 0),
    ("WebGL/WebGPU", "frontend", r"\bWeb(?:GL|GPU)\b", 0),
    ("Swift", "frontend", r"\bSwift(?:UI)?\b", 0),
    ("Kotlin", "frontend", r"\bKotlin\b", 0),
    ("Flutter", "frontend", r"\bFlutter\b", 0),
    # backend and languages
    # "Node" alone, capitalised, means Node.js in a job ad ("Node, Postgres and Redis"),
    # except for blockchain node operators and runners
    ("Node.js", "backend and languages", r"(?i:\bnode\.?js\b)|\bNode\b(?!\.?js)(?!\s+(?:operator|runner)s?\b)", 0),
    ("Deno", "backend and languages", r"\bDeno\b", 0),
    ("Bun", "backend and languages", r"\bBun\b", 0),
    ("Python", "backend and languages", r"\bPython\b", I),
    ("Django", "backend and languages", r"\bDjango\b", 0),
    ("Flask", "backend and languages", r"\bFlask\b", 0),
    ("FastAPI", "backend and languages", r"\bFastAPI\b", 0),
    ("Go", "backend and languages",
     r"\bGolang\b|(?:(?<=\bin )|(?<=\bwith )|(?<=\busing )|(?<=\band )|(?<=\bor )|(?<=\blike )|(?<=\bof ))Go\b(?!-)|\bGo(?= ?[,/(])", 0),
    ("Rust", "backend and languages", r"\bRust\b", 0),
    ("Java", "backend and languages", r"\bJava\b", 0),
    ("Scala", "backend and languages", r"\bScala\b", 0),
    ("C#/.NET", "backend and languages", r"(?<![\w#])C#(?![\w#])|(?<![\w.])\.NET\b|\bASP\.NET\b", 0),
    ("C++", "backend and languages", r"(?<![\w+])C\+\+(?!\+)", 0),
    ("Ruby", "backend and languages", r"\bRuby\b", 0),
    ("Rails", "backend and languages", r"\bRails\b", 0),
    ("PHP", "backend and languages", r"\bPHP\b", 0),
    ("Laravel", "backend and languages", r"\bLaravel\b", 0),
    ("Elixir", "backend and languages", r"\bElixir\b", 0),
    ("Erlang", "backend and languages", r"\bErlang\b", 0),
    ("Haskell", "backend and languages", r"\bHaskell\b", 0),
    ("OCaml", "backend and languages", r"\bOCaml\b", 0),
    ("Clojure", "backend and languages", r"\bClojure\b", 0),
    ("GraphQL", "backend and languages", r"\bGraphQL\b", I),
    ("gRPC", "backend and languages", r"\bgRPC\b", 0),
    ("Protocol Buffers", "backend and languages", r"\bProtobufs?\b|\bProtocol Buffers\b", I),
    ("tRPC", "backend and languages", r"\btRPC\b", 0),
    ("Express", "backend and languages", r"\bExpress(?:\.js|JS)\b", 0),
    ("NestJS", "backend and languages", r"\bNest(?:JS|\.js)\b", 0),
    ("Spring", "backend and languages", r"\bSpring Boot\b|\bSpring Framework\b", 0),
    ("Temporal", "backend and languages", r"\bTemporal\b", 0),
    ("Celery", "backend and languages", r"\bCelery\b", 0),
    ("Sidekiq", "backend and languages", r"\bSidekiq\b", 0),
    # data stores: databases, warehouses, queues, search, object storage
    ("PostgreSQL", "data stores", r"\bPostgres(?:QL)?\b", I),
    ("MySQL", "data stores", r"\bMySQL\b", I),
    ("SQLite", "data stores", r"\bSQLite\b", I),
    ("MongoDB", "data stores", r"\bMongo(?:DB)?\b", 0),
    ("Redis", "data stores", r"\bRedis\b", 0),
    ("Valkey", "data stores", r"\bValkey\b", 0),
    ("DynamoDB", "data stores", r"\bDynamoDB\b", 0),
    ("Cassandra", "data stores", r"\bCassandra\b", 0),
    ("ScyllaDB", "data stores", r"\bScylla(?:DB)?\b", 0),
    ("CockroachDB", "data stores", r"\bCockroach(?:DB)?\b", 0),
    ("Spanner", "data stores", r"\bSpanner\b", 0),
    ("Bigtable", "data stores", r"\bBigtable\b", 0),
    ("BigQuery", "data stores", r"\bBigQuery\b", 0),
    ("Snowflake", "data stores", r"\bSnowflake\b", 0),
    ("Redshift", "data stores", r"\bRedshift\b", 0),
    ("Databricks", "data stores", r"\bDatabricks\b", 0),
    ("ClickHouse", "data stores", r"\bClickHouse\b", I),
    ("Elasticsearch", "data stores", r"\bElastic ?[Ss]earch\b|\bELK\b", 0),
    ("OpenSearch", "data stores", r"\bOpenSearch\b", 0),
    ("Kafka", "data stores", r"\bKafka\b", 0),
    ("RabbitMQ", "data stores", r"\bRabbitMQ\b", 0),
    ("NATS", "data stores", r"\bNATS\b", 0),
    ("SQS", "data stores", r"\bSQS\b", 0),
    ("Kinesis", "data stores", r"\bKinesis\b", 0),
    ("Spark", "data stores", r"\b(?:Apache )?Spark\b", 0),
    ("Flink", "data stores", r"\bFlink\b", 0),
    ("Airflow", "data stores", r"\bAirflow\b", 0),
    ("dbt", "data stores", r"\bdbt\b", 0),
    ("Fivetran", "data stores", r"\bFivetran\b", 0),
    ("S3", "data stores", r"\bS3\b", 0),
    ("pgvector", "data stores", r"\bpgvector\b", I),
    ("Pinecone", "data stores", r"\bPinecone\b", 0),
    ("Weaviate", "data stores", r"\bWeaviate\b", 0),
    ("Qdrant", "data stores", r"\bQdrant\b", 0),
    ("Milvus", "data stores", r"\bMilvus\b", 0),
    ("turbopuffer", "data stores", r"\bturbopuffer\b", I),
    ("Supabase", "data stores", r"\bSupabase\b", 0),
    ("Firebase", "data stores", r"\bFirebase\b|\bFirestore\b", 0),
    ("PlanetScale", "data stores", r"\bPlanetScale\b", 0),
    ("Neon", "data stores", r"\bNeon\b", 0),
    ("Prisma", "data stores", r"\bPrisma\b", 0),
    ("Drizzle", "data stores", r"\bDrizzle\b", 0),
    ("Hasura", "data stores", r"\bHasura\b", 0),
    # hosting and CDN: clouds, containers, infrastructure as code
    ("AWS", "hosting and CDN", r"\bAWS\b|\bAmazon Web Services\b", 0),
    ("Google Cloud", "hosting and CDN", r"\bGCP\b|\bGoogle Cloud\b", 0),
    ("Azure", "hosting and CDN", r"\bAzure\b", 0),
    ("Cloudflare", "hosting and CDN", r"\bCloudflare\b", I),
    ("Vercel", "hosting and CDN", r"\bVercel\b", 0),
    ("Fly.io", "hosting and CDN", r"\bFly\.io\b", 0),
    ("Heroku", "hosting and CDN", r"\bHeroku\b", 0),
    ("Kubernetes", "hosting and CDN", r"\bKubernetes\b|\b[Kk]8s\b", 0),
    ("Docker", "hosting and CDN", r"\bDocker\b", 0),
    ("Terraform", "hosting and CDN", r"\bTerraform\b", 0),
    ("Pulumi", "hosting and CDN", r"\bPulumi\b", 0),
    ("Helm", "hosting and CDN", r"\bHelm\b", 0),
    ("Argo", "hosting and CDN", r"\bArgo ?CD\b|\bArgo (?:Workflows|Rollouts)\b", 0),
    ("Nginx", "hosting and CDN", r"\bnginx\b", I),
    ("Envoy", "hosting and CDN", r"\bEnvoy\b", 0),
    ("Istio", "hosting and CDN", r"\bIstio\b", 0),
    ("Lambda", "hosting and CDN", r"\bLambda\b", 0),
    ("EKS", "hosting and CDN", r"\bEKS\b", 0),
    ("ECS", "hosting and CDN", r"\bECS\b", 0),
    ("GKE", "hosting and CDN", r"\bGKE\b", 0),
    ("EC2", "hosting and CDN", r"\bEC2\b", 0),
    ("Cloud Run", "hosting and CDN", r"\bCloud Run\b", 0),
    ("Fargate", "hosting and CDN", r"\bFargate\b", 0),
    ("Nix", "hosting and CDN", r"\bNix(?:OS)?\b", 0),
    ("Bazel", "hosting and CDN", r"\bBazel\b", 0),
    # auth
    ("Auth0", "auth", r"\bAuth0\b", 0),
    ("Okta", "auth", r"\bOkta\b", 0),
    ("Clerk", "auth", r"\bClerk\b", 0),
    ("WorkOS", "auth", r"\bWorkOS\b", 0),
    ("SAML", "auth", r"\bSAML\b", 0),
    ("OAuth", "auth", r"\bOAuth\b", I),
    ("SCIM", "auth", r"\bSCIM\b", 0),
    ("Keycloak", "auth", r"\bKeycloak\b", 0),
    # payments
    ("Stripe", "payments", r"\bStripe\b", 0),
    ("Adyen", "payments", r"\bAdyen\b", 0),
    ("Braintree", "payments", r"\bBraintree\b", 0),
    ("PayPal", "payments", r"\bPayPal\b", 0),
    ("Paddle", "payments", r"\bPaddle\b", 0),
    ("Chargebee", "payments", r"\bChargebee\b", 0),
    ("Recurly", "payments", r"\bRecurly\b", 0),
    ("Zuora", "payments", r"\bZuora\b", 0),
    # analytics and monitoring
    ("Datadog", "analytics and monitoring", r"\bDatadog\b", I),
    ("Sentry", "analytics and monitoring", r"\bSentry\b", 0),
    ("Grafana", "analytics and monitoring", r"\bGrafana\b", 0),
    ("Prometheus", "analytics and monitoring", r"\bPrometheus\b", 0),
    ("OpenTelemetry", "analytics and monitoring", r"\bOpenTelemetry\b|\bOTel\b", 0),
    ("Honeycomb", "analytics and monitoring", r"\bHoneycomb\b", 0),
    ("New Relic", "analytics and monitoring", r"\bNew ?Relic\b", 0),
    ("Splunk", "analytics and monitoring", r"\bSplunk\b", 0),
    ("PagerDuty", "analytics and monitoring", r"\bPagerDuty\b", 0),
    ("incident.io", "analytics and monitoring", r"\bincident\.io\b", I),
    ("Segment", "analytics and monitoring", r"\bSegment\.(?:io|com)\b|\bTwilio Segment\b", 0),
    ("Amplitude", "analytics and monitoring", r"\bAmplitude\b", 0),
    ("Mixpanel", "analytics and monitoring", r"\bMixpanel\b", 0),
    ("PostHog", "analytics and monitoring", r"\bPostHog\b", I),
    ("Looker", "analytics and monitoring", r"\bLooker\b", 0),
    ("Tableau", "analytics and monitoring", r"\bTableau\b", 0),
    ("Metabase", "analytics and monitoring", r"\bMetabase\b", 0),
    ("LaunchDarkly", "analytics and monitoring", r"\bLaunchDarkly\b", 0),
    ("Statsig", "analytics and monitoring", r"\bStatsig\b", 0),
    # AI and ML
    ("OpenAI", "AI and ML", r"\bOpenAI\b", 0),
    ("Anthropic", "AI and ML", r"\bAnthropic\b", 0),
    ("Claude", "AI and ML", r"\bClaude\b(?! Code)", 0),
    ("GPT", "AI and ML", r"\bGPT(?:-[0-9][\w.]*)?\b|\bChatGPT\b", 0),
    ("Gemini", "AI and ML", r"\bGemini\b", 0),
    ("LLMs", "AI and ML", r"\bLLMs?\b", 0),
    ("RAG", "AI and ML", r"\bRAG\b", 0),
    ("Embeddings", "AI and ML", r"\bembeddings?\b", I),
    ("Evals", "AI and ML", r"\bevals?\b", I),
    ("MCP", "AI and ML", r"\bMCP\b|\bModel Context Protocol\b", 0),
    ("PyTorch", "AI and ML", r"\bPyTorch\b", I),
    ("TensorFlow", "AI and ML", r"\bTensorFlow\b", I),
    ("JAX", "AI and ML", r"\bJAX\b", 0),
    ("scikit-learn", "AI and ML", r"\bscikit-learn\b|\bsklearn\b", I),
    ("Hugging Face", "AI and ML", r"\bHugging ?Face\b", I),
    ("CUDA", "AI and ML", r"\bCUDA\b", 0),
    ("Triton", "AI and ML", r"\bTriton\b", 0),
    ("vLLM", "AI and ML", r"\bvLLM\b", 0),
    ("MLflow", "AI and ML", r"\bMLflow\b", I),
    ("Weights & Biases", "AI and ML", r"\bWeights (?:&|and) Biases\b|\bW&B\b|\bwandb\b", 0),
    ("LangChain", "AI and ML", r"\bLangChain\b", I),
    ("LlamaIndex", "AI and ML", r"\bLlamaIndex\b", I),
    ("Vertex AI", "AI and ML", r"\bVertex AI\b", 0),
    ("Bedrock", "AI and ML", r"\bBedrock\b", 0),
    ("SageMaker", "AI and ML", r"\bSageMaker\b", 0),
    # developer tooling
    ("GitHub", "developer tooling", r"\bGitHub\b(?! Actions)", I),
    ("GitHub Actions", "developer tooling", r"\bGitHub Actions\b", I),
    ("GitLab", "developer tooling", r"\bGitLab\b", I),
    ("Bitbucket", "developer tooling", r"\bBitbucket\b", I),
    ("Jira", "developer tooling", r"\bJira\b", I),
    ("CircleCI", "developer tooling", r"\bCircleCI\b", I),
    ("Buildkite", "developer tooling", r"\bBuildkite\b", 0),
    ("Jenkins", "developer tooling", r"\bJenkins\b", 0),
    ("Turborepo", "developer tooling", r"\bTurborepo\b", 0),
    ("Nx", "developer tooling", r"\bNx\b", 0),
    ("pnpm", "developer tooling", r"\bpnpm\b", 0),
    ("Cursor", "developer tooling", r"\bCursor\b", 0),
    ("Copilot", "developer tooling", r"\bCopilot\b", 0),
    ("Claude Code", "developer tooling", r"\bClaude Code\b", 0),
    ("Codex", "developer tooling", r"\bCodex\b", 0),
    ("Storybook", "developer tooling", r"\bStorybook\b", 0),
    ("Playwright", "developer tooling", r"\bPlaywright\b", 0),
    ("Cypress", "developer tooling", r"\bCypress\b", 0),
    ("Jest", "developer tooling", r"\bJest\b", 0),
    ("Vitest", "developer tooling", r"\bVitest\b", 0),
    # email, support and business tools
    ("Salesforce", "email, support and business tools", r"\bSalesforce\b|\bSFDC\b", 0),
    ("HubSpot", "email, support and business tools", r"\bHubSpot\b", I),
    ("Marketo", "email, support and business tools", r"\bMarketo\b", 0),
    ("Zendesk", "email, support and business tools", r"\bZendesk\b", 0),
    ("Intercom", "email, support and business tools", r"\bIntercom\b", 0),
    ("Gong", "email, support and business tools", r"\bGong\b", 0),
    ("Notion", "email, support and business tools", r"\bNotion\b", 0),
    ("Slack", "email, support and business tools", r"\bSlack\b", 0),
    ("Figma", "email, support and business tools", r"\bFigma\b", 0),
    ("Retool", "email, support and business tools", r"\bRetool\b", 0),
    ("Airtable", "email, support and business tools", r"\bAirtable\b", 0),
    ("Zapier", "email, support and business tools", r"\bZapier\b", 0),
    ("NetSuite", "email, support and business tools", r"\bNetSuite\b", 0),
]

ENGINEERING = re.compile(
    r"engineer|developer|\bsre\b|site reliability|devops|infrastructure|platform|security|"
    r"\bdata\b|machine learning|\bml\b|\bai\b|research|scientist|architect|software|"
    r"back-?end|front-?end|full[- ]?stack|mobile|\bios\b|android|\bqa\b|quality|technical", re.I)
# Sales-side and customer-facing titles that use engineering words
# ("Solutions Engineer", "Technical Account Manager", "Developer Advocate").
NOT_ENGINEERING = re.compile(
    r"\b(?:solutions?|sales|pre-?sales|account|customer|partner(?:ship)?s?|gtm|go-to-market|marketing|"
    r"support|success|professional services|advocate|evangelist|developer relations|recruit\w*|talent)\b", re.I)


def is_engineering(p):
    """True for a role whose title or department reads as engineering, leaving
    out sales-side and customer-facing roles that borrow engineering words."""
    s = p["title"] + " " + p["dept"]
    return bool(ENGINEERING.search(s)) and not NOT_ENGINEERING.search(s)

# Sentences that list customers or investors ("trusted by OpenAI, PayPal ...").
# Names in them are logos, not a stack.
LOGO_SENTENCE = re.compile(
    r"trusted by|used by|loved by|chosen by|relied (?:up)?on by|backed by|"
    r"customers? \(?(?:include|including|like|such as)|compan(?:y|ies) \(?(?:include|including|like|such as)|"
    r"teams at|more than [\d,.]+k? (?:companies|teams|customers|organi[sz]ations)", re.I)

ID_PATTERNS = {
    "greenhouse": re.compile(r"/jobs/(\d{5,})"),
    "lever": re.compile(r"lever\.co/[^/]+/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", re.I),
    "ashby": re.compile(r"ashbyhq\.com/[^/]+/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", re.I),
}


# Titles of bot-check pages (the same list as passive_signals.sh).
CHALLENGE = re.compile(
    r"just a moment|attention required|security checkpoint|checking (?:your browser|if the site connection is secure)|"
    r"verify(?:ing)? (?:that )?you are (?:a )?human|are you a robot|access denied|access to this page has been denied|"
    r"pardon our interruption|request unsuccessful|captcha|ddos-guard|bot (?:check|protection|detection)", re.I)


def is_challenge(body):
    """True when an error page's title belongs to a bot check."""
    m = re.search(rb"(?is)<title[^>]*>(.*?)</title>", body or b"")
    return bool(m and CHALLENGE.search(m.group(1).decode("utf-8", "replace")))


class FetchError(Exception):
    """No usable answer: a network failure, or HTTP 5xx after the retry."""

    def __init__(self, msg, status=None, body=b""):
        super().__init__(msg)
        self.status, self.body = status, body


def get(url, timeout=40, retries=1):
    """GET a URL; return (status, body bytes). A 4xx answer returns its status
    and the start of its error page. Retries once on 5xx or timeout, except
    after a bot-check page, then raises FetchError."""
    last, status, page = None, None, b""
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json, text/html;q=0.9"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, r.read(MAX_BYTES)
        except urllib.error.HTTPError as e:
            try:
                page = e.read(200_000)
            except Exception:  # noqa: BLE001 - the error page is optional
                page = b""
            if e.code < 500:
                return e.code, page
            last, status = f"HTTP {e.code}", e.code
            if is_challenge(page):
                break
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            last, status, page = str(getattr(e, "reason", e)), None, b""
        if attempt < retries:
            time.sleep(3)
    raise FetchError(f"{url}: {last}", status, page)


def strip_html(s):
    s = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", s or "")
    s = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d)>", "\n", s)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"[ \t\r\f\v]+", " ", html.unescape(s)).strip()


def parse_json(body, kind):
    """The body as JSON of the given kind (dict or list), else None."""
    try:
        data = json.loads(body)
    except ValueError:
        return None
    return data if isinstance(data, kind) else None


def fetch_board(board, token):
    """Return (api_url, postings or None, outcome) for one board. outcome is
    'found', 'no open postings', 'HTTP <code>' or 'HTTP 200, not postings JSON'.
    Raises FetchError when no host of the board answered."""
    q = urllib.parse.quote(token, safe="")
    if board == "greenhouse":
        url = f"https://boards-api.greenhouse.io/v1/boards/{q}/jobs?content=true"
        status, body = get(url)
        if status != 200:
            return url, None, f"HTTP {status}"
        data = parse_json(body, dict)
        if data is None:
            return url, None, "HTTP 200, not postings JSON"
        out = []
        for j in data.get("jobs") or []:
            if not isinstance(j, dict):
                continue
            text = strip_html(html.unescape(j.get("content") or ""))
            out.append(dict(id=str(j.get("id")), title=j.get("title") or "", company=j.get("company_name") or "",
                            dept=", ".join(d.get("name", "") for d in j.get("departments") or []),
                            date=(j.get("first_published") or j.get("updated_at") or "")[:10],
                            url=j.get("absolute_url") or "", text=text, source="current"))
        return url, out, "found" if out else "no open postings"
    if board == "lever":
        outcomes, data = [], None
        for host in ("api.lever.co", "api.eu.lever.co"):  # EU accounts answer only on the second
            url = f"https://{host}/v0/postings/{q}?mode=json"
            try:
                status, body = get(url)
            except FetchError as e:
                outcomes.append(f"{host} network failure ({str(e).rsplit(': ', 1)[-1]})")
                continue
            if status != 200:
                outcomes.append(f"{host} HTTP {status}")
                continue
            data = parse_json(body, list)
            if data is not None:
                break
            outcomes.append(f"{host} HTTP 200, not postings JSON")
        if data is None:
            if all("network failure" in o for o in outcomes):
                raise FetchError(f"{url}: " + "; ".join(outcomes))
            return url, None, "; ".join(outcomes)
        out = []
        for j in data:
            if not isinstance(j, dict):
                continue
            parts = [j.get("descriptionPlain") or ""]
            for lst in j.get("lists") or []:
                parts.append((lst.get("text") or "") + "\n" + strip_html(lst.get("content") or ""))
            parts.append(j.get("additionalPlain") or "")
            cat = j.get("categories") or {}
            created = j.get("createdAt")
            date = (datetime.datetime.fromtimestamp(created / 1000, tz=datetime.timezone.utc).strftime("%Y-%m-%d")
                    if isinstance(created, (int, float)) else "")
            out.append(dict(id=str(j.get("id")), title=j.get("text") or "",
                            dept=cat.get("department") or cat.get("team") or "", date=date,
                            url=j.get("hostedUrl") or "", text="\n".join(parts), source="current"))
        return url, out, "found" if out else "no open postings"
    if board == "ashby":
        url = f"https://api.ashbyhq.com/posting-api/job-board/{q}"
        status, body = get(url)
        if status != 200:
            return url, None, f"HTTP {status}"
        data = parse_json(body, dict)
        if data is None:
            return url, None, "HTTP 200, not postings JSON"
        out = []
        for j in data.get("jobs") or []:
            if not isinstance(j, dict):
                continue
            text = j.get("descriptionPlain") or strip_html(j.get("descriptionHtml") or "")
            dept = " / ".join(x for x in (j.get("department"), j.get("team")) if x)
            out.append(dict(id=str(j.get("id")), title=j.get("title") or "", dept=dept,
                            date=(j.get("publishedAt") or "")[:10], url=j.get("jobUrl") or "",
                            text=text, source="current"))
        return url, out, "found" if out else "no open postings"
    raise ValueError(board)


def wayback_postings(board, token, current_ids, limit):
    """Archived postings that are not open today, newest captures first."""
    prefixes = {
        "greenhouse": [f"boards.greenhouse.io/{token}/jobs/", f"job-boards.greenhouse.io/{token}/jobs/"],
        "lever": [f"jobs.lever.co/{token}/"],
        "ashby": [f"jobs.ashbyhq.com/{token}/"],
    }[board]
    best = {}  # job id -> (timestamp, original url, clean)
    notes = []
    sent = 0  # requests to archive.org, retries not counted
    deadline = time.monotonic() + WAYBACK_BUDGET

    def left():
        return deadline - time.monotonic()

    def refused(status, body):
        """True, with a note, for a rate limit or a bot check: the phase stops."""
        if status == 429 or (status in (403, 503) and is_challenge(body)):
            what = "HTTP 429 (rate limit)" if status == 429 else f"HTTP {status} with a bot check"
            notes.append(f"Wayback answered {what} after {sent} request{'s' if sent != 1 else ''}; "
                         "archive phase stopped; record it in Gaps")
            return True
        return False

    for prefix in prefixes:
        if left() < 60:
            notes.append(f"Wayback: time budget ({WAYBACK_BUDGET} s) used up before the index for {prefix} was read")
            break
        cdx = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode({
            "url": prefix, "matchType": "prefix", "output": "json", "fl": "timestamp,original",
            "filter": "statuscode:200", "collapse": "urlkey", "limit": str(min(1000, 25 * limit))})
        sent += 1
        try:
            status, body = get(cdx, timeout=min(90, left() / 3))
        except FetchError as e:
            if refused(e.status, e.body):
                return [], notes
            notes.append(f"Wayback index unavailable for {prefix}: {str(e).rsplit(': ', 1)[-1]}")
            continue
        if refused(status, body):
            return [], notes
        if status != 200:
            notes.append(f"Wayback index answered HTTP {status} for {prefix}")
            continue
        try:
            rows = json.loads(body or b"[]")[1:]
        except ValueError:
            notes.append(f"Wayback index returned no JSON for {prefix}")
            continue
        for ts, original in rows:
            m = ID_PATTERNS[board].search(original)
            if not m:
                continue
            jid = m.group(1).lower()
            if jid in current_ids:
                continue
            clean = not re.search(r"/(application|apply)\b|[?%]", original[m.end():])
            old = best.get(jid)
            if old is None or (clean, ts) > (old[2], old[0]):
                best[jid] = (ts, original, clean)
        time.sleep(1.5)
    picked = sorted(best.items(), key=lambda kv: kv[1][0], reverse=True)[:limit]
    out, unreadable, attempted, failed_in_row = [], 0, 0, 0
    for n, (jid, (ts, original, _)) in enumerate(picked):
        if left() < 20:
            notes.append(f"Wayback: time budget ({WAYBACK_BUDGET} s) reached after {attempted} of {len(picked)} archived postings")
            break
        if n:
            time.sleep(WAYBACK_PAUSE)
        attempted += 1
        sent += 1
        try:
            status, body = get(f"https://web.archive.org/web/{ts}id_/{original}",
                               timeout=max(5, min(45, (left() - 5) / 2)))
        except FetchError as e:
            if refused(e.status, e.body):
                break
            unreadable += 1
            failed_in_row += 1
            if failed_in_row >= 2:
                notes.append(f"Wayback: two failed requests in a row after {sent} requests; archive phase stopped")
                break
            continue
        if refused(status, body):
            break
        failed_in_row = 0
        page = body.decode("utf-8", "replace") if status == 200 else ""
        title, text = "", ""
        if board == "ashby" and "window.__appData" in page:
            start = page.find("=", page.find("window.__appData")) + 1
            try:
                data, _ = json.JSONDecoder().raw_decode(page[start:].lstrip())
                posting = data.get("posting") or {}
                title = posting.get("title") or ""
                text = posting.get("descriptionPlain") or strip_html(posting.get("descriptionHtml") or "")
            except ValueError:
                pass
        if not text:
            m = re.search(r"(?is)<title[^>]*>(.*?)</title>", page)
            title = title or (html.unescape(m.group(1)).strip() if m else "")
            text = strip_html(page)
        if len(text) < 300:
            unreadable += 1
            continue
        out.append(dict(id=jid, title=re.sub(r"\s+", " ", title)[:120], dept="",
                        date=f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", url=f"https://web.archive.org/web/{ts}/{original}",
                        text=text, source="archived"))
    if picked:
        notes.append(f"Wayback: {len(best)} archived postings not open today; fetched {attempted}, "
                     f"readable {len(out)}, unreadable {unreadable}")
    elif not notes:
        notes.append("Wayback: no archived postings beyond the open ones")
    return out, notes


def norm_title(t):
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def split_segments(text):
    """Sentences and lines, whitespace-collapsed."""
    for seg in re.split(r"(?<=[.!?])\s+|\n+", text or ""):
        seg = re.sub(r"\s+", " ", seg).strip()
        if seg:
            yield seg


def shared_text_split(roles):
    """Split each role's text into (own text, blurb text).

    Blurb text is every sentence shared by >= 40% of roles (company blurb,
    benefits, legal, sometimes a stack paragraph pasted into every ad) plus
    every customer-list sentence. A match only there is one statement
    repeated, or a logo, not independent mentions of a tool in use."""
    segs = [list(split_segments(p["text"])) for p in roles]
    df = collections.Counter()
    for ss in segs:
        df.update({x.lower() for x in ss if len(x) >= 25})
    threshold = max(3, math.ceil(0.4 * len(roles)))
    shared = {k for k, c in df.items() if c >= threshold}
    out = []
    for p, ss in zip(roles, segs):
        own_part = [x for x in ss if x.lower() not in shared and not LOGO_SENTENCE.search(x)]
        shared_part = [x for x in ss if x.lower() in shared or LOGO_SENTENCE.search(x)]
        out.append((p["title"] + "\n" + "\n".join(own_part), "\n".join(shared_part)))
    return out, len(shared), threshold


def stack_sentences(roles, tech, cap=6, width=300, need=3, per_role=3):
    """Passages that name `need` or more listed technologies within `width`
    characters, with the roles that carry each (all, engineering, open,
    archived) and the newest of them, most common first. They show a company's
    stack paragraph word for word, bullet lists included, and the names in it
    that the technology list lacks (--terms counts those). Each role gives at
    most `per_role` passages that do not overlap."""
    found = {}
    for p in roles:
        # customer-list sentences ("trusted by OpenAI, PayPal ...") name logos, not a stack
        text = " ".join(s for s in split_segments(p["text"]) if not LOGO_SENTENCE.search(s))
        hits = sorted((m.start(), m.end(), name) for name, _, rx in tech for m in rx.finditer(text))
        used, mine = [], set()
        for _ in range(per_role):
            best = None
            for i, h in enumerate(hits):
                win = []
                for g in hits[i:]:
                    if g[1] - h[0] > width or any(h[0] < ue and g[1] > us for us, ue in used):
                        break
                    win.append(g)
                names = {g[2] for g in win}
                if win and (best is None or len(names) > best[0]):
                    best = (len(names), win)
            if best is None or best[0] < need:
                break
            s, e = best[1][0][0], max(g[1] for g in best[1])
            used.append((s, e))
            key = text[s:e].lower()
            if key in mine:
                continue
            mine.add(key)
            a = text.rfind(" ", 0, max(0, s - 30)) + 1
            b = text.find(" ", min(len(text), e + 30))
            frag = text[a: b if b != -1 else len(text)].strip()
            ent = found.setdefault(key, dict(text=frag, roles=0, names=best[0], engineering=0, open=0,
                                             archived=0, newest="", newest_title=""))
            ent["roles"] += 1
            ent["engineering"] += is_engineering(p)
            ent["archived" if p["source"] == "archived" else "open"] += 1
            if (p["date"] or "") >= ent["newest"]:
                ent["newest"], ent["newest_title"] = p["date"] or "", p["title"]
    ranked = sorted(found.values(), key=lambda v: (-v["roles"], -v["names"], v["text"]))
    return [dict(text=v["text"], roles=v["roles"], engineering=v["engineering"], open=v["open"],
                 archived=v["archived"], newest=v["newest"] or "-", newest_title=v["newest_title"])
            for v in ranked[:cap]]


def write_cache(path, data):
    """Save the fetched postings for reruns; a failure only warns."""
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError as e:
        print(f"warning: cannot write cache {path}: {e.strerror}", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="Count technologies across a company's public job postings.")
    ap.add_argument("board", choices=["greenhouse", "lever", "ashby", "auto"])
    ap.add_argument("token", help="board token, e.g. vercel for boards.greenhouse.io/vercel")
    ap.add_argument("--wayback", type=int, default=0, metavar="N",
                    help=f"also read up to N archived postings (cap {WAYBACK_CAP}; the archive "
                         f"phase stops after {WAYBACK_BUDGET} s and says so)")
    ap.add_argument("--min", type=int, default=8, help="roles needed for a medium grade (default 8)")
    ap.add_argument("--terms", default="", help="extra comma-separated terms to count")
    ap.add_argument("--json", metavar="FILE", help="also write the counts as JSON")
    ap.add_argument("--domain", help="the company's domain, for the ownership check")
    ap.add_argument("--show", default="", metavar="NAMES",
                    help="comma-separated technology names: list every role that names each, with its date, "
                         "engineering flag, department and the words around the mention")
    ap.add_argument("--cache", metavar="FILE",
                    help="postings cache: read the postings from FILE when an earlier run wrote it today, "
                         "otherwise fetch them and write FILE")
    a = ap.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", a.token):
        ap.error("token may contain only letters, digits, dot, dash and underscore")
    a.wayback = max(0, min(a.wayback, WAYBACK_CAP))
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    notes, cache = [], None
    if a.cache and os.path.isfile(a.cache):
        try:
            with open(a.cache, encoding="utf-8") as f:
                cache = json.load(f)
        except (OSError, ValueError):
            cache = None
        if not (isinstance(cache, dict) and cache.get("version") == 1 and isinstance(cache.get("postings"), list)):
            notes.append(f"cache {a.cache} is unreadable; postings fetched again")
            cache = None
        elif str(cache.get("token", "")).lower() != a.token.lower() or a.board not in ("auto", cache.get("board")):
            ap.error(f"--cache {a.cache} holds board '{cache.get('board')}' token '{cache.get('token')}'; "
                     "pass that board and token, or another --cache file")
        elif cache.get("fetched") != today:
            notes.append(f"cache {a.cache} is from {cache.get('fetched')}; postings fetched again")
            cache = None

    if cache:
        board, api_url, tried = cache["board"], cache.get("source", ""), cache.get("tried") or []
        postings = cache["postings"]
        notes.append(f"postings read from cache {a.cache} (fetched {cache['fetched']}); no board request sent")
    else:
        boards = ["ashby", "greenhouse", "lever"] if a.board == "auto" else [a.board]
        tried, postings, board, api_url, network_failures = [], None, None, None, 0
        for i, b in enumerate(boards):
            if i:
                time.sleep(1)
            try:
                url, found, outcome = fetch_board(b, a.token)
            except FetchError as e:
                network_failures += 1
                tried.append(f"{b}: network failure ({str(e).rsplit(': ', 1)[-1]})")
                continue
            tried.append(f"{b}: {outcome}")
            if found:
                board, api_url, postings = b, url, found
                break
        if not postings:
            if network_failures == len(boards):
                print(f"Network failure on every board tried ({'; '.join(tried)}). Try again later.", file=sys.stderr)
                sys.exit(5)
            if any("HTTP 429" in t for t in tried):
                print(f"Rate limited (HTTP 429) for token '{a.token}' ({'; '.join(tried)}). Try again later, "
                      "or fall back to search, and record it in Gaps.")
                sys.exit(6)
            print(f"No public postings for token '{a.token}' ({'; '.join(tried)}). "
                  "Check the careers page for the board name, or fall back to search.")
            sys.exit(4)
        cache = dict(version=1, board=board, token=a.token, fetched=today, source=api_url, tried=tried,
                     postings=postings, wayback=None)
        if a.cache:
            write_cache(a.cache, cache)

    wb = cache.get("wayback") or None
    if a.wayback:
        if wb and wb.get("requested", 0) >= a.wayback:
            archived = wb.get("postings") or []
            notes += wb.get("notes") or []
            notes.append(f"archived postings read from cache (requested {wb['requested']}); no archive request sent")
        else:
            current_ids = {p["id"].lower() for p in postings}
            archived, wnotes = wayback_postings(board, a.token, current_ids, a.wayback)
            notes += wnotes
            cache["wayback"] = dict(requested=a.wayback, postings=archived, notes=wnotes)
            if a.cache:
                write_cache(a.cache, cache)
        postings = postings + archived
    elif wb and wb.get("postings"):
        notes.append(f"the cache also holds {len(wb['postings'])} archived postings; "
                     f"pass --wayback {wb.get('requested')} to count them")

    # One role per distinct title: the same job posted in five cities counts once.
    roles = collections.OrderedDict()
    for p in postings:
        roles.setdefault(norm_title(p["title"]) or p["id"], p)
    roles = list(roles.values())

    tech = [(n, layer, re.compile(pat, fl)) for n, layer, pat, fl in TECH]
    for t in [x.strip() for x in a.terms.split(",") if x.strip()]:
        tech.append((t, "custom", re.compile(r"(?<![\w.])" + re.escape(t) + r"(?!\w)", re.I)))
    own = a.token.lower()

    texts, n_shared, shared_threshold = shared_text_split(roles)

    def snippet(body, m):
        return re.sub(r"\s+", " ", body[max(0, m.start() - 55): m.end() + 55]).strip()

    rows = []
    for name, layer, rx in tech:
        if name.lower().replace(" ", "") in (own, own.replace("-", "")):
            continue  # the company's own name appears in every posting
        hits, eng, arch, shared_only, example, shared_example, years = 0, 0, 0, 0, None, None, []
        for p, (own_text, shared_text) in zip(roles, texts):
            m = rx.search(own_text)
            if m:
                hits += 1
                eng += is_engineering(p)
                arch += p["source"] == "archived"
                if p["date"][:4].isdigit():
                    years.append(p["date"][:4])
                if example is None:
                    example = (snippet(own_text, m), p["title"])
                continue
            m = rx.search(shared_text)
            if m:
                shared_only += 1
                if shared_example is None:
                    shared_example = (snippet(shared_text, m), p["title"])
        if hits or shared_only:
            grade = ("medium" if hits >= a.min else "weak") if hits else "blurb"
            ex = example or shared_example
            span = (min(years) if min(years) == max(years) else f"{min(years)}-{max(years)}") if years else "-"
            rows.append(dict(name=name, layer=layer, roles=hits, engineering=eng, archived=arch, years=span,
                             blurb_only=shared_only, grade=grade, example=ex[0], example_title=ex[1]))
    rows.sort(key=lambda r: (-r["roles"], -r["blurb_only"], r["name"].lower()))

    current = [p for p in roles if p["source"] == "current"]
    eng_roles = sum(is_engineering(p) for p in roles)
    dates = sorted(p["date"] for p in current if p["date"])
    depts = collections.Counter((p["dept"] or "(none)").split(",")[0].strip() for p in current)

    print(f"== Job postings: {board} board '{a.token}' (checked {today}) ==")
    print(f"source: {api_url}")
    print(f"boards tried: {'; '.join(tried)}")
    print(f"postings: {sum(p['source'] == 'current' for p in postings)} open today"
          + (f" + {sum(p['source'] == 'archived' for p in postings)} archived" if a.wayback else "")
          + f"; distinct roles counted: {len(roles)} (engineering roles: {eng_roles}; the 'eng' column "
            "leaves out sales-side titles such as Solutions Engineer)")
    if dates:
        print(f"open roles first published: {dates[0]} to {dates[-1]}")
    adates = sorted(p["date"] for p in roles if p["source"] == "archived" and p["date"])
    if adates:
        print(f"archived roles captured: {adates[0]} to {adates[-1]} (capture dates, not posting dates)")
    names = sorted({p.get("company", "") for p in postings if p.get("company")})
    if names:
        print("board company name: " + ", ".join(names[:3]))
    ownership = None
    if a.domain:
        dom = a.domain.lower().strip()
        dom = re.sub(r"^(?:https?://)?(?:www\.)?", "", dom).split("/")[0]
        label = dom.split(".")[0]
        own_rx = re.compile(r"(?<![\w.])(?:" + re.escape(dom) + "|" + re.escape(label) + r")(?![\w])", re.I)
        named = sum(bool(own_rx.search(p["title"] + "\n" + p["text"])) for p in roles)
        ownership = dict(domain=dom, roles_naming_company=named, roles=len(roles))
        verdict = ("" if named >= max(1, len(roles) // 2)
                   else "  WARNING: few roles name the company; this board may belong to a namesake")
        print(f"ownership: {named} of {len(roles)} roles name '{label}' or {dom}{verdict}")
    print("departments (open roles): " + ", ".join(f"{k} {v}" for k, v in depts.most_common(8)))
    for n in notes:
        print(n)
    print(f"blurb text: {n_shared} sentences shared by >= {shared_threshold} roles, plus customer-list "
          "sentences ('trusted by ...'); matches found only there are counted apart, in the 'blurb' column")
    print(f"grade rule: medium when named in >= {a.min} distinct roles outside blurb text, weak below; "
          "grade 'blurb' means only blurb text names it (read it: customer logos are not a stack); "
          "a 'nice to have' mention still counts, so read the example")
    stacks = stack_sentences(roles, tech)
    print()
    print("stack sentences (3 or more listed technologies within 300 characters, with the roles that carry each; "
          "a repeated one may be a company statement: check the roles; a name in it that the table lacks "
          "needs --terms):")
    for s in stacks:
        print(f"  [{s['roles']} role{'s' if s['roles'] != 1 else ''}: eng {s['engineering']}, open {s['open']}, "
              f"archived {s['archived']}; newest {s['newest']}, \"{s['newest_title'][:60]}\"] \"{s['text'][:420]}\"")
    if not stacks:
        print("  (none)")
    print()
    print(f"{'technology':<18} {'layer':<34} {'roles':>5} {'eng':>4} {'arch':>4} {'blurb':>5} {'years':>9}  grade   example (role)")
    for r in rows:
        print(f"{r['name']:<18} {r['layer']:<34} {r['roles']:>5} {r['engineering']:>4} {r['archived']:>4} "
              f"{r['blurb_only']:>5} {r['years']:>9}  {r['grade']:<7} \"...{r['example']}...\" ({r['example_title'][:60]})")
    if not rows:
        print("(no listed technology is named in these postings)")

    # --show: every role that names a technology, so a mention that is an
    # integration, a rival product or a partner cloud can be dropped by hand.
    for want in [x.strip().lower() for x in a.show.split(",") if x.strip()]:
        match = [(name, rx) for name, _, rx in tech if name.lower() == want]
        if not match:
            print(f"\n== --show {want}: not a technology this script counts; add it with --terms ==")
            continue
        name, rx = match[0]
        lines = []
        for p, (own_text, shared_text) in zip(roles, texts):
            body, where = own_text, ""
            m = rx.search(body)
            if not m:
                body, where = shared_text, " [blurb]"
                m = rx.search(body)
            if m:
                kind = "archived" if p["source"] == "archived" else "open"
                lines.append(f"  {p['date'] or '-':<10} {kind:<8} {'eng' if is_engineering(p) else '-':<3}  "
                             f"{p['title'][:55]} ({(p['dept'] or '-')[:32]}){where}: \"...{snippet(body, m)}...\"")
        print(f"\n== Every role that names {name}: {len(lines)} (date is first published, or captured "
              "for an archived role) ==")
        print("\n".join(lines) if lines else "  (none)")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(dict(board=board, token=a.token, date_checked=today, source=api_url,
                           open_postings=sum(p["source"] == "current" for p in postings),
                           archived_postings=sum(p["source"] == "archived" for p in postings),
                           distinct_roles=len(roles), engineering_roles=eng_roles, min_for_medium=a.min,
                           blurb_sentences=n_shared, blurb_threshold=shared_threshold,
                           departments=dict(depts), ownership=ownership, notes=notes,
                           stack_sentences=stacks, technologies=rows), f, indent=2)


if __name__ == "__main__":
    main()
