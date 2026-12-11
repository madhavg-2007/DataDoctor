# Data quality score

Current heuristic:
- Completeness: 40%
- Uniqueness: 30%
- Validity: 30%

Completeness = (1 - missing cells / total cells) * 100.
Uniqueness = (1 - duplicate rows / total rows) * 100.
Validity currently checks values only in columns whose names include `email`.
If no email values are evaluated, validity defaults to 100 for calculation, but the
API returns a note explaining that this does not prove all values are valid.

This score is a learning-MVP heuristic, not a universal data-quality standard.
Future versions should allow configurable rules and clearly distinguish
"not evaluated" from "passed".
