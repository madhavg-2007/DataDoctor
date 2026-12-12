from __future__ import annotations

from io import BytesIO
import json
import logging
import os

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field, ValidationError

from app.cleaning import create_cleaning_preview
from app.quality import profile_dataframe

logger = logging.getLogger(__name__)
app = FastAPI(title="DataDoctor Processing API", version="1.1.0")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))
SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}


class CleaningPreviewOptions(BaseModel):
    remove_duplicates: bool = False
    missing_strategy: str = "none"
    fill_value: str | float | int | None = None
    columns: list[str] | None = None
    preview_rows: int = Field(default=20, ge=1, le=100)


def read_dataframe(filename: str, raw: bytes) -> pd.DataFrame:
    extension = os.path.splitext(filename.lower())[1]
    if extension == ".csv":
        return pd.read_csv(BytesIO(raw))
    if extension == ".xlsx":
        return pd.read_excel(BytesIO(raw), engine="openpyxl")
    raise ValueError("Only CSV and XLSX files are supported.")


async def read_upload(file: UploadFile) -> tuple[str, bytes, pd.DataFrame]:
    filename = os.path.basename(file.filename or "upload")
    extension = os.path.splitext(filename.lower())[1]
    if extension not in SUPPORTED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only CSV and XLSX files are supported.")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB limit.")
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        df = read_dataframe(filename, raw)
        if len(df.columns) == 0:
            raise ValueError("File has no columns.")
        return filename, raw, df
    except HTTPException:
        raise
    except Exception as exc:
        logger.info("Rejected unreadable dataset", exc_info=exc)
        raise HTTPException(status_code=400, detail="Could not read the dataset. Check its format, encoding, and contents.") from exc


@app.get("/health")
def health():
    return {"status": "ok", "service": "python-processing"}


@app.post("/internal/analyze")
async def analyze(file: UploadFile = File(...)):
    filename, _, df = await read_upload(file)
    return {"filename": filename, "profile": profile_dataframe(df)}


@app.post("/internal/preview")
async def preview_cleaning(file: UploadFile = File(...), options: str = Form("{}")):
    filename, _, df = await read_upload(file)
    try:
        settings = CleaningPreviewOptions.model_validate_json(options)
        preview_df, summary = create_cleaning_preview(
            df,
            remove_duplicates=settings.remove_duplicates,
            missing_strategy=settings.missing_strategy,
            fill_value=settings.fill_value,
            columns=settings.columns,
        )
        records = json.loads(preview_df.head(settings.preview_rows).to_json(orient="records", date_format="iso"))
        return {
            "filename": filename,
            "summary": summary,
            "preview_columns": [str(c) for c in preview_df.columns],
            "preview_data": records,
            "preview_truncated": len(preview_df) > settings.preview_rows,
        }
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/internal/export")
async def export_cleaned(file: UploadFile = File(...), options: str = Form("{}"), output_format: str = Form("csv")):
    filename, _, df = await read_upload(file)
    try:
        settings = CleaningPreviewOptions.model_validate_json(options)
        cleaned, _ = create_cleaning_preview(
            df,
            remove_duplicates=settings.remove_duplicates,
            missing_strategy=settings.missing_strategy,
            fill_value=settings.fill_value,
            columns=settings.columns,
        )
        fmt = output_format.lower()
        if fmt == "csv":
            payload = cleaned.to_csv(index=False).encode("utf-8-sig")
            media_type = "text/csv; charset=utf-8"
            suffix = ".csv"
        elif fmt == "xlsx":
            buffer = BytesIO()
            cleaned.to_excel(buffer, index=False, engine="openpyxl")
            payload = buffer.getvalue()
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            suffix = ".xlsx"
        else:
            raise HTTPException(status_code=400, detail="Output format must be csv or xlsx.")
        stem = os.path.splitext(filename)[0][:120]
        return Response(
            content=payload,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{stem}-cleaned{suffix}"'},
        )
    except HTTPException:
        raise
    except (ValueError, ValidationError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
