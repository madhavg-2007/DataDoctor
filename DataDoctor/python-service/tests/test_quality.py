import pandas as pd
from app.quality import profile_dataframe

def test_profile_counts_missing_and_duplicates():
    df = pd.DataFrame({"name": ["A", "A", "B"], "email": ["a@x.com", "bad", None]})
    result = profile_dataframe(df)
    assert result["row_count"] == 3
    assert result["duplicate_rows"] == 1
    assert result["missing_cells"] == 1
    assert result["invalid_email_count"] == 1
    assert 0 <= result["quality_score"] <= 100
