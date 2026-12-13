import json

import httpx
import pandas as pd
from fastapi.testclient import TestClient

from app.ai_context import build_ai_dataset_context
from app.cleaning import create_cleaning_preview
from app.main import app

client = TestClient(app)


class _DummyResponse:
    def __init__(self, status_code: int, payload: dict | None = None, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self._text = text

    def json(self):
        if self._payload is None:
            raise ValueError("Invalid JSON")
        return self._payload


def test_ai_context_redacts_pii_and_bounds_large_datasets():
    rows = 120
    data = {f"col_{i}": list(range(rows)) for i in range(50)}
    data["email"] = [f"user{i}@secretcorp.com" if i % 10 else "not-an-email" for i in range(rows)]
    data["phone"] = [f"98765432{i:02d}" for i in range(rows)]
    data["name"] = [f"Person {i}" for i in range(rows)]
    df = pd.DataFrame(data)

    ctx = build_ai_dataset_context(df, "wide_sensitive.csv")

    assert ctx["columns_included"] == 40
    assert ctx["columns_omitted"] == 13
    assert len(ctx["redacted_sample_rows"]) == 5

    serialized = json.dumps(ctx)
    assert "user1@secretcorp.com" not in serialized
    assert "9876543201" not in serialized
    assert "Person 1" not in serialized


def test_ai_analyze_gracefully_handles_missing_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    csv_data = b"name,email,age\nAda,ada@example.com,25\nBob,bad-email,\n"
    response = client.post(
        "/internal/ai/analyze",
        files={"file": ("sample.csv", csv_data, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["status"] == "unconfigured"
    assert body["recommendations"] == []
    assert body["anomalies"] == []
    assert body["column_insights"] == []
    assert body["summary"] is None


def test_ai_ask_gracefully_handles_missing_api_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    csv_data = b"name,age\nAda,25\nBob,\n"
    response = client.post(
        "/internal/ai/ask",
        files={"file": ("sample.csv", csv_data, "text/csv")},
        data={"question": "Which column has missing values?"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["status"] == "unconfigured"
    assert body["answer"] is None


def test_ai_analyze_handles_provider_timeout_without_leaking_key(monkeypatch):
    secret_key = "test-secret-gemini-key-xyz"
    monkeypatch.setenv("GEMINI_API_KEY", secret_key)
    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            raise httpx.TimeoutException("Request timed out")
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", mock_post)

    csv_data = b"city,age\nDelhi,25\n"
    response = client.post(
        "/internal/ai/analyze",
        files={"file": ("sample.csv", csv_data, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["status"] == "unavailable"
    assert secret_key not in json.dumps(body)


def test_ai_analyze_handles_invalid_json_from_provider(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            return _DummyResponse(
                200,
                {
                    "candidates": [
                        {"content": {"parts": [{"text": "{not valid json"}]}}
                    ]
                },
            )
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", mock_post)

    csv_data = b"city,age\nDelhi,25\n"
    response = client.post(
        "/internal/ai/analyze",
        files={"file": ("sample.csv", csv_data, "text/csv")},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["status"] == "invalid_response"
    assert body["recommendations"] == []


def test_ai_analyze_validates_and_sanitizes_recommendations(monkeypatch):
    secret_key = "test-key-header-only"
    monkeypatch.setenv("GEMINI_API_KEY", secret_key)
    captured = {}

    gemini_payload = {
        "summary": "Dataset has duplicate rows, missing age values, and trailing whitespace in city.",
        "column_insights": [
            {
                "column": "age",
                "inferred_role": "metric",
                "data_type": "numeric",
                "issues": ["1 missing value"],
                "explanation": "Age is numeric with one missing entry.",
            },
            {
                "column": "hallucinated_col",
                "inferred_role": "unknown",
                "data_type": "text",
                "issues": [],
                "explanation": "Should be filtered out.",
            },
        ],
        "anomalies": [
            {
                "title": "Trailing whitespace",
                "column": "city",
                "severity": "low",
                "affected_count_estimate": "1 row",
                "explanation": "Leading/trailing spaces can split identical city categories.",
            }
        ],
        "recommendations": [
            {
                "title": "Fill missing age with median",
                "category": "missing_values",
                "action_type": "fill_missing",
                "missing_strategy": "median",
                "fill_value": "",
                "columns": ["age", "nonexistent_col"],
                "reason": "Median preserves distribution without skewing.",
                "impact": "Fills 1 missing numeric value.",
                "confidence": "high",
            },
            {
                "title": "Invalid mean on string column",
                "category": "missing_values",
                "action_type": "fill_missing",
                "missing_strategy": "mean",
                "fill_value": "",
                "columns": ["city"],
                "reason": "Should be downgraded safely.",
                "impact": "Cannot compute mean of text.",
                "confidence": "low",
            },
            {
                "title": "Trim city whitespace",
                "category": "formatting",
                "action_type": "trim_whitespace",
                "missing_strategy": "none",
                "fill_value": "",
                "columns": ["city"],
                "reason": "Removes extra spaces.",
                "impact": "Normalizes city labels.",
                "confidence": "high",
            },
        ],
    }

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            captured["url"] = str(url)
            captured["headers"] = kwargs.get("headers", {})
            return _DummyResponse(
                200,
                {"candidates": [{"content": {"parts": [{"text": json.dumps(gemini_payload)}]}}]},
            )
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", mock_post)

    csv_data = b"city,age\n Delhi ,25\n,30\nMumbai,\n"
    response = client.post(
        "/internal/ai/analyze",
        files={"file": ("sample.csv", csv_data, "text/csv")},
    )

    assert response.status_code == 200
    assert secret_key not in captured["url"]
    assert captured["headers"].get("x-goog-api-key") == secret_key

    body = response.json()
    assert body["available"] is True
    assert len(body["column_insights"]) == 1
    assert body["column_insights"][0]["column"] == "age"

    recs = body["recommendations"]
    assert len(recs) == 3
    assert recs[0]["applicable"] is True
    assert recs[0]["proposed_operation"]["columns"] == ["age"]
    # Non-numeric column with mean strategy must be safely downgraded to review_only
    assert recs[1]["applicable"] is False
    assert recs[1]["action_type"] == "review_only"
    assert recs[2]["applicable"] is True
    assert recs[2]["action_type"] == "trim_whitespace"


def test_ai_ask_returns_grounded_answer_and_rejects_blank_question(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    blank_resp = client.post(
        "/internal/ai/ask",
        files={"file": ("sample.csv", b"city,age\nDelhi,25\n", "text/csv")},
        data={"question": "   "},
    )
    assert blank_resp.status_code == 400

    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            return _DummyResponse(
                200,
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": json.dumps(
                                            {
                                                "answer": "Column age has 1 missing value out of 2 rows.",
                                                "referenced_columns": ["age", "fake_col"],
                                                "suggested_followups": ["Should I use median or mean?"],
                                            }
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                },
            )
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", mock_post)

    ok_resp = client.post(
        "/internal/ai/ask",
        files={"file": ("sample.csv", b"city,age\nDelhi,25\nMumbai,\n", "text/csv")},
        data={"question": "Where are missing values?"},
    )
    assert ok_resp.status_code == 200
    body = ok_resp.json()
    assert body["available"] is True
    assert "age" in body["answer"]
    assert body["referenced_columns"] == ["age"]


def test_approved_column_actions_preview_and_export():
    csv_data = b"name,city,age\n Ada , Delhi ,20\n Ada , Delhi ,20\nBob,,30\n"
    options = {
        "remove_duplicates": False,
        "missing_strategy": "none",
        "column_actions": [
            {"action_type": "trim_whitespace", "columns": ["name", "city"]},
            {"action_type": "remove_duplicates", "columns": []},
            {"action_type": "fill_missing", "missing_strategy": "constant", "fill_value": "Unknown", "columns": ["city"]},
        ],
    }

    preview_resp = client.post(
        "/internal/preview",
        files={"file": ("sample.csv", csv_data, "text/csv")},
        data={"options": json.dumps(options)},
    )
    assert preview_resp.status_code == 200
    preview = preview_resp.json()
    assert preview["summary"]["changes"]["whitespace_trimmed"] == 4
    assert preview["summary"]["changes"]["duplicates_removed"] == 1
    assert preview["summary"]["changes"]["missing_values_filled"] == 1
    assert preview["preview_data"][0]["city"] == "Delhi"
    assert preview["preview_data"][1]["city"] == "Unknown"


def test_trim_whitespace_preserves_nulls():
    df = pd.DataFrame({"city": [" Delhi ", None, "Mumbai"]})
    cleaned, summary = create_cleaning_preview(df, trim_whitespace=True)
    assert cleaned["city"].iloc[0] == "Delhi"
    assert pd.isna(cleaned["city"].iloc[1])
    assert summary["changes"]["whitespace_trimmed"] == 1


def test_default_model_is_gemini_35_flash_lite(monkeypatch):
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json()["ai_model"] == "gemini-3.5-flash-lite"
    assert health_resp.json()["ai_configured"] is False

    analyze_resp = client.post(
        "/internal/ai/analyze",
        files={"file": ("sample.csv", b"city,age\nDelhi,25\n", "text/csv")},
    )
    assert analyze_resp.status_code == 200
    assert analyze_resp.json()["model"] == "gemini-3.5-flash-lite"


def test_ai_analyze_handles_invalid_model_404(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "nonexistent-model")
    orig_post = httpx.Client.post

    def mock_post(self, url, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            return _DummyResponse(404, {"error": {"message": "Model not found"}})
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", mock_post)

    response = client.post(
        "/internal/ai/analyze",
        files={"file": ("sample.csv", b"city,age\nDelhi,25\n", "text/csv")},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["status"] == "unavailable"
    assert "404" in body["message"]
    assert "nonexistent-model" in body["message"]


def test_ai_ask_retries_transient_503_and_succeeds(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    orig_post = httpx.Client.post
    calls = {"count": 0}

    def mock_post(self, url, **kwargs):
        if "generativelanguage.googleapis.com" in str(url):
            calls["count"] += 1
            if calls["count"] == 1:
                return _DummyResponse(503, {"error": {"message": "Temporary overload"}})
            return _DummyResponse(
                200,
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {
                                        "text": json.dumps(
                                            {
                                                "answer": "Column age has 1 missing value.",
                                                "referenced_columns": ["age"],
                                                "suggested_followups": [],
                                            }
                                        )
                                    }
                                ]
                            }
                        }
                    ]
                },
            )
        return orig_post(self, url, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", mock_post)

    response = client.post(
        "/internal/ai/ask",
        files={"file": ("sample.csv", b"city,age\nDelhi,\n", "text/csv")},
        data={"question": "Any missing values?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert calls["count"] == 2
    assert body["available"] is True
    assert "age" in body["answer"]
