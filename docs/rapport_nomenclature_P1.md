# P1 - Nomenclature Review

## Objective
Review the first 25% of the nomenclature triples.

## Dataset
- Original triples: 1551
- P1 reviewed subset: 388 triples
- Review report: `nomenclature_P1_review.csv`

## Automated validation results
| Verdict | Count |
|---|---:|
| VALID | 207 |
| REVIEW | 180 |
| INVALID | 1 |
| Total | 388 |

## Manual review
Selected REVIEW groups were examined to check:
- Brand-to-ingredient relationships.
- Missing or additional components in combinations.
- Salt and substance-name normalization.
- Citation completeness.

Cases requiring further evidence or confirmation remain REVIEW.

## Important note
Proposed citations are not automatically inserted into the original triples.
No uncertain relationship is silently changed to VALID.

## Output
`docs/nomenclature_P1_review.csv`
