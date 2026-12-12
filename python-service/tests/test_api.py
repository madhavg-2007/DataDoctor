
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_rejects_non_csv_upload():
    response = client.post(
        "/internal/analyze",
        files={"file": ("notes.txt", b"hello", "text/plain")}
    )
    assert response.status_code == 400


def test_rejects_empty_upload():
    response = client.post(
        "/internal/analyze",
        files={"file": ("empty.csv", b"", "text/csv")}
    )
    assert response.status_code == 400


def test_profiles_valid_csv():
    response = client.post(
        "/internal/analyze",
        files={
            "file": (
                "sample.csv",
                b"name,email\nAda,ada@example.com\n",
                "text/csv"
            )
        }
    )
    assert response.status_code == 200
    assert response.json()["profile"]["row_count"] == 1


def test_cleaning_preview_removes_duplicates_when_requested():
    csv_data = b"name,age\nAda,25\nAda,25\nBob,30\n"

    response = client.post(
        "/internal/preview",
        files={"file": ("sample.csv", csv_data, "text/csv")},
        data={
            "options": '{"remove_duplicates": true}'
        }
    )

    assert response.status_code == 200
    result = response.json()

    assert result["summary"]["changes"]["duplicates_removed"] == 1
    assert result["summary"]["original_row_count"] == 3
    assert result["summary"]["preview_row_count"] == 2


def test_cleaning_preview_fills_missing_values():
    csv_data = b"name,age\nAda,25\nBob,\n"

    response = client.post(
        "/internal/preview",
        files={"file": ("sample.csv", csv_data, "text/csv")},
        data={
            "options": '{"missing_strategy": "constant", "fill_value": "Unknown", "columns": ["age"]}'
        }
    )

    assert response.status_code == 200
    result = response.json()

    assert result["summary"]["changes"]["missing_values_filled"] == 1
    assert result["preview_data"][1]["age"] == "Unknown"


def test_cleaning_preview_does_not_modify_original_upload():
    csv_data = b"name,age\nAda,25\nAda,25\nBob,\n"

    response = client.post(
        "/internal/preview",
        files={"file": ("sample.csv", csv_data, "text/csv")},
        data={
            "options": '{"remove_duplicates": true, "missing_strategy": "constant", "fill_value": "Unknown"}'
        }
    )

    assert response.status_code == 200

    # Original upload bytes remain unchanged.
    assert csv_data == b"name,age\nAda,25\nAda,25\nBob,\n"

    result = response.json()
    assert result["summary"]["original_preserved"] is True


def test_cleaning_preview_rejects_invalid_options():
    csv_data = b"name,age\nAda,25\n"

    response = client.post(
        "/internal/preview",
        files={"file": ("sample.csv", csv_data, "text/csv")},
        data={
            "options": '{"missing_strategy": "invalid"}'
        }
    )

    assert response.status_code == 400


def test_cleaning_preview_rejects_non_csv():
    response = client.post(
        "/internal/preview",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"options": "{}"}
    )

    assert response.status_code == 400


def test_xlsx_analysis_and_export_round_trip():
    import pandas as pd
    from io import BytesIO

    source = BytesIO()
    pd.DataFrame({"name": ["Ada", "Ada", "Bob"], "age": [25, 25, None]}).to_excel(source, index=False)
    payload = source.getvalue()

    analyzed = client.post(
        "/internal/analyze",
        files={"file": ("sample.xlsx", payload, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert analyzed.status_code == 200
    assert analyzed.json()["profile"]["row_count"] == 3

    exported = client.post(
        "/internal/export",
        files={"file": ("sample.xlsx", payload, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"options": '{"remove_duplicates": true}', "output_format": "xlsx"},
    )
    assert exported.status_code == 200
    cleaned = pd.read_excel(BytesIO(exported.content))
    assert len(cleaned) == 2


def test_xlsx_cleaning_preview_returns_table_data():
    import pandas as pd
    from io import BytesIO

    source = BytesIO()
    pd.DataFrame({"name": ["Ada", "Ada"], "age": [25, 25]}).to_excel(source, index=False)
    response = client.post(
        "/internal/preview",
        files={"file": ("sample.xlsx", source.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        data={"options": '{"remove_duplicates": true}'},
    )
    assert response.status_code == 200
    assert response.json()["summary"]["preview_row_count"] == 1
