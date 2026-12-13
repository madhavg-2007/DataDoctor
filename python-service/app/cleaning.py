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

SUPPORTED_COLUMN_ACTION_TYPES = {
    "remove_duplicates",
    "fill_missing",
    "trim_whitespace",
}


def _trim_series_whitespace(series: pd.Series) -> tuple[pd.Series, int]:
    """Strip leading/trailing whitespace on string cells without altering nulls."""
    if (
        pd.api.types.is_numeric_dtype(series)
        or pd.api.types.is_bool_dtype(series)
        or pd.api.types.is_datetime64_any_dtype(series)
    ):
        return series, 0

    changed = 0
    values = []
    for val in series.tolist():
        if isinstance(val, str):
            stripped = val.strip()
            if stripped != val:
                changed += 1
            values.append(stripped)
        else:
            values.append(val)

    return pd.Series(values, index=series.index, dtype=series.dtype), changed


def _apply_missing_strategy(
    preview: pd.DataFrame,
    selected_columns: list[str],
    missing_strategy: str,
    fill_value: Any,
    changes: dict[str, Any],
) -> pd.DataFrame:
    if missing_strategy == "none":
        return preview

    if missing_strategy == "drop_rows":
        before = len(preview)
        preview = preview.dropna(subset=selected_columns).copy()
        changes["rows_removed_for_missing_values"] += before - len(preview)
        return preview

    for column in selected_columns:
        missing_count = int(preview[column].isna().sum())
        if missing_count == 0:
            continue

        if missing_strategy == "mean":
            if not pd.api.types.is_numeric_dtype(preview[column]):
                raise ValueError(f"Mean strategy requires numeric column: {column}")
            value = preview[column].mean()
        elif missing_strategy == "median":
            if not pd.api.types.is_numeric_dtype(preview[column]):
                raise ValueError(f"Median strategy requires numeric column: {column}")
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
        col_name = str(column)
        if col_name not in changes["columns_processed"]:
            changes["columns_processed"].append(col_name)

    return preview


def _validate_columns(columns: list[str] | None, available: pd.Index) -> list[str]:
    selected = list(available) if columns is None else columns
    unknown = [column for column in selected if column not in available]
    if unknown:
        raise ValueError(f"Unknown column(s): {', '.join(map(str, unknown))}")
    return selected


def create_cleaning_preview(
    df: pd.DataFrame,
    *,
    remove_duplicates: bool = False,
    missing_strategy: str = "none",
    fill_value: Any = None,
    columns: list[str] | None = None,
    trim_whitespace: bool = False,
    column_actions: list[dict[str, Any]] | None = None,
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

    selected_columns = _validate_columns(columns, preview.columns)

    normalized_actions: list[dict[str, Any]] = []
    if column_actions:
        for raw_action in column_actions:
            action_type = str(raw_action.get("action_type", "")).strip()
            if action_type not in SUPPORTED_COLUMN_ACTION_TYPES:
                raise ValueError(f"Unsupported cleaning action: {action_type}")
            action_cols = raw_action.get("columns")
            validated_cols = (
                _validate_columns(action_cols, preview.columns)
                if action_cols is not None
                else list(preview.columns)
            )
            action_strategy = str(raw_action.get("missing_strategy", "none"))
            action_fill = raw_action.get("fill_value")
            if action_type == "fill_missing":
                if action_strategy not in SUPPORTED_MISSING_STRATEGIES:
                    raise ValueError(
                        f"Unsupported missing-value strategy: {action_strategy}"
                    )
                if action_strategy == "constant" and action_fill is None:
                    raise ValueError(
                        "A fill_value is required for constant strategy."
                    )
            normalized_actions.append(
                {
                    "action_type": action_type,
                    "columns": validated_cols,
                    "missing_strategy": action_strategy,
                    "fill_value": action_fill,
                }
            )

    changes: dict[str, Any] = {
        "duplicates_removed": 0,
        "missing_values_filled": 0,
        "rows_removed_for_missing_values": 0,
        "whitespace_trimmed": 0,
        "invalid_emails_flagged": 0,
        "columns_processed": [],
    }

    # 1. Trim whitespace first when explicitly requested (top-level or approved action).
    trim_cols: list[str] = []
    if trim_whitespace:
        trim_cols.extend(selected_columns)
    for action in normalized_actions:
        if action["action_type"] == "trim_whitespace":
            for col in action["columns"]:
                if col not in trim_cols:
                    trim_cols.append(col)

    for col in trim_cols:
        cleaned_series, trimmed_count = _trim_series_whitespace(preview[col])
        if trimmed_count > 0:
            preview[col] = cleaned_series
            changes["whitespace_trimmed"] += trimmed_count
            col_name = str(col)
            if col_name not in changes["columns_processed"]:
                changes["columns_processed"].append(col_name)

    # 2. Remove duplicate rows only when explicitly requested.
    should_remove_duplicates = remove_duplicates or any(
        action["action_type"] == "remove_duplicates"
        for action in normalized_actions
    )
    if should_remove_duplicates:
        before = len(preview)
        preview = preview.drop_duplicates().copy()
        changes["duplicates_removed"] = before - len(preview)

    # 3. Apply approved per-column missing-value actions first.
    for action in normalized_actions:
        if action["action_type"] == "fill_missing":
            preview = _apply_missing_strategy(
                preview,
                action["columns"],
                action["missing_strategy"],
                action["fill_value"],
                changes,
            )

    # 4. Apply the top-level missing-value strategy.
    preview = _apply_missing_strategy(
        preview,
        selected_columns,
        missing_strategy,
        fill_value,
        changes,
    )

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
        "remove_duplicates": should_remove_duplicates,
        "trim_whitespace": bool(trim_cols),
        "approved_actions_count": len(normalized_actions),
        "changes": changes,
        "original_preserved": True,
        "invalid_emails_modified": False,
    }

    return preview, summary
