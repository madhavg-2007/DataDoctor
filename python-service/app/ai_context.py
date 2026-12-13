from __future__ import annotations

import os
import re
from typing import Any

import pandas as pd

from app.quality import profile_dataframe

MAX_CONTEXT_COLUMNS = 40
MAX_SAMPLE_ROWS = 5
MAX_VALUE_LENGTH = 40
DEEP_STATS_ROW_LIMIT = 10_000

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
EMAIL_LIKE_IN_TEXT = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
LONG_DIGITS_PATTERN = re.compile(r"\b\d{9,}\b")

PII_COLUMN_TOKENS = (
    "email",
    "mail",
    "phone",
    "mobile",
    "tel",
    "ssn",
    "passport",
    "password",
    "passwd",
    "secret",
    "token",
    "api_key",
    "address",
    "street",
    "zip",
    "postal",
    "credit",
    "card",
    "cvv",
    "iban",
    "bank",
    "account",
    "aadhaar",
    "pan",
    "dob",
    "birth",
    "salary",
    "income",
    "full_name",
    "first_name",
    "last_name",
    "username",
)


def is_pii_sensitive_column(column_name: str) -> bool:
    normalized = re.sub(r"[^a-z0-9]+", "_", str(column_name).lower()).strip("_")
    if normalized == "name":
        return True
    return any(token in normalized for token in PII_COLUMN_TOKENS)


def _redact_text_value(value: Any, pii_column: bool) -> str | None:
    if value is None or pd.isna(value):
        return None
    if pii_column:
        return "[REDACTED]"
    text = str(value)
    if EMAIL_LIKE_IN_TEXT.search(text):
        return "[REDACTED_EMAIL]"
    if LONG_DIGITS_PATTERN.search(text):
        return "[REDACTED_ID]"
    if len(text) > MAX_VALUE_LENGTH:
        return text[: MAX_VALUE_LENGTH - 3] + "..."
    return text


def _infer_semantic_type(series: pd.Series, col_name: str) -> str:
    if "email" in str(col_name).lower():
        return "email_like"
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_integer_dtype(series):
        return "numeric_integer"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric_float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"

    non_null = series.dropna()
    if non_null.empty:
        return "empty_or_unknown"

    sample_str = non_null.head(200).astype(str).str.strip()
    numeric_parsed = pd.to_numeric(sample_str, errors="coerce")
    if len(sample_str) > 0 and numeric_parsed.notna().mean() >= 0.8:
        return "mixed_numeric_text"

    try:
        date_parsed = pd.to_datetime(sample_str, errors="coerce", format="mixed")
        if len(sample_str) > 0 and date_parsed.notna().mean() >= 0.8:
            return "datetime_string"
    except Exception:
        pass

    unique_ratio = non_null.nunique(dropna=True) / max(len(non_null), 1)
    if unique_ratio <= 0.5 or non_null.nunique(dropna=True) <= 25:
        return "categorical"
    return "text"


