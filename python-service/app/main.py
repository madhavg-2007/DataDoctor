
from io import BytesIO
import os
import logging
import json

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field

from app.quality import profile_dataframe
from app.cleaning import create_cleaning_preview


logger = logging.getLogger(__name__)

app = FastAPI(
    title="DataDoctor Processing API",
    version="1.0.0"
)

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))


class CleaningPreviewOptions(BaseModel):
    remove_duplicates: bool = False
    missing_strategy: str = "none"
    fill_value: str | float | int | None = None
    columns: list[str] | None = None
    preview_rows: int = Field(default=20, ge=1, le=100)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "python-processing"
    }


@app.post("/internal/analyze")
async def analyze(file: UploadFile = File(...)):
    filename = file.filename or ""

    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Starter version supports CSV files only."
        )

    raw = await file.read()

    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {MAX_UPLOAD_MB} MB limit."
        )

    if not raw:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    try:
        df = pd.read_csv(BytesIO(raw))

        if len(df.columns) == 0:
            raise HTTPException(
                status_code=400,
                detail="CSV has no columns."
            )

    except HTTPException:
        raise
    except Exception as exc:
        logger.info("Rejected unreadable CSV upload", exc_info=exc)
        raise HTTPException(
            status_code=400,
            detail="Could not read CSV. Check the file encoding and delimiter."
        ) from exc

    return {
        "filename": filename,
        "profile": profile_dataframe(df)
    }


@app.post("/internal/preview")
async def preview_cleaning(
    file: UploadFile = File(...),
    options: str = Form("{}"),
):
    filename = file.filename or ""

    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Only CSV files are supported."
        )

    raw = await file.read()

    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds {MAX_UPLOAD_MB} MB limit."
        )

    if not raw:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is empty."
        )

    try:
        df = pd.read_csv(BytesIO(raw))

        if len(df.columns) == 0:
            raise ValueError("CSV has no columns.")

        settings = CleaningPreviewOptions.model_validate_json(options)

        preview_df, summary = create_cleaning_preview(
            df,
            remove_duplicates=settings.remove_duplicates,
            missing_strategy=settings.missing_strategy,
            fill_value=settings.fill_value,
            columns=settings.columns,
        )

        preview_records = json.loads(
            preview_df.head(settings.preview_rows).to_json(
                orient="records",
                date_format="iso"
            )
        )

        return {
            "filename": filename,
            "summary": summary,
            "preview_columns": [str(c) for c in preview_df.columns],
            "preview_data": preview_records,
            "preview_truncated": len(preview_df) > settings.preview_rows,
        }

    except HTTPException:
        raise
    except Exception as exc:
        logger.info("Cleaning preview rejected", exc_info=exc)
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        ) from exc
