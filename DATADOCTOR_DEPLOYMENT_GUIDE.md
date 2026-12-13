# DataDoctor — Docker Deployment & Operations Guide

## 1. Existing Stack Protection & Isolation

Another DataDoctor stack (`datadoctor_final`, located in `DataDoctor_Final\DataDoctor_Final`) uses ports `3307`, `8080`, and `8081` and fixed container names (`datadoctor-mysql`, `datadoctor-api`, `datadoctor-processing`, `datadoctor-frontend`).

`DataDoctor_Final_Old` now uses:
- Explicit Compose project name: `datadoctor_final_old`
- Project-scoped container names (`datadoctor_final_old-mysql-1`, `datadoctor_final_old-python-service-1`, `datadoctor_final_old-java-backend-1`, `datadoctor_final_old-frontend-1`)
- Configurable host ports (`MYSQL_HOST_PORT`, `API_HOST_PORT`, `FRONTEND_HOST_PORT`)

This allows running `DataDoctor_Final_Old` **alongside** `datadoctor_final` without stopping, removing, or overwriting any existing containers or MySQL volumes.

---

## 2. Required Environment Variables

In `.env` (never commit real `.env` files):

- `MYSQL_ROOT_PASSWORD` (required)
- `MYSQL_USER` (default: `datadoctor_user`)
- `MYSQL_PASSWORD` (required)
- `JWT_SECRET` (required, minimum 32 UTF-8 bytes)
- `JWT_EXPIRATION_MS` (default: `86400000`)
- `MAX_UPLOAD_MB` (default: `20`)
- `VITE_API_BASE_URL` (default: `http://localhost:8080/api`; set to `http://localhost:8082/api` when running side-by-side on port `8083`)
- `GEMINI_API_KEY` (optional; enables Gemini AI recommendations and Q&A)
- `GEMINI_MODEL` (optional; default `gemini-3.5-flash-lite`)
- `AI_TIMEOUT_SECONDS` (optional; default `25`)
- `AI_SEND_SAMPLE_ROWS` (optional; default `true`)

---

## 3. Starting the Updated Stack

### Option A — Side-by-Side Deployment (While `datadoctor_final` Remains Running)

From `C:\java project data doctor\DataDoctor_Ready_to_Present\DataDoctor_Final_Old` in PowerShell:

```powershell
$env:MYSQL_HOST_PORT='3308'
$env:API_HOST_PORT='8082'
$env:FRONTEND_HOST_PORT='8083'
$env:VITE_API_BASE_URL='http://localhost:8082/api'
docker compose up -d --build
```

- Frontend URL: **http://localhost:8083**
- Java API Health: **http://localhost:8082/api/health**
- MySQL Host Port: **127.0.0.1:3308** (database `datadoctor`)

### Option B — Standard Ports (Only When Ports 3307/8080/8081 Are Free)

```powershell
docker compose up -d --build
```

- Frontend URL: **http://localhost:8081**
- Java API Health: **http://localhost:8080/api/health**

---

## 4. Stopping & Rollback

### Safe Stop (Preserves MySQL & File Storage Volumes)

```powershell
docker compose down
```

> Never run `docker compose down -v`, `docker volume prune`, or `docker system prune` unless you intend to permanently erase persisted databases and uploaded files.

### Verify Health & Python AI Status

```powershell
docker compose ps
docker exec datadoctor_final_old-python-service-1 python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8001/health').read().decode())"
```
