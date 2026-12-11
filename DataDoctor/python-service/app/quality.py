import re
import pandas as pd

def profile_dataframe(df: pd.DataFrame) -> dict:
    rows, cols = df.shape
    total_cells = rows * cols
    missing_cells = int(df.isna().sum().sum())
    completeness = 100.0 if total_cells == 0 else round((1 - missing_cells / total_cells) * 100, 2)

    duplicate_rows = int(df.duplicated().sum()) if rows else 0
    uniqueness = 100.0 if rows == 0 else round((1 - duplicate_rows / rows) * 100, 2)

    email_columns = [c for c in df.columns if "email" in str(c).lower()]
    invalid_email_count = 0
    evaluated_email_values = 0
    email_pattern = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    for column in email_columns:
        values = df[column].dropna().astype(str)
        evaluated_email_values += len(values)
        invalid_email_count += sum(not bool(email_pattern.match(v.strip())) for v in values)

    validity = 100.0 if evaluated_email_values == 0 else round(
        (1 - invalid_email_count / evaluated_email_values) * 100, 2
    )
    score = round(0.40 * completeness + 0.30 * uniqueness + 0.30 * validity, 2)

    missing_by_column = {
        str(column): int(count)
        for column, count in df.isna().sum().items()
        if int(count) > 0
    }
    suggestions = []
    for column, count in missing_by_column.items():
        suggestions.append({
            "type": "missing_values",
            "column": column,
            "count": count,
            "message": f"{count} missing value(s) found in '{column}'. Review before filling."
        })
    if duplicate_rows:
        suggestions.append({
            "type": "duplicate_rows",
            "count": duplicate_rows,
            "message": f"{duplicate_rows} duplicate row(s) found. Review before removing."
        })
    if invalid_email_count:
        suggestions.append({
            "type": "invalid_email",
            "count": invalid_email_count,
            "message": f"{invalid_email_count} invalid email-like value(s) found."
        })

    return {
        "row_count": rows,
        "column_count": cols,
        "columns": [str(c) for c in df.columns],
        "missing_cells": missing_cells,
        "missing_by_column": missing_by_column,
        "duplicate_rows": duplicate_rows,
        "email_columns_checked": [str(c) for c in email_columns],
        "invalid_email_count": invalid_email_count,
        "validity_note": (
            "Validity checks currently cover email-like columns only."
            if email_columns else
            "No validity rules were applicable; validity defaults to 100 and is not evidence that all values are valid."
        ),
        "quality_score": score,
        "score_formula": "40% completeness + 30% uniqueness + 30% validity",
        "suggestions": suggestions
    }
