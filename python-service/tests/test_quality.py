import pandas as pd
from app.quality import profile_dataframe


def test_profile_counts_missing_duplicates_and_invalid_emails():
    df = pd.DataFrame({
        "name": ["A", "A", "B"],
        "email": ["a@example.com", "a@example.com", "bad"],
    })
    result = profile_dataframe(df)
    assert result["row_count"] == 3
    assert result["column_count"] == 2
    assert result["duplicate_rows"] == 1
    assert result["missing_cells"] == 0
    assert result["invalid_email_count"] == 1
    assert 0 <= result["quality_score"] <= 100


def test_profile_counts_missing_values():
    df = pd.DataFrame({"name": ["A", None], "city": ["Delhi", "Pune"]})
    result = profile_dataframe(df)
    assert result["missing_cells"] == 1
    assert result["missing_by_column"] == {"name": 1}
    assert "No validity rules" in result["validity_note"]


def test_empty_dataframe_has_safe_score():
    result = profile_dataframe(pd.DataFrame())
    assert result["row_count"] == 0
    assert result["column_count"] == 0
    assert result["quality_score"] == 100.0
