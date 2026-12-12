
import pandas as pd
import pytest

from app.cleaning import create_cleaning_preview


def test_original_dataframe_remains_unchanged():
    original = pd.DataFrame({
        "name": ["A", "A", "B"],
        "age": [20, 20, None],
    })
    backup = original.copy(deep=True)

    preview, summary = create_cleaning_preview(
        original,
        remove_duplicates=True,
        missing_strategy="constant",
        fill_value=0,
    )

    pd.testing.assert_frame_equal(original, backup)
    assert len(preview) == 2
    assert summary["original_preserved"] is True


def test_duplicate_rows_removed_only_when_requested():
    df = pd.DataFrame({
        "name": ["A", "A", "B"],
        "age": [20, 20, 30],
    })

    unchanged, _ = create_cleaning_preview(df)
    cleaned, summary = create_cleaning_preview(
        df,
        remove_duplicates=True,
    )

    assert len(unchanged) == 3
    assert len(cleaned) == 2
    assert summary["changes"]["duplicates_removed"] == 1


def test_constant_strategy_fills_missing_values():
    df = pd.DataFrame({
        "name": ["A", None, "C"],
    })

    preview, summary = create_cleaning_preview(
        df,
        missing_strategy="constant",
        fill_value="Unknown",
    )

    assert preview["name"].tolist() == ["A", "Unknown", "C"]
    assert summary["changes"]["missing_values_filled"] == 1


def test_mean_strategy_requires_numeric_column():
    df = pd.DataFrame({
        "city": ["Delhi", None, "Pune"],
    })

    with pytest.raises(ValueError, match="numeric column"):
        create_cleaning_preview(
            df,
            missing_strategy="mean",
        )


def test_drop_rows_removes_only_rows_missing_selected_columns():
    df = pd.DataFrame({
        "name": ["A", "B", "C"],
        "city": ["Delhi", None, "Pune"],
    })

    preview, summary = create_cleaning_preview(
        df,
        missing_strategy="drop_rows",
        columns=["city"],
    )

    assert len(preview) == 2
    assert summary["changes"]["rows_removed_for_missing_values"] == 1


def test_invalid_emails_are_flagged_not_deleted():
    df = pd.DataFrame({
        "email": ["valid@example.com", "invalid-email", None],
    })

    preview, summary = create_cleaning_preview(df)

    assert len(preview) == 3
    assert summary["changes"]["invalid_emails_flagged"] == 1
    assert summary["invalid_emails_modified"] is False


def test_invalid_strategy_is_rejected():
    df = pd.DataFrame({"age": [20, None]})

    with pytest.raises(ValueError, match="Unsupported"):
        create_cleaning_preview(
            df,
            missing_strategy="random",
        )


def test_unknown_column_is_rejected():
    df = pd.DataFrame({"age": [20, None]})

    with pytest.raises(ValueError, match="Unknown column"):
        create_cleaning_preview(
            df,
            missing_strategy="mean",
            columns=["salary"],
        )
