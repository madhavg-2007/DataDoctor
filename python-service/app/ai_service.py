from __future__ import annotations

import json
import logging
import os
import time
from typing import Any, Literal

import httpx
import pandas as pd
from pydantic import BaseModel, Field, ValidationError

from app.ai_context import build_ai_dataset_context

logger = logging.getLogger(__name__)
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_AI_TIMEOUT_SECONDS = 25.0
MAX_QUESTION_LENGTH = 500


class _GeminiColumnInsight(BaseModel):
    column: str
    inferred_role: str = ""
    data_type: str = ""
    issues: list[str] = Field(default_factory=list)
    explanation: str = ""


class _GeminiAnomaly(BaseModel):
    title: str
    column: str = ""
    severity: Literal["low", "medium", "high"] = "medium"
    affected_count_estimate: str = ""
    explanation: str = ""


class _GeminiRecommendation(BaseModel):
    title: str
    category: str = "quality"
    action_type: Literal["remove_duplicates", "fill_missing", "trim_whitespace", "review_only"]
    missing_strategy: Literal["none", "drop_rows", "mean", "median", "mode", "constant"] = "none"
    fill_value: str = ""
    columns: list[str] = Field(default_factory=list)
    reason: str
    impact: str = ""
    confidence: Literal["high", "medium", "low"] = "medium"


class _GeminiAnalysisPayload(BaseModel):
    summary: str
    column_insights: list[_GeminiColumnInsight] = Field(default_factory=list)
    anomalies: list[_GeminiAnomaly] = Field(default_factory=list)
    recommendations: list[_GeminiRecommendation] = Field(default_factory=list)


class _GeminiAskPayload(BaseModel):
    answer: str
    referenced_columns: list[str] = Field(default_factory=list)
    suggested_followups: list[str] = Field(default_factory=list)


ANALYSIS_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "summary": {"type": "STRING"},
        "column_insights": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "column": {"type": "STRING"},
                    "inferred_role": {"type": "STRING"},
                    "data_type": {"type": "STRING"},
                    "issues": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "explanation": {"type": "STRING"},
                },
                "required": ["column", "inferred_role", "data_type", "issues", "explanation"],
            },
        },
        "anomalies": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "column": {"type": "STRING"},
                    "severity": {"type": "STRING", "enum": ["low", "medium", "high"]},
                    "affected_count_estimate": {"type": "STRING"},
                    "explanation": {"type": "STRING"},
                },
                "required": ["title", "column", "severity", "affected_count_estimate", "explanation"],
            },
        },
        "recommendations": {
            "type": "ARRAY",
            "items": {
                "type": "OBJECT",
                "properties": {
                    "title": {"type": "STRING"},
                    "category": {"type": "STRING"},
                    "action_type": {
                        "type": "STRING",
                        "enum": ["remove_duplicates", "fill_missing", "trim_whitespace", "review_only"],
                    },
                    "missing_strategy": {
                        "type": "STRING",
                        "enum": ["none", "drop_rows", "mean", "median", "mode", "constant"],
                    },
                    "fill_value": {"type": "STRING"},
                    "columns": {"type": "ARRAY", "items": {"type": "STRING"}},
                    "reason": {"type": "STRING"},
                    "impact": {"type": "STRING"},
                    "confidence": {"type": "STRING", "enum": ["high", "medium", "low"]},
                },
                "required": [
                    "title",
                    "category",
                    "action_type",
                    "missing_strategy",
                    "fill_value",
                    "columns",
                    "reason",
                    "impact",
                    "confidence",
                ],
            },
        },
    },
    "required": ["summary", "column_insights", "anomalies", "recommendations"],
}

ASK_RESPONSE_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "answer": {"type": "STRING"},
        "referenced_columns": {"type": "ARRAY", "items": {"type": "STRING"}},
        "suggested_followups": {"type": "ARRAY", "items": {"type": "STRING"}},
    },
    "required": ["answer", "referenced_columns", "suggested_followups"],
}


def _get_gemini_config() -> tuple[str, str, str, float]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    base_url = (
        os.getenv("GEMINI_API_BASE_URL", DEFAULT_GEMINI_BASE_URL).strip().rstrip("/")
        or DEFAULT_GEMINI_BASE_URL
    )
    raw_timeout = os.getenv("AI_TIMEOUT_SECONDS", str(DEFAULT_AI_TIMEOUT_SECONDS)).strip()
    try:
        timeout = max(2.0, min(60.0, float(raw_timeout)))
    except ValueError:
        timeout = DEFAULT_AI_TIMEOUT_SECONDS
    return api_key, model, base_url, timeout


