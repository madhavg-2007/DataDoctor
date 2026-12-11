from io import BytesIO
import os
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from app.quality import profile_dataframe

app = FastAPI(title="DataDoctor Processing API", version="1.0.0")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

@app.get("/health")
def health():
    return {"status": "ok", "service": "python-processing"}

@app.post("/internal/analyze")
async def analyze(file: UploadFile = File(...)):
    filename = file.filename or ""
    if not filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Starter version supports CSV files only.")
    raw = await file.read()
    if len(raw) > MAX_UPLOAD_MB * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {MAX_UPLOAD_MB} MB limit.")
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        df = pd.read_csv(BytesIO(raw))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {exc}") from exc
    if len(df.columns) == 0:
        raise HTTPException(status_code=400, detail="CSV has no columns.")
    return {"filename": filename, "profile": profile_dataframe(df)}
