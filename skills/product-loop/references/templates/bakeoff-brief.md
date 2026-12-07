# Bake-off brief: <product>

<!-- Step 7e. Part 1 becomes work/bakeoff/brief.md, the drafters' question. Part 2 is the layout of work/bakeoff/judge-AB.md and judge-BA.md. Part 3 becomes work/bakeoff/headings.txt. Part 1 names no pick and no score, and nothing says who drafts or judges. Redact secrets; in confidential mode, ask before any send. -->

## Part 1: the drafters' brief

You are designing the architecture of release 1 of a product. Work only from the text below; open no files and run no searches. Where the text leaves a choice open, choose and say why.

### Problem and product
<The problem in one paragraph, from evidence.md's Summary for judges. The pick's concept card.>

### Magic moment and finish list
<The scene from PLAN.md section 3, the finish-list items with their done-criteria, and one line per golden artifact saying what it shows.>

### Budgets and HARD requirements
<The section 5 budgets table, with the [LB] budgets marked. The HARD requirements: [LB] ceilings, HARD constraints, compliance, platform, licence, team skills.>

### Finalists per layer
<For each load-bearing layer: the finalists with their evidence, as the selection records give it. No pick, no scores, no runner-up.>

### Core interface and constraints
<The core module interface from step 7c, when it ran. The constraints from STATE.md. The team, the time to release 1, and the monthly running-cost ceiling.>

### What to write
Write at most 1,500 words, under exactly these headings, in this order:

```
## 1. Summary
## 2. Components and responsibilities
## 3. Request path of the magic moment
## 4. Data model
## 5. Technology per layer
## 6. How each [LB] budget is met
## 7. Failure modes and handling
## 8. Security and privacy
## 9. Cost at launch and at 12 months
## 10. Simplest architecture that could work, and why this one beats it
```

Under heading 3, give the latency of each hop. Under heading 5, give each version; a choice outside the finalists needs its own evidence.

## Part 2: the judge file

Each judge file holds, in this order: the line below, Part 1's facts (without "What to write"), "Design A" followed by the design labelled A, "Design B" followed by the design labelled B, the rubric, and the reply form. judge-AB.md shows A first; judge-BA.md shows B first, with the labels unchanged.

You are judging two architecture designs for release 1 of the product described below. Read both in full, then judge them against the rubric. "Both are sound" is an acceptable conclusion, and TIE is a valid answer.

### Rubric
1. A design that breaks a HARD requirement or an [LB] ceiling loses, unless both do.
2. Evidence that each [LB] budget is met.
3. Fit to the magic moment and the wedge.
4. Simplicity for the stated team.
5. Running cost at 12-month scale.
6. Lock-in, and the cost to reverse the riskiest choice.
7. Failure handling.

### Reply form
Reply in exactly this form:

```
WINNER: A | B | TIE
HARD: <does each design meet every HARD requirement; name any failure>
BUDGETS: <for each [LB] budget, which design shows it is met, and how>
EDGE: <one line per criterion 2 to 7: A, B or even, and why>
GRAFTS: <up to 5 parts of the other design worth moving into the winner: what, why, risk>
CONCERNS: <what still worries you about the winner>
```

## Part 3: headings.txt

```
## 1. Summary
## 2. Components and responsibilities
## 3. Request path of the magic moment
## 4. Data model
## 5. Technology per layer
## 6. How each [LB] budget is met
## 7. Failure modes and handling
## 8. Security and privacy
## 9. Cost at launch and at 12 months
## 10. Simplest architecture that could work, and why this one beats it
```
