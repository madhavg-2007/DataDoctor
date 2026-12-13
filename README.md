# DataDoctor — AI-Powered Data Quality & Cleaning Platform

DataDoctor is a full-stack data quality and non-destructive dataset cleaning platform built with React, Java Spring Boot, Python FastAPI, MySQL, Docker, and the Google Gemini API. It profiles CSV and Excel datasets, detects quality issues and anomalies, generates explainable AI cleaning recommendations, requires explicit user approval before applying any changes, and exports cleaned datasets alongside downloadable cleaning reports.

[![GitHub Repository](https://img.shields.io/badge/GitHub-madhavg--2007%2FDataDoctor-181717?logo=github)](https://github.com/madhavg-2007/DataDoctor)
[![Live Frontend](https://img.shields.io/badge/Live%20Demo-Render%20Frontend-1c4938)](https://datadoctor-frontend.onrender.com/)
[![Python Service](https://img.shields.io/badge/Processing%20API-Render%20FastAPI-009688)](https://datadoctor-hoyc.onrender.com/)

![React](https://img.shields.io/badge/React-18.3-61DAFB?logo=react&logoColor=black)
![Java](https://img.shields.io/badge/Java-17-ED8B00?logo=openjdk&logoColor=white)
![Spring Boot](https://img.shields.io/badge/Spring%20Boot-3.4.3-6DB33F?logo=springboot&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?logo=fastapi&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4-4479A1?logo=mysql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Google Gemini](https://img.shields.io/badge/Google%20Gemini-gemini--3.5--flash--lite-4285F4?logo=googlegemini&logoColor=white)

---

## Live Links

| Component | Link |
|---|---|
| **GitHub Repository** | https://github.com/madhavg-2007/DataDoctor |
| **Live Web Application (Frontend)** | https://datadoctor-frontend.onrender.com/ |
| **Spring Boot REST API** | https://datadoctor-java-api.onrender.com |
| **Python FastAPI Processing Service** | https://datadoctor-hoyc.onrender.com/ |

> **Note on Render Free Tier:** Services on Render free instances spin down after inactivity, so the first request after idle periods may take a short cold-start delay. Files written to `/tmp/datadoctor-storage` on Render free tier are ephemeral across restarts.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Deterministic Processing vs. AI Assistance](#deterministic-processing-vs-ai-assistance)
- [System Architecture](#system-architecture)
- [Project Folder Structure](#project-folder-structure)
- [Screenshots](#screenshots)
- [API Endpoints](#api-endpoints)
- [Environment Variables](#environment-variables)
- [Docker Deployment](#docker-deployment)
- [Local Setup & Installation](#local-setup--installation)
- [Testing](#testing)
- [Security & Privacy Safeguards](#security--privacy-safeguards)
- [Current Limitations](#current-limitations)

---

## Project Overview

DataDoctor separates user authentication, dataset ownership, and file persistence (Spring Boot + MySQL) from tabular profiling, deterministic data cleaning, and bounded AI analysis (FastAPI + Pandas + Google Gemini).

Every uploaded CSV or XLSX file is stored under a generated server-side UUID filename and never overwritten. Cleaning operations run against a copy of the preserved original bytes, allowing users to inspect proposals, approve or reject individual AI recommendations, compare original versus cleaned metrics, and export cleaned CSV/XLSX files or JSON cleaning reports.

---

## Key Features

- **Account Registration & Authentication**: BCrypt password hashing and stateless JWT bearer-token authentication (`POST /api/auth/register`, `POST /api/auth/login`).
- **CSV & Excel Upload**: Accepts `.csv` and `.xlsx` files up to `20 MB` (configurable via `MAX_UPLOAD_MB`), validating extensions and non-empty payloads.
- **Automated Data Profiling**: Calculates row/column counts, missing cell counts per column, exact duplicate row counts, and email-format validity checks.
- **Data Quality Score & Issue Detection**: Computes a weighted heuristic quality score (`40% completeness + 30% uniqueness + 30% validity`) alongside rule-based findings.
- **AI-Powered Recommendations**: Uses Google Gemini (`gemini-3.5-flash-lite` by default) to inspect column types and distributions and suggest prioritized cleaning actions with rationale and expected impact.
- **Anomaly Detection**: Surfaces IQR numeric outliers, leading/trailing whitespace padding, mixed casing variants, mixed numeric-in-text columns, and structural email formatting issues.
- **Approve / Reject Cleaning Recommendations**: Actionable AI suggestions start in a `Pending approval` state; users explicitly click **Approve** or **Reject** (non-mutating items remain `Review only`).
- **Ask AI About Dataset Quality**: Natural-language Q&A panel (`POST /api/datasets/{id}/ai/ask`, up to 500 characters) grounded in bounded dataset statistics and column profiles.
- **Non-Destructive Cleaning Preview**: Previews duplicate removal, whitespace trimming, and missing-value strategies (`none`, `drop_rows`, `mean`, `median`, `mode`, `constant`) up to 100 rows (default 20).
- **Original vs. Cleaned Comparison**: Displays before-and-after row counts, duplicates removed, missing values filled, whitespace trimmed, flagged email counts, and preview rows.
- **Export Cleaned Datasets & Reports**: Exports full cleaned datasets in **CSV** or **XLSX** format (`Approve & download cleaned file`) and downloads structured **JSON cleaning reports** (`Download cleaning report (.json)`).
- **Analysis & Export History**: Persists user-scoped dataset analysis history and repeatable export download history in MySQL (`app_users`, `datasets`, `dataset_exports`).

---

## Deterministic Processing vs. AI Assistance

DataDoctor strictly separates deterministic calculations from advisory AI output:

| Layer | Responsibility | Requires `GEMINI_API_KEY`? | Modifies Data? |
|---|---|---|---|
| **Deterministic Profiling** (`quality.py`) | Exact row/column counts, missingness, exact duplicates, regex email check, weighted score | No | Never |
| **Deterministic Cleaning** (`cleaning.py`) | Duplicate removal, whitespace trimming, missing-value imputation/row dropping, CSV/XLSX export | No | Only on explicit preview/export |
| **AI Quality Assistant** (`ai_context.py`, `ai_service.py`) | Column role insights, anomaly explanations, cleaning recommendations, natural-language Q&A | Yes | Never automatically — requires explicit user approval |

If `GEMINI_API_KEY` is omitted or the Gemini API is unavailable, deterministic profiling, manual cleaning, preview, and export continue working normally without fabricating AI results.

---

## System Architecture

```mermaid
flowchart LR
  U[Browser] --> F[React 18 + Vite / Nginx]
  F -->|HTTPS / JWT Bearer| J[Spring Boot 3.4 API]
  J -->|JPA / JDBC| M[(MySQL 8.4)]
  J -->|UUID File Storage| S[(Originals & Cleaned Storage)]
  J -->|Private Internal HTTP| P[FastAPI + Pandas]
  P -->|Bounded PII-Redacted JSON + x-goog-api-key| G[Google Gemini API]
  G --> P
  P --> J
```

The browser communicates only with the Spring Boot API. FastAPI (`port 8001`) is kept internal on the Docker network and is not published on a host port by default.

---

## Project Folder Structure

```text
DataDoctor_Final_Old/
├── frontend/                  # React 18 + Vite UI, API client, AI approval helpers & tests
│   ├── src/
│   │   ├── components/        # AiAssistantPanel.jsx
│   │   ├── aiHelpers.js       # Approval state & cleaning payload builders
│   │   ├── api.js             # Authenticated fetch wrappers
│   │   ├── App.jsx            # Main workspace, upload, comparison, history
│   │   └── styles.css
│   ├── tests/                 # Node built-in unit tests (aiHelpers.test.mjs)
│   ├── Dockerfile
│   └── nginx.conf
├── java-backend/              # Spring Boot 3.4 API, JWT security, JPA entities, storage
│   ├── src/main/java/com/datadoctor/
│   │   ├── config/            # Security, JWT, CORS, RestTemplate, exception handling
│   │   ├── dataset/           # DatasetController, entities, repositories, storage service
│   │   └── user/              # AuthController, User entity, UserRepository
│   ├── src/test/java/com/datadoctor/
│   └── pom.xml
├── python-service/            # FastAPI + Pandas profiling, cleaning, export & Gemini AI
│   ├── app/
│   │   ├── ai_context.py      # Bounded, PII-redacted dataset summarizer
│   │   ├── ai_service.py      # Gemini REST integration, schema validation, retries
│   │   ├── cleaning.py        # Non-destructive cleaning operations & column_actions
│   │   ├── quality.py         # Deterministic profiling & quality score
│   │   └── main.py            # FastAPI internal endpoints
│   ├── tests/                 # Pytest suite (test_ai.py, test_api.py, test_cleaning.py, test_quality.py)
│   ├── Dockerfile
│   └── requirements.txt
├── docs/                      # Architecture, quality score, security, and verification docs
├── screenshots/               # Dashboard screenshots for documentation
├── storage/                   # Runtime original & cleaned file storage (git-ignored)
├── docker-compose.yml         # Multi-container orchestration (mysql, python, java, frontend)
├── .env.example               # Environment variable template (placeholders only)
└── README.md
```

---

## Screenshots

![DataDoctor Dashboard](screenshots/datadoctor-dashboard.png)

> Add your deployed dashboard screenshot at `screenshots/datadoctor-dashboard.png` to display it above.

---

## API Endpoints

All `/api/datasets/**` and `/api/exports/**` endpoints require `Authorization: Bearer <jwt>` and verify dataset ownership against the authenticated user's email.

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/health` | Public | Java API health check |
| `POST` | `/api/auth/register` | Public | Create user account and issue JWT |
| `POST` | `/api/auth/login` | Public | Authenticate user and issue JWT |
| `POST` | `/api/datasets/analyze` | JWT | Upload CSV/XLSX, profile data, persist metadata |
| `GET` | `/api/datasets` | JWT | List datasets owned by the signed-in user |
| `POST` | `/api/datasets/{id}/preview` | JWT | Preview cleaning options & approved AI actions |
| `POST` | `/api/datasets/{id}/export` | JWT | Export cleaned CSV or XLSX and save export record |
| `GET` | `/api/datasets/{id}/exports` | JWT | List export history for an owned dataset |
| `GET` | `/api/exports/{exportId}/download` | JWT | Download a previously saved export |
| `POST` | `/api/datasets/{id}/ai/recommendations` | JWT | Generate AI column insights, anomalies & recommendations |
| `POST` | `/api/datasets/{id}/ai/ask` | JWT | Ask a natural-language question about dataset quality |

Internal FastAPI endpoints (`python-service`, private): `/health`, `/internal/analyze`, `/internal/preview`, `/internal/export`, `/internal/ai/analyze`, `/internal/ai/ask`.

---

## Environment Variables

Copy `.env.example` to `.env` before running Docker Compose. Never commit `.env` files or real credentials.

### Root / Docker Compose (`.env`)

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `MYSQL_ROOT_PASSWORD` | Yes | — | MySQL root password |
| `MYSQL_USER` | No | `datadoctor_user` | Application database username |
| `MYSQL_PASSWORD` | Yes | — | Application database password |
| `JWT_SECRET` | Yes | — | HMAC signing secret (minimum 32 UTF-8 bytes) |
| `JWT_EXPIRATION_MS` | No | `86400000` | JWT expiration time in milliseconds |
| `MAX_UPLOAD_MB` | No | `20` | Maximum dataset upload size in MB |
| `VITE_API_BASE_URL` | No | `http://localhost:8080/api` | Build-time API base URL for Vite frontend |
| `GEMINI_API_KEY` | Optional | *(empty)* | Google AI Studio API key for AI insights & Q&A |
| `GEMINI_MODEL` | No | `gemini-3.5-flash-lite` | Gemini model ID used by `python-service` |
| `AI_TIMEOUT_SECONDS` | No | `25` | HTTP timeout (2–60s) for Gemini API calls |
| `AI_SEND_SAMPLE_ROWS` | No | `true` | Send up to 5 PII-redacted sample rows (`false` for stats-only) |
| `MYSQL_HOST_PORT` | No | `3307` | Host port mapped to MySQL `3306` |
| `API_HOST_PORT` | No | `8080` | Host port mapped to Spring Boot `8080` |
| `FRONTEND_HOST_PORT` | No | `8081` | Host port mapped to Nginx `80` |
| `CORS_ALLOWED_ORIGINS` | No | Local + Render origins | Comma-separated allowed CORS origins for `/api/**` |

### Service-Specific Variables

- **`java-backend`** (`java-backend/.env.example`): `PORT`, `DB_URL`, `DB_USERNAME`, `DB_PASSWORD`, `PROCESSING_SERVICE_URL`, `APP_STORAGE_ROOT`, `JWT_SECRET`, `JWT_EXPIRATION_MS`, `CORS_ALLOWED_ORIGINS`.
- **`python-service`** (`python-service/.env.example`): `PORT`, `MAX_UPLOAD_MB`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_API_BASE_URL`, `AI_TIMEOUT_SECONDS`, `AI_SEND_SAMPLE_ROWS`.
- **`frontend`** (`frontend/.env.example`): `VITE_API_BASE_URL`.

---

## Docker Deployment

Prerequisites: Docker Desktop with Docker Compose v2+.

1. Create `.env` from `.env.example` and fill in strong passwords, a 32+ character `JWT_SECRET`, and optionally `GEMINI_API_KEY`:

```powershell
Copy-Item .env.example .env
```

2. Build and start all four services (`mysql`, `python-service`, `java-backend`, `frontend`):

```powershell
docker compose up -d --build
```

3. Verify service health:

```powershell
docker compose ps
docker compose logs -f java-backend python-service
```

- Web UI: **http://localhost:8081** (or `http://localhost:${FRONTEND_HOST_PORT}`)
- API Health: **http://localhost:8080/api/health** (or `http://localhost:${API_HOST_PORT}/api/health`)

4. Stop containers without deleting persisted MySQL or file storage volumes:

```powershell
docker compose down
```

> Do **not** run `docker compose down -v` unless you intentionally want to delete the database and uploaded file volumes.

---

## Local Setup & Installation

Prerequisites: **JDK 17+**, **Maven 3.9+**, **Python 3.12**, **Node.js 20+**, and **MySQL 8**.

### 1. MySQL Database

Create a database named `datadoctor` and an application user matching your `DB_USERNAME` and `DB_PASSWORD`. JPA (`spring.jpa.hibernate.ddl-auto=update`) creates/updates `app_users`, `datasets`, and `dataset_exports` on startup.

### 2. Python FastAPI Processing Service

```powershell
cd python-service
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
# Optional: enable Gemini AI features
$env:GEMINI_API_KEY="<your-gemini-api-key>"
$env:GEMINI_MODEL="gemini-3.5-flash-lite"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

### 3. Java Spring Boot Backend

```powershell
cd java-backend
$env:DB_URL="jdbc:mysql://127.0.0.1:3306/datadoctor?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC"
$env:DB_USERNAME="datadoctor_user"
$env:DB_PASSWORD="<your-db-password>"
$env:PROCESSING_SERVICE_URL="http://127.0.0.1:8001"
$env:JWT_SECRET="<random-secret-at-least-32-characters>"
mvn spring-boot:run
```

### 4. React + Vite Frontend

```powershell
cd frontend
npm ci
npm run dev
```

Open **http://localhost:5173** in your browser.

---

## Testing

Run the automated test suites directly from each service directory:

### Python Service (`pytest`)

```powershell
cd python-service
python -m pytest -v
```

Covers deterministic profiling, CSV/XLSX cleaning and export, PII redaction, large-dataset bounding, missing API key handling, invalid model (`404`) handling, transient `503` retries, malformed AI JSON rejection, recommendation sanitization, and natural-language Q&A validation.

### Java Backend (`mvn test`)

```powershell
cd java-backend
mvn test
```

Runs Spring Boot context initialization (H2 test profile), `DatasetStorageServiceTest` (path traversal and file lifecycle), and `DatasetAiControllerTest` (JWT enforcement, owner-scoped AI endpoints, cross-user `404` isolation, unavailable AI fallback, and `column_actions` forwarding).

### Frontend (`node --test` & `vite build`)

```powershell
cd frontend
npm ci
npm test
npm run build
```

---

## Security & Privacy Safeguards

- **Authentication & Ownership**: All dataset, preview, export, and AI endpoints require a valid JWT and enforce `datasetId` + owner email matching (`404` on cross-user access).
- **Secret Isolation**: `GEMINI_API_KEY` stays strictly in `python-service`, is sent via `x-goog-api-key` header (never URL query strings), and is never exposed to the browser or error responses.
- **PII Redaction & Payload Limits**: Raw datasets are never forwarded to Gemini. Python summarizes up to 40 columns (deep stats capped at 10,000 rows, max 5 sample rows) and redacts PII-like columns (`email`, `phone`, `ssn`, `password`, `name`, etc.) and regex-matched emails/long digit sequences.
- **No Arbitrary Execution**: AI responses are validated with `responseSchema` and Pydantic, and only allowlisted actions (`remove_duplicates`, `fill_missing`, `trim_whitespace`, `review_only`) against verified dataset columns are accepted.
- **Path Traversal Protection**: Stored files use generated UUID filenames and canonical path normalization inside `APP_STORAGE_ROOT`.

---

## Current Limitations

- Render free-tier deployments use ephemeral `/tmp/datadoctor-storage`, so uploaded originals and past export files may be lost on instance restart or redeployment (database metadata remains in external TiDB/MySQL). For durable cloud storage, configure external object storage (e.g., S3).
- Free-tier Gemini API requests are subject to upstream rate limits (RPM/TPM/RPD) and occasional transient `503` responses.
- No password reset, email verification, MFA, or admin console is implemented yet.
- Browser JWTs are stored in `localStorage`; an `HttpOnly`, `Secure`, `SameSite` cookie architecture is recommended before high-security production use.
