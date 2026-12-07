# Demand: <pick id> <pick title>
DEMAND VERDICT: <GO, NARROW, PIVOT, KILL or DEFER> — <one sentence: what the pre-registered rule showed and what the user decided>

<!-- Exactly one DEMAND VERDICT: line. Until the verdict, write: DEMAND VERDICT: PENDING — test in the field until <stop date>. -->

## Concept cards
<The pick's card and each control card, exactly as respondents saw them: the problem in users' words, what the product does, how it works in one sentence, the price with its billing unit.>

## Forcing questions
Stage: <pre-product, users or paying>

| Q | Question | Answer | Tag | Source |
|---|---|---|---|---|
| Q1 | Who, by name or role, has this problem today and has already spent money, hours or reputation on it? What exactly did they do? | <answer, restated in the user's words> | <[Evidence: link], [User-reported] or [Unknown]> | <user, evidence.md E-id, or respondent id> |
| Q2 | What do they use instead, what does it cost them each month in money and time, and why have they not switched? | <answer> | <tag> | <source> |
| Q3 | Which narrow group feels it worst, small enough that you could list twenty of them? What makes it worse for them? | <answer> | <tag> | <source> |
| Q4 | What is the smallest thing one of them would pay for this month, and what will you leave out to ship it? | <answer> | <tag> | <source> |
| Q5 | What have you seen a real user do, not say, that surprised you or changed the plan? | <answer> | <tag> | <source> |
| Q6 | Why will this matter more in three years rather than less? Which trend carries it, and which platform move could erase it? | <answer> | <tag> | <source> |

<!-- A question not asked at this stage reads: not asked at this stage, tagged [Unknown]. A deciding question tagged [Unknown] blocks GO. -->

## Demand gaps
| Gap | Status | Link |
|---|---|---|
| Evidence | <closed, partly closed or open> | <link or -> |
| Specificity | <status> | <link> |
| Counterfactual | <status> | <link> |
| Attachment | <status> | <link> |
| Durability | <status> | <link> |
| Failure world | <status> | <link> |

## Kill assumptions
| Claim | Kill criterion | Cheapest test |
|---|---|---|
| <load-bearing claim> | <the threshold at which the run stops or changes course> | <the smallest experiment, how long it takes, and what result passes> |

<!-- The top 3 to 5 failures from raw/redteam.md. -->

## Red team
<Summary of raw/redteam.md: the ranked "fails if" lines, and what holds up.>

## Pre-mortem
<!-- Summary of raw/premortem.md: Tigers with their urgency, Paper Tigers, Elephants. When it did not run, the line: skipped: <reason>. The exit check fails while this section holds only comments. -->

## Outside read
<!-- The agreement matrix from the council run, with each seat's status line. When it did not run, the line: skipped: <reason>. -->

## Evidence against
<!-- One line per item that argues against demand for the pick, each with its link or respondent id. The exit check fails while this section holds only comments. -->

## Purchase-intent test
Prereg: raw/prereg.md#<h12>, registered <YYYY-MM-DD HH:MM>
<The tables score_intent.py printed, pasted unchanged.>
Precision: <with n respondents, the 95% interval of each mean is about plus or minus <x>; the verdict leans on the side-by-side comparison and on commitments.>

<!-- At stage paying, add a level-3 heading named Paying customers, then one linked paying customer per line for the narrow wedge, as the prereg defines them. -->

## Price evidence
- <price point, what it is anchored on, and the source> (<link>)

## Decision
"<the user's words, quoted>" (<YYYY-MM-DD>)
Segment: <the segment named in the prereg's Segments for NARROW; NARROW only, else delete this line>
