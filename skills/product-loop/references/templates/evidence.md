# Problem evidence: <the problem in the users' words>
Checked: <YYYY-MM-DD> · Window: <oldest published date> to <newest published date> · Held back: <n> descriptions of how a product solves the problem (listed under Flags)

<!-- Step 1 writes this file; adhd, idea-tournament and every later step read it. Problem facts only: complaints, workarounds, spend and unmet needs. A rival appears only as "uses X as a workaround". Keep the file under 40 KB. -->

## Problem statement
<One paragraph: who has the problem, when it bites, and what it costs them. No solution and no product feature.>

## Signals
| ID | Type | What happened | Who | Pain | Source type | URL | Published | Checked |
|---|---|---|---|---|---|---|---|---|
| E01 | <complaint, workaround, spend, unmet-need or search-demand> | <what the person did or said, at most 25 words> | <role, never a name or handle> | <P1> | <forum, social, review-site, app-store, issue-tracker, job-ad, news, survey or user-reported> | <https://...> | <YYYY-MM-DD> | <YYYY-MM-DD> |

<!-- One row per person, not per post. Pain holds the cluster ids from Pain clusters. Mark behaviour (what someone did or paid) apart from statements in What happened. -->

## Pain clusters
- P1 <the pain in one line>: <n> people on <n> domains (<E01, E04>)

## Four basics
- who suffers: <statement> (<link>)
- how often: <statement> (<link>)
- current workaround: <statement> (<link>)
- cost of the workaround: <statement> (<link>)

<!-- Write the word missing in place of a statement and link when no source covers the item. -->

## Workarounds and their cost
- <workaround>: <cost in money, hours or reputation> (<E-ids>)

## Unmet needs
- <the job nothing does today> (<E-ids>)

## Who has it worst
<The narrowest group that feels the pain most, and why, with E-ids. Step 4 recruits from this group.>

## Users' own words
- "<quote of at most 25 words>" (<E-id>)

<!-- At most 10 quotes. -->

## Summary for judges
<At most 250 words of problem facts, each with its link. idea-tournament's judges read this section. No rival features.>

## Evidence against
- <what argues against the problem being common, costly or urgent> (<link>)

## Sufficiency check
<The counts against `state.py explain 1`, and the verifier result.>

## Gaps
- <what was searched for and not found>

## Flags
- Held back: <n> solution descriptions, by source: <E-ids or links>
- <anything a reader should treat with care, such as one forum supplying most rows>
