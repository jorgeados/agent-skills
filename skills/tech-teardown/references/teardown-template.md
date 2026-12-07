# Teardown template

Write `teardown-<domain>.md` with exactly these six sections, in this order, under these headings. Other skills read them by name: product-loop step 5, startup-design's competitor wave, and any later teardown that diffs against this one.

```markdown
# Tech teardown: <Company> (<domain>)
_Checked <YYYY-MM-DD> by tech-teardown from public sources only. Strength: strong = disclosed by the company, medium = detected from outside, weak = hinted. Confidence: high, medium or low._

## Summary
<Three to five sentences: what the product runs on, the headline architecture, the vendor dependencies that matter most to a competitor, the overall confidence, and the biggest unknown.>

## Evidence
| Signal | Finding | Source URL or command | Strength | Date checked |
|---|---|---|---|---|
| E1 · DNS NS | DNS hosted on Cloudflare | `passive_signals.sh linear.app` | strong | 2026-10-25 |
| E2 · HTTP headers | linear.app answers through Cloudflare, with a Google Cloud load balancer behind it (`via: 1.1 google`) | `passive_signals.sh linear.app` | medium | 2026-10-25 |
| E3 · Job postings, stack paragraph | Engineering postings repeat "Node, Postgres, Temporal, and Redis in the backend" (one company statement) | `job_signals.py ashby linear` | medium | 2026-10-25 |

## Stack by layer
| Layer | Technologies (strength; evidence) |
|---|---|
| frontend | <name (strength; E#), ...> or no public signal |
| backend and languages | |
| data stores | |
| hosting and CDN | |
| auth | |
| payments | |
| analytics and monitoring | |
| AI and ML | |
| developer tooling | |
| email, support and business tools | |

## Inferred architecture
1. <claim> - confidence: <high|medium|low> - basis: E2, E9 (<why these rows support it>).
2. ...

**Data model sketch:** <the main entities and their relations, when the API schema or docs show them; otherwise "not public">.

## Tech stack signals
<One paragraph, no line breaks, at most 120 words, ready to paste into the "Tech stack signals" field of startup-design's competitor profile. Give the four to six facts that matter most, each with its strength or confidence in brackets, and end with "Full teardown: <path to this file>.">

## Gaps and next checks
- <what is unknown or conflicting> - next check: <the cheapest way to find out, with any optional paid source named as optional>.
- Checked with no finding: <each source read that gave nothing, for example "changelog read, names no technology"; "GitHub organisation: none confirmed"; "DeepWiki: tools absent">.
```

## Writing rules

- **Evidence**: one row per signal. Put the ID (E1, E2 ...) at the start of the Signal cell, because the five columns are fixed. Strength is exactly `strong`, `medium` or `weak`, per `grading.md`. Dates are YYYY-MM-DD. A command cell names the script and its arguments, with any pipe inside it written as `\|`; a URL cell links the exact page.
- **Stack by layer**: all ten rows, in this order, with "no public signal" for an empty layer. Each entry is a finding, worded no further than its strongest row shows, followed by that row's strength and the Evidence IDs: "Stripe account (strong; E3)", not "Stripe billing (strong; E3)". Anything beyond what a row shows belongs in Inferred architecture, with a confidence.
- **Inferred architecture**: each claim ends with its confidence and its Evidence IDs. Cover the request path (edge, application, data), the regions, and the riskiest outside dependency.
- **Tech stack signals**: the caller pastes it unchanged, so it must stand alone: strengths and confidences in brackets, no Evidence IDs.
- **Gaps and next checks**: every disclosed source (SKILL.md Step 2) that was not found, every unidentified token or host, every conflict between rows, and every site that answered with a bot check. End with one "Checked with no finding" bullet for the sources that were read and gave nothing, so a reader can see they were checked.
- **Secrets and people**: token values, cookie values and API keys never appear; the vendor name is the finding. Write findings without employees' names ("a co-founder's talk"); a cited URL may contain one.

## Checklist

`python3 -I -B ~/.claude/skills/tech-teardown/scripts/check_teardown.py <file>` checks these mechanically and prints PASS or each failure:

- [ ] Six sections with the exact headings above, in order, under a `# Tech teardown: <Company> (<domain>)` title.
- [ ] Every Evidence row has five cells, an E-number, a URL or command, one of the three strength values, and a YYYY-MM-DD date.
- [ ] Stack by layer has the ten layers, in order, none empty.
- [ ] Every Evidence ID cited in Summary, Stack by layer, Inferred architecture and Gaps exists in the Evidence table, and every inference states a confidence.
- [ ] Tech stack signals is one paragraph of at most 120 words, with no Evidence IDs, that ends with "Full teardown: <path>."
- [ ] No token value appears: no verification key with its value (`stripe-verification=6EC2FC...`, `ZOOM_verify_rSExBw...`), no `MS=ms`, `SFMC-` or `pardot` value, no value cut to six characters and `...`, and no API key.

These need your judgement:

- [ ] No inference claims more confidence than `grading.md` allows for its rows.
- [ ] Gaps and next checks lists every disclosed source that was not found, every unidentified token and every conflict.
- [ ] No cookie values appear anywhere, and no employee is named outside a cited URL.
