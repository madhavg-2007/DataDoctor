# DataDoctor — AI-Assisted Data Quality & Cleaning Platform

DataDoctor is a full-stack workspace for analyzing CSV and Excel datasets, reviewing data-quality findings, previewing proposed cleaning operations, and exporting a cleaned copy. The original upload is preserved and is never overwritten.

## Current capabilities

- Account registration and login using BCrypt password hashing and signed JWTs.
- User-scoped dataset history; dataset preview/export endpoints verify ownership.
- CSV and XLSX upload (20 MB default limit).
- Profiling for row/column counts, missing cells, exact duplicate rows, and basic email-like validity.
- Weighted quality score (40% completeness, 30% uniqueness, 30% validity).
- Non-destructive cleaning preview: optionally remove exact duplicate rows and handle missing values with none, drop rows, mean, median, mode, or a constant.
- Invalid email-like values are flagged, not silently rewritten or removed.
- Explicit **Approve & download** action exports a cleaned CSV or XLSX copy.
- MySQL-backed history and Docker Compose setup for all four services.
- **AI-Assisted Quality Assistant (Gemini API, optional)**:
  - Understands dataset column types, distributions, and quality issues.
  - Generates prioritized cleaning recommendations with plain-English explanations and impact notes.
  - Explains detected anomalies and suspicious values.
  - Supports natural-language Q&A about dataset quality.
  - Enforces **explicit user approval** before any AI recommendation is included in preview or export.
  - Gracefully degrades when `GEMINI_API_KEY` is unconfigured or the AI provider is unavailable (never fabricates AI results).

> The deterministic validity check is a basic email-pattern check on columns whose names contain `email`; it is not proof that an address exists. The score is a heuristic quality indicator, not a compliance certification. AI features require external provider configuration (`GEMINI_API_KEY`) and are strictly advisory.

## Deterministic vs. AI-Assisted Features

DataDoctor intentionally separates deterministic processing from generative AI advice:

| Layer | Behavior | Requires AI Key? | Modifies Data Automatically? |
|---|---|---|---|
| **Deterministic Profiling** (`quality.py`) | Exact row/column counts, missing cell counts, duplicate row count, regex email checks, weighted quality score, rule-based notices | No | No |
| **Deterministic Cleaning & Export** (`cleaning.py`) | Duplicate removal, missing-value strategies (`drop_rows`, `mean`, `median`, `mode`, `constant`), whitespace trimming, CSV/XLSX export | No | Only on explicit preview/export |
| **AI Quality Assistant** (`ai_context.py`, `ai_service.py`) | Schema & column role understanding, anomaly explanations, cleaning recommendations with rationale, natural-language Q&A via Gemini API | Yes (`GEMINI_API_KEY`) | Never — requires explicit **Approve** click + preview/export |

## Architecture

```mermaid
flowchart LR
  U[Browser] --> F[React + Vite / Nginx]
  F -->|JWT| J[Spring Boot API]
  J --> M[(MySQL)]
  J -->|private internal HTTP| P[FastAPI + Pandas]
  P -->|optional bounded PII-redacted JSON| G[Gemini API]
  G --> P
  P --> J
  J --> S[(Original file storage)]
```

The browser talks only to Spring Boot. Keep the Python processing service private; do not publish port 8001 in production.

## Project layout

```text
DataDoctor_Final/
├── frontend/          # React + Vite
├── java-backend/      # Spring Boot, JWT, MySQL, file ownership
├── python-service/    # FastAPI, Pandas, cleaning and export
├── docs/
├── storage/           # Local uploaded originals; do not commit
├── docker-compose.yml
└── .env.example
```

## Option A — Run everything with Docker (recommended)

Prerequisites: Docker Desktop with Docker Compose enabled.

PowerShell, from the project root:

```powershell
Copy-Item .env.example .env
notepad .env
```

Replace all password/secret placeholders with strong random values. `JWT_SECRET` must be at least 32 characters. Then run:

```powershell
docker compose up --build -d
```

Open **http://localhost:8081**. The API health endpoint is **http://localhost:8080/api/health**.

To inspect services:

```powershell
docker compose ps
docker compose logs -f java-backend python-service
```

To stop services without deleting the MySQL volume:

```powershell
docker compose down
```

Do not run `docker compose down -v` unless you intentionally want to delete the persisted database volume.

## Option B — Run services locally on Windows

Prerequisites: JDK 17+, Maven 3.9+, Python 3.12, Node.js 20+, and MySQL 8.

1. Create a MySQL database and application user, then configure `java-backend/.env.example` values in your terminal environment. Do not commit real `.env` files.
2. Python service, terminal 1 (set `GEMINI_API_KEY` optionally to enable AI features):

```powershell
cd python-service
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
# Optional: enable Gemini AI assistant
$env:GEMINI_API_KEY="YOUR_GOOGLE_AI_STUDIO_API_KEY"
$env:GEMINI_MODEL="gemini-3.5-flash-lite"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

3. Java API, terminal 2 (set actual local credentials before starting):

```powershell
cd java-backend
$env:DB_URL="jdbc:mysql://127.0.0.1:3306/datadoctor?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC"
$env:DB_USERNAME="datadoctor_user"
$env:DB_PASSWORD="YOUR_LOCAL_DB_PASSWORD"
$env:PROCESSING_SERVICE_URL="http://127.0.0.1:8001"
$env:JWT_SECRET="YOUR_RANDOM_SECRET_AT_LEAST_32_CHARACTERS_LONG"
mvn spring-boot:run
```

4. Frontend, terminal 3:

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL shown in the terminal, normally **http://localhost:5173**.

## Main API endpoints

| Method | Endpoint | Authentication | Purpose |
|---|---|---|---|
| GET | `/api/health` | No | Java API health |
| POST | `/api/auth/register` | No | Register |
| POST | `/api/auth/login` | No | Login and receive JWT |
| POST | `/api/datasets/analyze` | JWT | Upload and profile CSV/XLSX |
| GET | `/api/datasets` | JWT | List only the signed-in user's datasets |
| POST | `/api/datasets/{id}/preview` | JWT | Preview cleaning for an owned dataset |
| POST | `/api/datasets/{id}/export` | JWT | Export cleaned CSV/XLSX for an owned dataset |
| POST | `/api/datasets/{id}/ai/recommendations` | JWT | Generate AI insights & recommendations for an owned dataset |
| POST | `/api/datasets/{id}/ai/ask` | JWT | Ask a natural-language quality question about an owned dataset |

The Python service exposes `/health`, `/internal/analyze`, `/internal/preview`, `/internal/export`, `/internal/ai/analyze`, and `/internal/ai/ask`. These are internal processing endpoints and should not be exposed publicly.

## AI Configuration & Environment Variables

AI features run in `python-service` using Google's Gemini API (`v1beta` `generateContent`, default free-tier model `gemini-3.5-flash-lite`) via `httpx` and `x-goog-api-key` header authentication.

| Variable | Service | Required | Default | Description |
|---|---|---|---|---|
| `GEMINI_API_KEY` | `python-service` | Optional (required for AI) | *(empty)* | Google AI Studio API key. If unset, deterministic profiling & cleaning continue normally and the AI panel reports unconfigured status. |
| `GEMINI_MODEL` | `python-service` | Optional | `gemini-3.5-flash-lite` | Gemini model ID used for recommendations and Q&A. |
| `GEMINI_API_BASE_URL` | `python-service` | Optional | `https://generativelanguage.googleapis.com/v1beta` | Base URL for Gemini REST API. |
| `AI_TIMEOUT_SECONDS` | `python-service` | Optional | `25` | HTTP timeout (2–60s) for Gemini API calls. |
| `AI_SEND_SAMPLE_ROWS` | `python-service` | Optional | `true` | Sends up to 5 PII-redacted sample rows alongside column statistics. Set `false` to send schema & aggregate statistics only. |

## AI Privacy & Security Safeguards

