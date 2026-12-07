# The purchase-intent test

_Read at step 4, when you design the demand test, write `raw/prereg.md`, draft the outreach, or score the results._

The test asks about 15 target customers how likely they are to buy the pick at a stated price, beside 1 or 2 controls, and asks each for one commitment. Claude designs it and drafts every message. The user runs it. `scripts/score_intent.py` scores it against a rule written down before any answer arrived.

## 1. Why 15 real people

Kornish and Ulrich found that the average purchase intent of target customers is the best single indicator of an idea's value, and that about 15 people in the target market give a reliable reading. Girotra et al. cite that result, and also found that novelty did not predict purchase intent ([working paper](https://mackinstitute.wharton.upenn.edu/wp-content/uploads/2023/08/LLM-Ideas-Working-Paper.pdf)). So the test measures intent from people, never from models. Simulated respondents never count. A Claude persona may pilot the wording once, recorded in demand.md as a pilot.

## 2. Who

- The segment under "Who has it worst" in evidence.md.
- A screener of 2 to 4 questions: had the problem in the last 3 months; uses a workaround now; for a business product, holds a buying role.
- Exclude friends, family, colleagues and anyone who has seen the idea.

## 3. Channels

At least 2 channels, with at most 5 completes from any one channel or community, so one forum cannot decide the verdict. Paid panels run only if the user chooses and pays for them; product-loop never buys one.

## 4. Cards

- The pick, plus up to 2 runners-up as controls. Each respondent sees all cards in a rotated order (a Latin square: each card appears in each position equally often).
- Every card has the same length, neutral wording and no brand: the problem in users' words, what the product does, how it works in one sentence, and the price with its billing unit.
- In confidential mode, the cards are idea text: the user decides who sees them.

## 5. Questions

Per card: "How likely are you to buy this at <price>?" on a 5-point scale, from 1 (definitely would not) to 5 (definitely would).

After all cards:

1. "What do you use instead today, and what does it cost you?"
2. Optionally: "What is the most you would pay?"
3. One commitment ask for the pick: an early-access email (weak), a booked follow-up or pilot call (medium), or a pre-order, deposit or letter of intent (strong).
4. One line on why.

The commitment ask names the pick only, so the controls have no commitment data. A control "meets the bar" on mean intent alone.

## 6. Sample and timing

15 qualified completes. Read the result at 12 or more. The stop date is at most 10 days after the pre-registration. With fewer than 12 qualified completes by the stop date, the result is INCONCLUSIVE.

## 7. The CSV

The user saves the results as `raw/purchase-intent.csv`, one row per respondent, with this header:

```
respondent,date,channel,screener_pass,segment,card_order,intent_<pick id>,intent_<control id>,max_price,commitment,commitment_type,alternative,other_pain,why
```

- `respondent`: an id such as R01. Never a name, email or handle; state.py and score_intent.py refuse any `@`.
- `date`: YYYY-MM-DD, on or after the pre-registration date.
- `screener_pass`: yes or no.
- `segment`: the segment's name exactly as `## Segments for NARROW` in the prereg lists it, or `other`.
- `intent_<id>`: one column per card, 1 to 5.
- `commitment`: none, weak, medium or strong.
- `alternative` and `other_pain`: code each free answer into a short label, such as `spreadsheet` or `landlord-delay`, so identical answers match when they are counted.

## 8. The house-default rule

The prereg's Thresholds section says `Rule: house default`, or the user's edited rule. The user may edit the rule in the prereg before any data arrives, never after.

| Verdict | Condition |
|---|---|
| GO | The pick's mean intent is at least 3.5, at least 2 respondents accept a medium or strong commitment, and no control's mean beats the pick's by 0.5 or more |
| NARROW | GO is missed overall, but a segment named in the prereg, with at least 5 qualified respondents, meets the GO bar within that segment |
| PIVOT | A control's mean is at least 3.5 and beats the pick's by 0.5 or more; or at least 5 qualified respondents name the same alternative or the same other pain |
| KILL | The pick's mean is below 2.5, nobody accepts a medium or strong commitment, and no control or named segment meets the bar |
| INCONCLUSIVE | Anything else, including fewer than 12 qualified completes |

score_intent.py checks these in the order of the table and prints the first that holds, with every check behind it.

**Early stop.** After 8 qualified responses, if nobody rated the pick 4 or 5 and nobody accepted any commitment, stop the test and recommend KILL or PIVOT. If the true share of 4-or-5 answers were 30%, this would happen about 6% of the time (0.7^8 ≈ 0.058).

**Stage paying.** When the product already has paying users, behaviour can replace stated intent: at least 3 linked paying customers for the narrow wedge, as the prereg defines them, listed under `### Paying customers` in demand.md.

## 9. Precision

With 15 respondents, the 95% interval of a mean is about ±0.5 when the standard deviation is about 1. For a share of 6 in 15, the Wilson interval runs from about 20% to 64%. So the verdict leans on the side-by-side comparison with the controls and on the commitments, not on one absolute number. demand.md carries this precision note under the score tables.

## 10. Roles

- Claude drafts the screener, the cards, the outreach messages and the CSV header.
- The user approves the prereg, sends every message, collects the answers and saves the CSV.
- product-loop never publishes a page, takes a payment or contacts a respondent.