def _summarize_column(df: pd.DataFrame, stats_df: pd.DataFrame, col: Any) -> dict[str, Any]:
    col_name = str(col)
    series = df[col]
    stats_series = stats_df[col]
    total_rows = len(df)
    missing_count = int(series.isna().sum())
    non_null_count = total_rows - missing_count
    pii_sensitive = is_pii_sensitive_column(col_name)
    inferred_type = _infer_semantic_type(stats_series, col_name)

    info: dict[str, Any] = {
        "name": col_name,
        "pandas_dtype": str(series.dtype),
        "inferred_type": inferred_type,
        "pii_redacted": pii_sensitive,
        "missing_count": missing_count,
        "missing_percent": round((missing_count / total_rows) * 100, 2) if total_rows else 0.0,
        "non_null_count": non_null_count,
        "unique_count": int(stats_series.dropna().nunique()),
    }

    non_null_stats = stats_series.dropna()
    if non_null_stats.empty:
        return info

    if pd.api.types.is_numeric_dtype(stats_series) and not pd.api.types.is_bool_dtype(stats_series):
        numeric_vals = non_null_stats.astype(float)
        q1 = float(numeric_vals.quantile(0.25))
        median = float(numeric_vals.median())
        q3 = float(numeric_vals.quantile(0.75))
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr
        outliers = numeric_vals[(numeric_vals < lower_bound) | (numeric_vals > upper_bound)]

        numeric_summary: dict[str, Any] = {
            "min": round(float(numeric_vals.min()), 4),
            "max": round(float(numeric_vals.max()), 4),
            "mean": round(float(numeric_vals.mean()), 4),
            "median": round(median, 4),
            "std": round(float(numeric_vals.std(ddof=0)), 4) if len(numeric_vals) > 1 else 0.0,
            "q1": round(q1, 4),
            "q3": round(q3, 4),
            "iqr_outlier_count": int(len(outliers)),
            "zero_count": int((numeric_vals == 0).sum()),
            "negative_count": int((numeric_vals < 0).sum()),
        }
        if not pii_sensitive and len(outliers) > 0:
            numeric_summary["sample_outliers"] = [
                round(float(v), 4) for v in outliers.head(3).tolist()
            ]
        info["numeric_stats"] = numeric_summary
        return info

    # String / categorical diagnostics
    str_values = [str(v) for v in non_null_stats.tolist() if not pd.isna(v)]
    whitespace_padded = sum(1 for v in str_values if v != v.strip())
    empty_strings = sum(1 for v in str_values if v.strip() == "")

    case_map: dict[str, set[str]] = {}
    for v in str_values:
        stripped = v.strip()
        if stripped:
            case_map.setdefault(stripped.lower(), set()).add(stripped)
    case_variant_groups = sum(1 for variants in case_map.values() if len(variants) > 1)

    numeric_like_count = 0
    if not pd.api.types.is_numeric_dtype(stats_series):
        parsed_nums = pd.to_numeric(pd.Series(str_values).str.strip(), errors="coerce")
        numeric_like_count = int(parsed_nums.notna().sum())

    text_stats: dict[str, Any] = {
        "whitespace_padded_count": whitespace_padded,
        "empty_or_blank_string_count": empty_strings,
        "case_variant_groups": case_variant_groups,
        "numeric_like_values_in_text": numeric_like_count if 0 < numeric_like_count < len(str_values) else 0,
    }

    if "email" in col_name.lower():
        invalid_reasons = {
            "missing_at_symbol": 0,
            "missing_domain_dot": 0,
            "contains_whitespace": 0,
            "other_format_issue": 0,
        }
        valid_count = 0
        for raw in str_values:
            candidate = raw.strip()
            if EMAIL_PATTERN.match(candidate):
                valid_count += 1
            elif " " in raw or "\t" in raw or "\n" in raw:
                invalid_reasons["contains_whitespace"] += 1
            elif "@" not in candidate:
                invalid_reasons["missing_at_symbol"] += 1
            elif "." not in candidate.split("@", 1)[-1]:
                invalid_reasons["missing_domain_dot"] += 1
            else:
                invalid_reasons["other_format_issue"] += 1
        text_stats["email_valid_count"] = valid_count
        text_stats["email_invalid_breakdown"] = {
            k: v for k, v in invalid_reasons.items() if v > 0
        }
    elif not pii_sensitive:
        value_counts = non_null_stats.astype(str).value_counts().head(5)
        text_stats["top_values"] = [
            {"value": _redact_text_value(val, False), "count": int(cnt)}
            for val, cnt in value_counts.items()
        ]

    info["text_stats"] = text_stats
    return info


def build_ai_dataset_context(df: pd.DataFrame, filename: str) -> dict[str, Any]:
    """
    Build a bounded, PII-redacted dataset summary for AI analysis.
    Never exposes raw sensitive columns or unbounded dataset contents.
    """
    profile = profile_dataframe(df)
    total_rows = len(df)
    stats_df = df.head(DEEP_STATS_ROW_LIMIT) if total_rows > DEEP_STATS_ROW_LIMIT else df

    columns_list = list(df.columns)
    selected_columns = columns_list[:MAX_CONTEXT_COLUMNS]
    column_summaries = [
        _summarize_column(df, stats_df, col)
        for col in selected_columns
    ]

    send_samples = os.getenv("AI_SEND_SAMPLE_ROWS", "true").strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }

    redacted_sample_rows: list[dict[str, Any]] = []
    if send_samples and total_rows > 0:
        for _, row in df.head(MAX_SAMPLE_ROWS).iterrows():
            redacted_row: dict[str, Any] = {}
            for col in selected_columns:
                col_name = str(col)
                pii_col = is_pii_sensitive_column(col_name)
                val = row[col]
                if pd.isna(val):
                    redacted_row[col_name] = None
                elif isinstance(val, (int, float, bool)) and not pii_col:
                    redacted_row[col_name] = val
                else:
                    redacted_row[col_name] = _redact_text_value(val, pii_col)
            redacted_sample_rows.append(redacted_row)

    return {
        "filename": filename,
        "row_count": profile["row_count"],
        "column_count": profile["column_count"],
        "columns_included": len(selected_columns),
        "columns_omitted": max(0, len(columns_list) - len(selected_columns)),
        "deep_stats_row_limit_applied": total_rows > DEEP_STATS_ROW_LIMIT,
        "deep_stats_rows_inspected": len(stats_df),
        "quality_score": profile["quality_score"],
        "score_formula": profile["score_formula"],
        "missing_cells": profile["missing_cells"],
        "duplicate_rows": profile["duplicate_rows"],
        "invalid_email_count": profile["invalid_email_count"],
        "deterministic_findings": profile["suggestions"],
        "columns": column_summaries,
        "redacted_sample_rows": redacted_sample_rows,
    }
