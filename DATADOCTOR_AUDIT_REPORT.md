# DataDoctor — Complete Project & Infrastructure Audit Report

**Project Audited:** `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old`
**Audit Date:** 2026-12-13

---

## 1. Existing Docker Stack Identification

Inspection of running containers via `docker ps` and `docker inspect` confirmed that the four pre-existing containers belong to a **different Compose project**:

| Container | Image | Compose Project | Source Directory | Host Ports | Volumes |
|---|---|---|---|---|---|
| `datadoctor-mysql` | `mysql:8.4` | `datadoctor_final` | `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final\DataDoctor_Final` | `3307->3306` | `datadoctor_final_datadoctor_mysql_data` |
| `datadoctor-api` | `datadoctor_final-java-backend` | `datadoctor_final` | `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final\DataDoctor_Final` | `8080->8080` | `datadoctor_final_datadoctor_storage` |
| `datadoctor-processing` | `datadoctor_final-python-service` | `datadoctor_final` | `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final\DataDoctor_Final` | `8001/tcp` (internal) | *(none)* |
| `datadoctor-frontend` | `datadoctor_final-frontend` | `datadoctor_final` | `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final\DataDoctor_Final` | `8081->80` | *(none)* |

### Environment Variable Name Audit (Secret Values Redacted)
- `datadoctor-processing` (from `datadoctor_final`) only had `MAX_UPLOAD_MB` set — **`GEMINI_API_KEY` and `GEMINI_MODEL` were not present** in that container.
- `DataDoctor_Final_Old\.env` defines: `MYSQL_ROOT_PASSWORD`, `MYSQL_USER`, `MYSQL_PASSWORD`, `JWT_SECRET`, `JWT_EXPIRATION_MS`, `MAX_UPLOAD_MB`, `VITE_API_BASE_URL`, and `GEMINI_API_KEY` (`GEMINI_MODEL` was not explicitly set in `.env`).
- Pre-existing volumes `datadoctor_final_old_datadoctor_mysql_data` and `datadoctor_final_old_datadoctor_storage` already existed from an earlier `DataDoctor_Final_Old` Compose run.

---

## 2. Git & Repository State

- `DataDoctor_Final_Old` (and its parent directories) do not currently contain a `.git` repository (`git status` returns `fatal: not a git repository`).
- `.gitignore` excludes `.env`, `**/.env`, `storage/`, `/DataDoctor/`, `/DataDoctor_Upgraded/`, `target/`, `node_modules/`, and `.venv/`.
- `.env.example` and `python-service/.env.example` contain placeholders only (no real secrets).

---

## 3. Component-by-Component Audit

### Working Components (Verified)
- **Authentication & Authorization (`java-backend`)**: BCrypt password hashing (`SecurityConfig.java`), stateless JWT validation (`JwtService.java`, `JwtAuthenticationFilter.java`), registration/login (`AuthController.java`), and strict owner-scoped dataset/export queries (`DatasetRepository.findByIdAndOwner_Email`, `DatasetExportRepository.findByIdAndDataset_Owner_Email`).
- **Deterministic Profiling & Cleaning (`python-service`)**: `quality.py` and `cleaning.py` handle CSV/XLSX upload (20 MB limit), completeness/uniqueness/email-pattern scoring, non-destructive cleaning previews (`drop_rows`, `mean`, `median`, `mode`, `constant`, duplicate removal, whitespace trimming, approved `column_actions`), and CSV/XLSX export without altering preserved originals.
- **Database Schema (`MySQL 8.4` / JPA)**: `app_users`, `datasets`, and `dataset_exports` tables with foreign keys (`fk_datasets_user`, `fk_dataset_exports_dataset`) and indexes (`idx_datasets_user_created`, `idx_dataset_exports_dataset_created`).
- **File Storage Security (`DatasetStorageService.java`)**: Server-side UUID filenames and path-traversal normalization guards.
- **AI Layer (`ai_context.py`, `ai_service.py`, `AiAssistantPanel.jsx`)**: Real Gemini `v1beta` `generateContent` integration via `httpx` with `x-goog-api-key` header, PII redaction, bounded payload (max 40 columns, max 5 redacted sample rows, 10k deep-stats cap), schema validation, and explicit user approval gates.

### Broken Components & Mismatches Found
1. **Docker Compose Container-Name & Port Collisions**: `DataDoctor_Final_Old/docker-compose.yml` hardcoded `container_name` (`datadoctor-mysql`, `datadoctor-api`, `datadoctor-processing`, `datadoctor-frontend`) and host ports `3307`, `8080`, `8081`, colliding directly with the active `datadoctor_final` stack.
2. **Gemini Model Default Mismatch**: `.env.example`, `python-service/.env.example`, `README.md`, and `DatasetAiControllerTest.java` referenced `gemini-2.5-flash` (which returned HTTP 404 against the configured Gemini API), whereas the working model is `gemini-3.5-flash-lite`.
3. **Transient Upstream 503 Handling on Gemini Free Tier**: During live E2E testing, Gemini `gemini-3.5-flash-lite` intermittently returned HTTP `503`, causing `/api/datasets/{id}/ai/ask` to degrade immediately without a single transient retry.
4. **Hardcoded CORS Ports in `CorsConfig.java`**: Alternate frontend ports (such as `http://localhost:8083` used for side-by-side deployment) were not accepted without env-based CORS configuration.
5. **Original-File Missing Error Handling in `/preview` and `/export`**: `DatasetController.preview` and `DatasetController.export` did not catch `SecurityException` from `storageService.readOriginal` when a stored file was missing on disk (unlike `/ai/recommendations` and `/exports/{id}/download`), risking HTTP 500 instead of 404.
6. **Comparison & Report Download Gaps**: Preview lacked an explicit side-by-side comparison summary and a downloadable cleaning report artifact.

### Missing Configuration
- `GEMINI_MODEL` was absent from `DataDoctor_Final_Old/.env` (resolved safely by defaulting to `gemini-3.5-flash-lite` in both `ai_service.py` and `docker-compose.yml`).
- `python-service` lacked a Docker healthcheck in `docker-compose.yml` for `java-backend` startup ordering.

### Security Issues & Controls Confirmed
- **Confirmed Controls**: No hardcoded API keys; `GEMINI_API_KEY` transmitted only in `x-goog-api-key` header (never URL query strings); PII redaction on email/phone/name/SSN/card patterns before external AI calls; strict allowlist on AI cleaning actions (`remove_duplicates`, `fill_missing`, `trim_whitespace`, `review_only`); no AI-generated SQL/code/shell execution; JWT + owner check on every dataset/AI/export endpoint; `server.error.include-message=never` prevents stack-trace leaks.
- **Deployment Risks**: Local Docker Compose runs over HTTP without TLS termination; JWT is stored in browser `localStorage`; free-tier Gemini calls are subject to upstream rate limits and transient 503 responses.
