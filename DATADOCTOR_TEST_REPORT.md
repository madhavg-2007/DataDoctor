# DataDoctor — Automated & End-to-End Test Report

**Project:** `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old`
**Verification Date:** 2026-12-13

---

## 1. Automated Unit & Integration Test Suites

### Python Processing & AI Service (`python-service`)
- **Command:** `C:\java project data doctor\.venv-1\Scripts\python.exe -m pytest -v "C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old\python-service"`
- **Result:** **34 passed, 0 failed**
- **Coverage:**
  - Deterministic CSV & XLSX upload, profiling, quality scoring, cleaning preview, duplicate removal, missing-value strategies (`drop_rows`, `mean`, `median`, `mode`, `constant`), invalid email flagging, original-upload preservation, and XLSX export round-trips (`test_api.py`, `test_cleaning.py`, `test_quality.py`).
  - PII redaction & bounding for wide/large datasets, missing `GEMINI_API_KEY` graceful degradation, timeout handling without leaking keys, invalid JSON handling, HTTP `404` invalid model handling, HTTP `503` transient retry recovery, recommendation schema sanitization, `gemini-3.5-flash-lite` default model check, Q&A validation, whitespace trimming, and approved `column_actions` (`test_ai.py`). *(Gemini HTTP transport mocked via `httpx.Client.post` in unit tests.)*

### Java Spring Boot API (`java-backend`)
- **Command:** `C:\apache-maven-3.10.3\bin\mvn.cmd -f "C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old\java-backend\pom.xml" test`
- **Result:** **16 passed, 0 failed**
- **Coverage:**
  - Spring context loading with H2 test profile (`DataDoctorApplicationTests`: 1 test).
  - Storage path validation, traversal blocking, and CSV/XLSX read/write/delete (`DatasetStorageServiceTest`: 10 tests).
  - JWT auth enforcement (`401`), owner-scoped AI recommendations & Q&A, cross-user access denial (`404`), unreachable Python service graceful fallback, question validation (`400`), and forwarding of approved `column_actions` on `/preview` and `/export` (`DatasetAiControllerTest`: 5 tests using H2 and `MockRestServiceServer`).

### React Frontend (`frontend`)
- **Commands:**
  - `npm --prefix "C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old\frontend" test` (`node --test tests/*.test.mjs`) — **3 passed, 0 failed**
  - `npm --prefix "C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old\frontend" run build` (`vite build`) — **Succeeded** (30 modules transformed into `dist/`)

---

## 2. Live Docker End-to-End Verification (`datadoctor_final_old`)

Deployed stack: `datadoctor_final_old` (`localhost:8083` frontend, `localhost:8082` Java API, `localhost:3308` MySQL 8.4, internal `python-service:8001`).

### Python Container Health, Env & Live Gemini Connectivity Check
- **Health Command:** `docker exec datadoctor_final_old-python-service-1 python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8001/health').read().decode())"`
- **Observed Output:** `{"status":"ok","service":"python-processing","ai_configured":true,"ai_model":"gemini-3.5-flash-lite"}`
- **Live Container Gemini Check:** Verified inside `datadoctor_final_old-python-service-1` (`GEMINI_API_KEY_SET: True`, `GEMINI_MODEL: 'gemini-3.5-flash-lite'`, key value never printed). After recovering automatically from two transient upstream HTTP `503` responses, both calls succeeded:
  - `ANALYZE_CHECK`: `available: True`, `status: 'ok'`, `provider: 'gemini'`, `model: 'gemini-3.5-flash-lite'`, `recommendations: 3`, `anomalies: 3`, `column_insights: 3`
  - `ASK_CHECK`: `available: True`, `status: 'ok'`, `provider: 'gemini'`, `model: 'gemini-3.5-flash-lite'`, `answer_length: 256`, `referenced_columns: ['age', 'email', 'name']`

### Live API & Gemini E2E Suite (`e2e_verify.py`)
- **Result:** **17 passed, 0 failed**
  1. `[PASS]` Frontend load (`http://localhost:8083`, HTTP 200)
  2. `[PASS]` Java API health (`http://localhost:8082/api/health`, `{"service": "java-api", "status": "ok"}`)
  3. `[PASS]` CORS preflight (`Origin: http://localhost:8083` -> HTTP 200)
  4. `[PASS]` Auth guard (`GET /api/datasets` without JWT -> HTTP 401)
  5. `[PASS]` Register User A (HTTP 201)
  6. `[PASS]` Register User B (HTTP 201)
  7. `[PASS]` Login User A (HTTP 200)
  8. `[PASS]` Reject invalid `.txt` upload (HTTP 400)
  9. `[PASS]` CSV upload & profiling (`datasetId=3`, 4 rows, 1 duplicate, 2 missing cells, 1 invalid email, score `80.0`)
  10. `[PASS]` XLSX upload & profiling (`datasetId=4`, 3 rows)
  11. `[PASS]` **Live Gemini AI recommendations**: `available=True`, `model=gemini-3.5-flash-lite`, `recs=4`, `anomalies=3`, `insights=4`
  12. `[PASS]` **Live Gemini AI Q&A**: `available=True`, 340-char grounded answer referencing `['age', 'city', 'email']`
  13. `[PASS]` Cleaning preview with approved `column_actions` (`duplicates_removed=1`, `missing_values_filled=2`, `whitespace_trimmed=4`, `invalid_emails_flagged=1`)
  14. `[PASS]` CSV export (HTTP 200, 123 bytes)
  15. `[PASS]` XLSX export (HTTP 200, 5061 bytes, 3 cleaned rows verified via `pandas.read_excel`)
  16. `[PASS]` Export history & re-download (2 exports persisted, download HTTP 200)
  17. `[PASS]` Cross-user ownership isolation (User B hidden from list, `404` on User A's `/preview`, `/ai/recommendations`, `/ai/ask`, `/exports/{id}/download`)

### MySQL Persistence & Integrity Check
- **Verified Tables:** `app_users`, `datasets`, `dataset_exports`
- **Verified Constraints & Indexes:** `fk_datasets_user`, `fk_dataset_exports_dataset`, `idx_datasets_user_created`, `idx_dataset_exports_dataset_created`
- **Verified Row Counts & Integrity:** `users_count=4`, `datasets_count=4`, `exports_count=4`, `orphan_datasets=0`, `orphan_exports=0`

### Browser UI E2E Check (`http://localhost:8083`)
- **Verified (Passed):**
  - Application load (`http://localhost:8083`, HTTP 200)
  - User registration & dashboard load (`UI Tester`, `Step 01`, `Recent analyses`, `Export History`)
  - CSV upload (`sample-data.csv`) & deterministic analysis display (`ANALYSIS COMPLETE · #5`, Quality score `86 / 100`, `Rows: 5`, `Columns: 4`, `Missing cells: 1`, `Duplicate rows: 1`, `Deterministic Rules` findings, `Recent analyses` updated, `AI Quality Assistant` loading state rendered).
- **Incomplete in Browser UI (Tool Blocker):**
  - Steps 4–7 in the interactive browser (rendering final Gemini AI cards, clicking Approve/Preview/Download buttons in DOM) were interrupted by an external host server restart (`2026-12-13T10:28:42Z`) that reset the browser tab and left the post-restart browser tool unable to inspect DOM/HUD text or upload files. All underlying endpoints and client payload helpers were verified by `e2e_verify.py` (17/17) and `npm test` (3/3).
