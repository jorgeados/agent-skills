# Grading rubric

Two scales, never mixed. **Strength** grades one Evidence row: how directly its source shows the fact. **Confidence** grades one inference: how well its Evidence rows support it. Strength values are exactly `strong`, `medium` and `weak`. Confidence values are exactly `high`, `medium` and `low`.

## Strength of one Evidence row

| Strength | Meaning | Sources |
|---|---|---|
| strong | **Disclosed**: the company published it about itself | DNS records it published (verification TXT tokens, SPF includes, MX, NS, CNAME, CAA, DMARC); its sub-processor list; its status-page components and incident write-ups; its trust centre; its engineering blog and its changelog (one source type); talks by its staff about its system (staff status shown by the company's own page or the event's speaker listing, never by personal profiles); its own docs, such as security, data-residency and self-hosting pages; its own public repositories, about those repositories |
| medium | **Detected**: observed from outside | HTTP response headers, including Content-Security-Policy; script and link hosts in its HTML; certificate-transparency subdomain names; the owners of the IP addresses its A records point to (an owner names the network, which may carry a platform built on it: vercel.com sits on Amazon addresses but is served by Vercel); its SDK packages on npm or PyPI and their dependencies; the shape of its public API docs; a technology named in 8 or more distinct roles in its job postings; a stack paragraph that two or more of its engineering roles carry (one company-written statement, an exception to the 8-role count; see Job postings) |
| weak | **Hinted**: one mention, someone else's claim, or reasoning | a technology named in fewer than 8 roles, or a stack paragraph in a single role; a third-party profile (StackShare, BuiltWith or Wappalyzer free pages, G2 integration lists, Crunchbase, TheirStack); a DeepWiki summary not yet confirmed in the repository; any inference |

"Its own docs" and "public API docs" differ on purpose. A docs sentence that names a technology ("data is stored in PostgreSQL in us-east-1") is a disclosure, so it is strong. The API's shape, from which you deduce a technology (GraphQL, `cus_`-style IDs, cursor pagination), is detection, so it is medium.

The stack-paragraph exception exists because the company wrote that paragraph to describe its own systems, which says more than scattered mentions of a tool. Postings can still be copied forward or aspirational, so the paragraph stays medium, not strong.

## Rules for writing an Evidence row

1. **Write the finding at the strength of its evidence.** A `stripe-verification` TXT token proves that someone verified the domain with Stripe, so the strong finding is "has a verified Stripe account". "Bills customers through Stripe" is an inference. It needs more rows, such as `js.stripe.com` in the CSP or a `checkout.` subdomain.
2. **Scope the finding to the host it came from.** Headers from `example.com` describe the marketing site. The `app.` and `api.` hosts can run elsewhere. Website builders (Webflow, Framer, WordPress, HubSpot CMS) say nothing about the product.
3. **Allowed is not loaded.** A CSP lists what a page may load. Write "CSP allows js.stripe.com", not "loads Stripe", unless the HTML also references the host.
4. **Date the finding when the source is dated.** A 2019 blog post is strong evidence about 2019, so write "used MongoDB in 2019 (blog)". A row is old when its source is dated more than 2 years before the check, or, for an archived job posting, more than 12 months. A role that is still open is current, whatever its first-published date, so a stack paragraph that any open role carries is current. Only a paragraph whose roles are all archived takes the date of its newest role (the `newest` date in the `stack sentences` block). `--show <name>` gives each role's date, which for an archived role is its capture date. A current-state inference that rests only on old rows drops one confidence level. Keep the strength.
5. **Absence is not evidence.** "No public signal" means unknown. Back-end tools rarely show on public pages.
6. **Conflicting rows stay.** Keep both. Prefer the stronger row, then the newer one, and name the conflict in Gaps and next checks.
7. **Unknown names get one lookup.** Search an unrecognised token prefix or host once. If it is still unknown, list it in Gaps as unidentified rather than guess a vendor.
8. **The company's own products are not its stack by default.** Vercel's postings name Next.js because Vercel makes it. Internal use of its own product is likely, but it is an inference.
9. **Paid detectors grade like detection.** A BuiltWith or Wappalyzer live detection is medium for front-end tools and weak for back-end guesses.
10. **One row, one source.** Cite the exact URL or the exact command. The date checked is the day you saw it.

## Job postings

`scripts/job_signals.py` applies the count rule: medium at 8 or more distinct roles, weak below. One title counts once, however many cities it is posted in. Read the example column before you cite a count:

- **Blurb rows are not a stack.** Grade `blurb` means the name appears only in text shared by most postings, or in a customer-list sentence ("trusted by OpenAI, PayPal ..."). Read them; customer logos are not technologies.
- **A stack paragraph is one statement.** A stack paragraph is text in an engineering role that describes the company's own systems ("our stack", "we use", "on the backend"). Near-identical wordings are one statement: Linear's postings say "React, MobX, styled-components on the frontend" in 3 roles and "React, MobX, StyleX on the frontend" in the newest one. Cite the statement as one row that quotes one posting: medium when two or more engineering roles carry it, weak when one role does. The wording in the newest role is the current one; a name that it drops (styled-components here) goes in Gaps as a likely migration, not into a conflict between rows. The `stack sentences` block quotes these passages with the roles, engineering roles, open and archived roles that carry each, and the newest role's date and title. Read the title first: a passage from sales roles about partner clouds is not a stack paragraph. This holds whether or not the script marked the paragraph `blurb`, and the statement replaces the per-technology counts for the names it lists.
- **Partner clouds are not hosting.** Sales roles name AWS, Google Cloud and Azure as partners or as customers' platforms. Judge hosting from engineering roles (the `eng` column, which leaves out sales-side titles such as Solutions Engineer) and their wording.
- **Integrations and rival products are not the stack.** A product the company integrates with ("Jira sync") or a rival named as experience a candidate may bring ("Linear and/or Jira strongly preferred") is not a tool it uses. `--show <name>` lists every mention, so you can drop these and regrade by hand; cite the integration, when it matters, as a product feature.
- **Nice-to-have is still a mention.** "Bonus: experience with Rust" counts. The inference that Rust runs in production needs a second source.
- **Archived roles are dated.** Roles read with `--wayback` carry capture dates, so write "named in 9 roles posted 2023-2026".

## Confidence of one inference

| Confidence | Rule |
|---|---|
| high | One strong row states the fact directly; or two rows of medium or strong strength, from different source types, each point to the fact itself; and no row conflicts |
| medium | One medium row states it; or one strong or medium row implies it; or two or more weak rows of different source types agree |
| low | Only weak rows, or reasoning from what similar companies typically run |

A strong row counts wherever the table asks for a medium one. A row points to the fact itself when it names the vendor or technology in question: `via: 1.1 google` and a `us-central1` host name both point to Google Cloud, while a `checkout.` subdomain points to a checkout page, not to Stripe. A source type is one item in the Sources column of the strength table: HTTP headers, HTML hosts, certificate-transparency names, IP owners, packages, API docs and job postings are seven types, for example. Headers from several of the company's hosts are still one type, so `via: 1.1 google` on linear.app and api.linear.app is one medium row's worth; a header and a certificate-transparency name are two types.

## Worked examples (checked 24-25 Oct 2026)

| Inference | Rows | Confidence |
|---|---|---|
| linear.app's front door is Cloudflare | NS on `ns.cloudflare.com` (strong); `server: cloudflare` and `cf-ray` headers (medium) | high |
| Linear's back end runs on Google Cloud | `via: 1.1 google` behind Cloudflare on linear.app and api.linear.app (medium); crt.sh names `admin-api-us-central1`, `-us-east1` and `-europe-west1` (medium); a stack paragraph repeated in engineering postings, "Hosted on Google Cloud with k8s" (medium, one statement) | high |
| Linear's public API is GraphQL | `packages/sdk/src/schema.graphql` in the linear/linear repository (strong for the SDK); `@linear/sdk` on npm depends on `@graphql-typed-document-node/core` (medium) | high |
| Vercel bills customers through Stripe | five `stripe-verification` TXT tokens (strong, but they prove accounts only, so they imply billing); `checkout.vercel.com` in crt.sh (medium, but it names no payment vendor) | medium |

## Layers

The Stack by layer table has these ten rows, in this order. The first nine are the technical layers. Business tools get the last row, because most DNS tokens point there. Every table and host group in `fingerprints.md` names its layer, so a vendor lands in the same row on every run. Object storage, browser-facing data services and search indexes go in data stores; marketing pixels and status pages go in analytics and monitoring; trust centres and consent tools go in email, support and business tools.

| Layer | Usually shows in |
|---|---|
| frontend | HTML asset paths (`/_next/` means Next.js or a framework that copies its layout, such as vinext), `x-powered-by` and framework headers, CSP hosts, public client repositories, frontend roles |
| backend and languages | job postings, public repositories and SDKs, cookie names (`JSESSIONID`, `_<app>_session`), API docs, engineering blog |
| data stores | job postings, sub-processor list, status components, self-hosting docs, engineering blog |
| hosting and CDN | NS, CNAME and IP-owner lookups, headers, status-page regions, crt.sh region names, sub-processor list; containers and infrastructure as code (Kubernetes, Terraform) go here too |
| auth | CSP (Auth0, Clerk, WorkOS, Okta), SAML and SCIM docs, `saml` or `sso` subdomains, cookie names |
| payments | `stripe-verification` TXT, `js.stripe.com` in the CSP, `checkout.` and `billing.` subdomains, sub-processor list |
| analytics and monitoring | CSP and HTML (Sentry, Datadog, PostHog, Segment), `report-to` headers, sub-processor list, job postings |
| AI and ML | TXT tokens (OpenAI, Anthropic), `api.openai.com` in the CSP, sub-processor list, status incidents that name model vendors, job postings |
| developer tooling | GitHub organisation and workflows, AI coding files (`CLAUDE.md`, `AGENTS.md`, `.cursorrules`), TXT tokens (Cursor, Linear, Atlassian), job postings |
| email, support and business tools | MX, SPF includes, TXT tokens, the DMARC report vendor, support widgets in the HTML |
