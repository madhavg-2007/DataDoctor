
from __future__ import annotations

from typing import Any

import pandas as pd


SUPPORTED_MISSING_STRATEGIES = {
    "none",
    "drop_rows",
    "mean",
    "median",
    "mode",
    "constant",
}


def create_cleaning_preview(
    df: pd.DataFrame,
    *,
    remove_duplicates: bool = False,
    missing_strategy: str = "none",
    fill_value: Any = None,
    columns: list[str] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Create a cleaning preview without modifying the original DataFrame.

    Invalid email-like values are reported but never automatically deleted
    or modified.
    """

    if missing_strategy not in SUPPORTED_MISSING_STRATEGIES:
        raise ValueError(
            f"Unsupported missing-value strategy: {missing_strategy}"
        )

    if missing_strategy == "constant" and fill_value is None:
        raise ValueError("A fill_value is required for constant strategy.")

    original_rows = len(df)
    preview = df.copy(deep=True)

    selected_columns = (
        list(preview.columns)
        if columns is None
        else columns
    )

    unknown_columns = [
        column for column in selected_columns
        if column not in preview.columns
    ]

    if unknown_columns:
        raise ValueError(
            f"Unknown column(s): {', '.join(map(str, unknown_columns))}"
        )

    changes = {
        "duplicates_removed": 0,
        "missing_values_filled": 0,
        "rows_removed_for_missing_values": 0,
        "invalid_emails_flagged": 0,
        "columns_processed": [],
    }

    # Remove duplicate rows only when explicitly requested.
    if remove_duplicates:
        before = len(preview)
        preview = preview.drop_duplicates().copy()
        changes["duplicates_removed"] = before - len(preview)

    # Apply the explicitly selected missing-value strategy.
    if missing_strategy != "none":

        if missing_strategy == "drop_rows":
            before = len(preview)
            preview = preview.dropna(subset=selected_columns).copy()
            changes["rows_removed_for_missing_values"] = (
                before - len(preview)
            )

        else:
            for column in selected_columns:
                missing_count = int(preview[column].isna().sum())

                if missing_count == 0:
                    continue

                if missing_strategy == "mean":
                    if not pd.api.types.is_numeric_dtype(preview[column]):
                        raise ValueError(
                            f"Mean strategy requires numeric column: {column}"
                        )
                    value = preview[column].mean()

                elif missing_strategy == "median":
                    if not pd.api.types.is_numeric_dtype(preview[column]):
                        raise ValueError(
                            f"Median strategy requires numeric column: {column}"
                        )
                    value = preview[column].median()

                elif missing_strategy == "mode":
                    modes = preview[column].mode(dropna=True)
                    if modes.empty:
                        continue
                    value = modes.iloc[0]

                else:  # constant
                    value = fill_value

                if pd.isna(value):
                    continue

                preview[column] = preview[column].fillna(value)
                changes["missing_values_filled"] += missing_count
                changes["columns_processed"].append(str(column))

    # Flag invalid email-like values. Never delete or rewrite them.
    email_columns = [
        column for column in preview.columns
        if "email" in str(column).lower()
    ]

    invalid_email_count = 0

    for column in email_columns:
        values = preview[column].dropna().astype(str).str.strip()
        valid = values.str.match(
            r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
        )
        invalid_email_count += int((~valid).sum())

    changes["invalid_emails_flagged"] = invalid_email_count

    summary = {
        "original_row_count": original_rows,
        "preview_row_count": len(preview),
        "original_column_count": len(df.columns),
        "preview_column_count": len(preview.columns),
        "missing_strategy": missing_strategy,
        "remove_duplicates": remove_duplicates,
        "changes": changes,
        "original_preserved": True,
        "invalid_emails_modified": False,
    }

    return preview, summary
