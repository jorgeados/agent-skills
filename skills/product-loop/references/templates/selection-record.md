# Selection: <layer-slug>
- **Finalists:** <leader>, <challenger>, <optional second challenger>, <option> (wildcard)
- **Pick:** <option>
- **Version:** <exact version> (<release date>)
- **Runner-up:** <option>
- **Runner-up wins if:** <the condition that would flip the pick>
- **Strongest argument against:** <the best case against the pick>
- **Answer:** <why the pick still holds>
- **Cheapest reversal:** <how to undo the pick, and its cost in builder-days>
- **Lock-in and exit cost:** <export format, open standard, self-hosting, migration estimate in builder-days, licence>
- **Sensitivity:** <holds or fragile> when the two heaviest weights move by 20% either way
- **Evidence dates:** <YYYY-MM-DD, YYYY-MM-DD>
- **Refresh by:** <YYYY-MM-DD, two quarters after the newest evidence date>

<!-- Step 7d writes this file to work/selection/<layer-slug>.md and copies the labels above into PLAN.md section 6 under ### <layer-slug>. -->

## Requirements
### HARD
- <pass-or-fail requirement: an [LB] ceiling, a HARD constraint, compliance, platform, licence or team skill>

### Weighted preferences
| Preference | Weight |
|---|---|
| Fit to [LB] budgets | 25 |
| Build speed for the chosen builder | 20 |
| Cost at launch and at 12-month scale | 15 |
| Ecosystem health and five-year regret | 15 |
| Lock-in and exit cost | 15 |
| Operational burden | 10 |

## Scored matrix
| Criterion | Weight | <leader> | <challenger> | <wildcard> |
|---|---|---|---|---|
| <criterion> | <weight> | <1 to 5> (<source, date>) | <score> (<source, date>) | <score> (<source, date>) |
| Weighted total | 100 | <total> | <total> | <total> |

<!-- A vendor's number needs an independent second source. A cell that separates the top two finalists needs two sources. Mark contested cells. -->

## Cost
- At launch: <monthly cost and its basis>
- At the 12-month scale in PLAN.md section 5: <monthly cost and its basis>
- Pricing history: <what changed in the last 12 months, from the Wayback Machine>