- **Ownership & Authorization**: All AI endpoints enforce JWT authentication and dataset ownership (`datasetId` + authenticated user email).
- **PII Redaction & Bounding**: Raw datasets are never uploaded to Gemini. Python computes bounded statistics (capped at 40 columns, deep string/outlier scan capped at 10,000 rows, max 5 sample rows) and redacts PII-sensitive columns (`email`, `phone`, `ssn`, `password`, `name`, etc.) as well as email/long-digit patterns.
- **No Arbitrary Execution**: AI outputs are validated against a strict JSON schema (`responseSchema` + Pydantic) and allowlisted operations (`remove_duplicates`, `fill_missing`, `trim_whitespace`, `review_only`). Unknown columns or incompatible numeric strategies (e.g. `mean` on text) are stripped or downgraded to `review_only`. AI output can never execute SQL, shell commands, or Python code.
- **Secret Protection**: `GEMINI_API_KEY` stays exclusively on `python-service`, is passed via request header (`x-goog-api-key`) rather than URL query parameters, and is never returned to the browser.

## Cleaning behavior

- Duplicate removal uses exact row equality.
- `drop_rows` removes rows with missing values in the selected columns (all columns by default).
- Mean/median require numeric columns; mode uses the first most-frequent value; constant requires a supplied value.
- Preview returns at most 100 rows (default 20); export applies the same options to all rows.
- A preview is not persisted as a new dataset record. Export re-applies the same selected options to the preserved original bytes.

## Security and operational notes

- Passwords are BCrypt-hashed; APIs other than health and auth require a valid JWT.
- Dataset lookup for preview/export is constrained by both dataset ID and authenticated user's email.
- Original files use generated server-side names and are stored outside the public frontend directory.
- Configure a unique JWT secret and strong database credentials. Use HTTPS, a managed secret store, backups, rate limiting, and restricted CORS origins before public deployment.
- Browser JWT storage currently uses `localStorage`; protect the UI against XSS and consider an HttpOnly, Secure, SameSite cookie architecture before a high-security production launch.
- File parsing is limited by configured size and format. Treat uploaded workbooks as untrusted input and keep dependencies patched.

## Tests

Python service:

```powershell
cd python-service
python -m pytest -v
```

Frontend tests and production build:

```powershell
cd frontend
npm ci
npm test
npm run build
```

Java backend:

```powershell
cd java-backend
mvn test
```

Run the end-to-end checks in `docs/VERIFICATION_STATUS.md` on the target machine before claiming deployment readiness.

## Current limitations

- AI features require a configured `GEMINI_API_KEY`; free-tier Gemini quotas (RPM/TPM/RPD) apply, and on the Gemini free tier prompts/statistics sent to Google AI Studio may be subject to Google's free-tier data usage terms (set `AI_SEND_SAMPLE_ROWS=false` or omit `GEMINI_API_KEY` for sensitive workloads).
- No password reset, email verification, MFA, or admin/role console.
- No durable cleaning-job/audit record yet; export is repeatable from the original and submitted options.
- Quality scoring is intentionally simple and should be calibrated for each dataset domain.
- Docker setup is a local/demo deployment baseline, not a complete production deployment (no TLS termination, reverse proxy hardening, automated backups, monitoring, or secret manager).
- Java integration tests currently need to be expanded to cover authenticated upload/preview/export and cross-user access denial.

## License

Add a license file before distributing this project publicly.

## Render Deployment (Free Tier)

DataDoctor is deployed on Render using the following services:

- React + Vite frontend: https://datadoctor-frontend.onrender.com
- Spring Boot API: https://datadoctor-java-api.onrender.com
- Python FastAPI processing service: https://datadoctor-hoyc.onrender.com
- MySQL database: External TiDB Cloud Starter instance.

### File Storage Configuration

The Java backend supports configurable file storage through:

`APP_STORAGE_ROOT`

For the current Render deployment, this is configured as:

`/tmp/datadoctor-storage`

This directory is temporary and is not backed by persistent storage.

**Important free-tier limitations:**

- Render free services may spin down after inactivity.
- Temporary files may be lost when an instance restarts or a new deployment occurs.
- Original uploaded datasets and generated exports stored in `/tmp` are not guaranteed to survive restarts or redeployments.
- Database records may remain in the external MySQL database even if their associated files have been lost.
- Previously generated download links may therefore stop working after a restart.

### Production Storage Recommendation

For durable file storage, configure an external object storage provider such as Amazon S3, Cloudinary, or another compatible storage service.

Until persistent storage is implemented, users should download and retain their original datasets and cleaned exports locally.