def _unavailable_analysis(model: str, status: str, message: str) -> dict[str, Any]:
    return {
        "available": False,
        "provider": "gemini",
        "model": model,
        "status": status,
        "message": message,
        "summary": None,
        "column_insights": [],
        "anomalies": [],
        "recommendations": [],
        "privacy_note": "No data was sent to an external AI provider.",
    }


def _unavailable_ask(model: str, status: str, message: str) -> dict[str, Any]:
    return {
        "available": False,
        "provider": "gemini",
        "model": model,
        "status": status,
        "message": message,
        "answer": None,
        "referenced_columns": [],
        "suggested_followups": [],
    }


def _call_gemini_json(
    *,
    api_key: str,
    model: str,
    base_url: str,
    timeout: float,
    system_instruction: str,
    user_prompt: str,
    response_schema: dict[str, Any],
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    """
    Execute a Gemini generateContent request returning parsed JSON text.
    Returns (parsed_json, error_status, error_message).
    """
    endpoint = f"{base_url}/models/{model}:generateContent"
    payload = {
        "systemInstruction": {
            "parts": [{"text": system_instruction}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": user_prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }

    response = None
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            with httpx.Client(timeout=timeout) as client:
                response = client.post(
                    endpoint,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": api_key,
                    },
                    json=payload,
                )
        except httpx.TimeoutException:
            logger.warning("Gemini API request timed out after %.1fs", timeout)
            return None, "unavailable", "AI provider timed out. Deterministic analysis and manual cleaning remain available."
        except httpx.RequestError as exc:
            logger.warning("Gemini API connection failed: %s", type(exc).__name__)
            return None, "unavailable", "Could not reach the AI provider. Deterministic analysis and manual cleaning remain available."

        if response.status_code in (500, 502, 503, 504) and attempt < max_attempts:
            logger.warning("Gemini API returned transient HTTP %s; retrying (%s/%s)", response.status_code, attempt, max_attempts)
            time.sleep(float(attempt))
            continue
        break

    assert response is not None

    if response.status_code in (401, 403):
        logger.warning("Gemini API authentication failed with status %s", response.status_code)
        return None, "unavailable", "AI provider rejected credentials. Check GEMINI_API_KEY configuration."
    if response.status_code == 429:
        logger.warning("Gemini API rate limit reached (HTTP 429)")
        return None, "unavailable", "AI provider free-tier rate limit reached. Please retry shortly."
    if response.status_code == 404:
        logger.warning("Gemini API model '%s' returned HTTP 404", model)
        return None, "unavailable", f"AI model '{model}' was not found on the Gemini API (HTTP 404). Check GEMINI_MODEL."
    if response.status_code >= 400:
        logger.warning("Gemini API returned HTTP %s", response.status_code)
        return None, "unavailable", f"AI provider returned an unexpected error (HTTP {response.status_code})."

    try:
        envelope = response.json()
    except ValueError:
        return None, "invalid_response", "AI provider returned non-JSON HTTP content."

    candidates = envelope.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        return None, "invalid_response", "AI provider returned no analysis candidates."

    first = candidates[0] if isinstance(candidates[0], dict) else {}
    content = first.get("content") if isinstance(first.get("content"), dict) else {}
    parts = content.get("parts") if isinstance(content.get("parts"), list) else []
    text_chunks = [part.get("text", "") for part in parts if isinstance(part, dict) and isinstance(part.get("text"), str)]
    raw_text = "".join(text_chunks).strip()
    if not raw_text:
        return None, "invalid_response", "AI provider returned an empty response."

    try:
        parsed = json.loads(raw_text)
    except ValueError:
        return None, "invalid_response", "AI provider returned malformed structured output."

    if not isinstance(parsed, dict):
        return None, "invalid_response", "AI provider response must be a JSON object."

    return parsed, None, None


def _sanitize_recommendations(
    raw_recommendations: list[_GeminiRecommendation],
    df: pd.DataFrame,
) -> list[dict[str, Any]]:
    valid_col_set = {str(c) for c in df.columns}
    col_lookup = {str(c): c for c in df.columns}
    sanitized: list[dict[str, Any]] = []

    for rec in raw_recommendations:
        valid_cols = [c for c in rec.columns if c in valid_col_set]
        action_type = rec.action_type
        strategy = rec.missing_strategy
        fill_value: str | None = rec.fill_value.strip() if rec.fill_value else None
        applicable = True
        safety_note = ""

        if action_type == "remove_duplicates":
            valid_cols = []
            strategy = "none"
            fill_value = None
            if int(df.duplicated().sum()) == 0:
                continue

        elif action_type == "trim_whitespace":
            non_numeric_cols = [
                c for c in valid_cols
                if not pd.api.types.is_numeric_dtype(df[col_lookup[c]])
                and not pd.api.types.is_bool_dtype(df[col_lookup[c]])
            ]
            valid_cols = non_numeric_cols
            strategy = "none"
            fill_value = None
            if not valid_cols:
                continue

        elif action_type == "fill_missing":
            cols_with_missing = [
                c for c in valid_cols
                if int(df[col_lookup[c]].isna().sum()) > 0
            ]
            valid_cols = cols_with_missing
            if not valid_cols or strategy == "none":
                continue

            if strategy in ("mean", "median"):
                numeric_cols = [
                    c for c in valid_cols
                    if pd.api.types.is_numeric_dtype(df[col_lookup[c]])
                    and not pd.api.types.is_bool_dtype(df[col_lookup[c]])
                ]
                if not numeric_cols:
                    action_type = "review_only"
                    strategy = "none"
                    fill_value = None
                    applicable = False
                    safety_note = "Downgraded to manual review because mean/median requires numeric columns."
                else:
                    valid_cols = numeric_cols
                    fill_value = None
            elif strategy == "constant":
                if not fill_value:
                    action_type = "review_only"
                    strategy = "none"
                    fill_value = None
                    applicable = False
                    safety_note = "Downgraded to manual review because constant fill requires a fill value."
            else:
                fill_value = None

        else:  # review_only
            applicable = False
            strategy = "none"
            fill_value = None

        rec_id = f"rec-{len(sanitized) + 1}"
        proposed_operation: dict[str, Any] = {
            "action_type": action_type,
            "columns": valid_cols,
        }
        if action_type == "fill_missing":
            proposed_operation["missing_strategy"] = strategy
            if strategy == "constant" and fill_value is not None:
                proposed_operation["fill_value"] = fill_value

        impact_text = rec.impact.strip()
        if safety_note:
            impact_text = f"{impact_text} ({safety_note})".strip()

        sanitized.append(
            {
                "id": rec_id,
                "title": rec.title.strip(),
                "category": rec.category.strip() or "quality",
                "action_type": action_type,
                "applicable": applicable,
                "proposed_operation": proposed_operation,
                "reason": rec.reason.strip(),
                "impact": impact_text,
                "confidence": rec.confidence,
            }
        )

    return sanitized


def generate_ai_analysis(df: pd.DataFrame, filename: str) -> dict[str, Any]:
    api_key, model, base_url, timeout = _get_gemini_config()
    if not api_key:
        return _unavailable_analysis(
            model,
            "unconfigured",
            "AI assistant is not configured (GEMINI_API_KEY is missing). Deterministic profiling and manual cleaning remain available.",
        )

    context = build_ai_dataset_context(df, filename)
    system_instruction = (
        "You are DataDoctor AI, a cautious data quality analyst. "
        "Analyze ONLY the bounded dataset statistics, column profiles, and redacted samples provided. "
        "Never invent column names, counts, or values not supported by the provided JSON. "
        "Never output SQL, Python code, shell commands, or executable scripts. "
        "For recommendations, use only action_type in [remove_duplicates, fill_missing, trim_whitespace, review_only]. "
        "For fill_missing, use missing_strategy in [drop_rows, mean, median, mode, constant], "
        "only suggest mean/median for numeric columns, and always explain WHY each recommendation fits the data. "
        "Use review_only for invalid emails, numeric outliers, or ambiguous anomalies that should not be silently altered."
    )
    user_prompt = (
        "Inspect this dataset quality summary and return structured column insights, "
        "anomaly explanations, and prioritized cleaning recommendations:\n\n"
        + json.dumps(context, ensure_ascii=False)
    )

    parsed, err_status, err_message = _call_gemini_json(
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout=timeout,
        system_instruction=system_instruction,
        user_prompt=user_prompt,
        response_schema=ANALYSIS_RESPONSE_SCHEMA,
    )
    if err_status or parsed is None:
        return _unavailable_analysis(
            model,
            err_status or "unavailable",
            err_message or "AI analysis could not be completed.",
        )

    try:
        validated = _GeminiAnalysisPayload.model_validate(parsed)
    except ValidationError:
        return _unavailable_analysis(
            model,
            "invalid_response",
            "AI provider returned data that did not match the expected schema.",
        )

    valid_col_set = {str(c) for c in df.columns}
    column_insights = [
        {
            "column": item.column,
            "inferred_role": item.inferred_role,
            "data_type": item.data_type,
            "issues": item.issues,
            "explanation": item.explanation,
        }
        for item in validated.column_insights
        if item.column in valid_col_set
    ]
    anomalies = [
        {
            "title": item.title,
            "column": item.column if item.column in valid_col_set else "",
            "severity": item.severity,
            "affected_count_estimate": item.affected_count_estimate,
            "explanation": item.explanation,
        }
        for item in validated.anomalies
    ]
    recommendations = _sanitize_recommendations(validated.recommendations, df)

    return {
        "available": True,
        "provider": "gemini",
        "model": model,
        "status": "ok",
        "message": "AI recommendations require explicit user approval before preview or export.",
        "summary": validated.summary.strip(),
        "column_insights": column_insights,
        "anomalies": anomalies,
        "recommendations": recommendations,
        "context_metadata": {
            "columns_analyzed": context["columns_included"],
            "columns_omitted": context["columns_omitted"],
            "sampled_for_deep_stats": context["deep_stats_row_limit_applied"],
            "pii_redaction_applied": True,
        },
        "privacy_note": "Only bounded column statistics and PII-redacted samples were shared with Gemini.",
    }


def answer_dataset_question(df: pd.DataFrame, filename: str, question: str) -> dict[str, Any]:
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("Please enter a question about the dataset.")
    if len(cleaned_question) > MAX_QUESTION_LENGTH:
        raise ValueError(f"Question must be {MAX_QUESTION_LENGTH} characters or fewer.")

    api_key, model, base_url, timeout = _get_gemini_config()
    if not api_key:
        return _unavailable_ask(
            model,
            "unconfigured",
            "AI Q&A is unavailable because GEMINI_API_KEY is not configured.",
        )

    context = build_ai_dataset_context(df, filename)
    system_instruction = (
        "You are DataDoctor AI answering a user's natural-language question about their dataset's quality. "
        "Ground your answer strictly in the provided bounded dataset summary and PII-redacted sample metadata. "
        "If exact raw values are unavailable due to PII redaction or sampling limits, state that transparently. "
        "Never generate or suggest executable SQL, shell commands, or Python scripts to run against the server."
    )
    user_prompt = (
        f"USER QUESTION: {cleaned_question}\n\n"
        "DATASET SUMMARY:\n"
        + json.dumps(context, ensure_ascii=False)
    )

    parsed, err_status, err_message = _call_gemini_json(
        api_key=api_key,
        model=model,
        base_url=base_url,
        timeout=timeout,
        system_instruction=system_instruction,
        user_prompt=user_prompt,
        response_schema=ASK_RESPONSE_SCHEMA,
    )
    if err_status or parsed is None:
        return _unavailable_ask(
            model,
            err_status or "unavailable",
            err_message or "AI Q&A could not be completed.",
        )

    try:
        validated = _GeminiAskPayload.model_validate(parsed)
    except ValidationError:
        return _unavailable_ask(
            model,
            "invalid_response",
            "AI provider returned an invalid answer payload.",
        )

    if not validated.answer.strip():
        return _unavailable_ask(
            model,
            "invalid_response",
            "AI provider returned an empty answer.",
        )

    valid_col_set = {str(c) for c in df.columns}
    referenced_columns = [c for c in validated.referenced_columns if c in valid_col_set]

    return {
        "available": True,
        "provider": "gemini",
        "model": model,
        "status": "ok",
        "message": "Answer generated from bounded dataset statistics.",
        "answer": validated.answer.strip(),
        "referenced_columns": referenced_columns,
        "suggested_followups": [q.strip() for q in validated.suggested_followups if q.strip()][:3],
    }
