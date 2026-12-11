# DataDoctor — Java + Python + React Full-Stack Starter

DataDoctor is an AI-assisted data quality and cleaning platform starter.

## Technology stack
- Frontend: React + Vite + JavaScript
- Main API: Java 17 + Spring Boot 3.4 + Spring Web + Spring Data JPA
- Data processing API: Python 3.12 + FastAPI + Pandas + NumPy
- Database: MySQL 8
- Local orchestration: Docker Compose (MySQL only)

## Architecture
React -> Spring Boot (main API) -> Python FastAPI (data profiling/cleaning)
                         |
                         +---- MySQL (dataset metadata and audit history)

Spring Boot owns the application API and database metadata. Python is an internal
processing service. The browser should call Spring Boot, not the Python service.

## Prerequisites
Install:
1. JDK 17 or newer
2. Python 3.12
3. Node.js 20 LTS and npm
4. MySQL 8 (or Docker Desktop)
5. VS Code / IntelliJ IDEA

Check in PowerShell:
```powershell
java -version
py -3.12 --version
node -v
npm -v
```

## 1. Start MySQL
From the project root:
```powershell
docker compose up -d mysql
```
If you prefer local MySQL, create the database manually:
```sql
CREATE DATABASE datadoctor CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

## 2. Start Python processing service
Open terminal 1:
```powershell
cd python-service
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload --port 8001
```
Python API docs: http://127.0.0.1:8001/docs

## 3. Start Java Spring Boot API
Open terminal 2:
```powershell
cd java-backend
Copy-Item .env.example .env
```
Edit `.env` if your MySQL username/password differ. Then set variables in PowerShell
(the Spring Boot app reads standard environment variables):
```powershell
$env:DB_URL="jdbc:mysql://localhost:3306/datadoctor?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC"
$env:DB_USERNAME="root"
$env:DB_PASSWORD="YOUR_MYSQL_PASSWORD"
$env:PROCESSING_SERVICE_URL="http://localhost:8001"
.\mvnw.cmd spring-boot:run
```
If the Maven wrapper is not executable on your system, install Maven and run:
```powershell
mvn spring-boot:run
```
Java API: http://localhost:8080
Health endpoint: http://localhost:8080/api/health

## 4. Start React frontend
Open terminal 3:
```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```
Open the Vite URL shown in terminal (normally http://localhost:5173).

## Current working flow
1. Upload a CSV file in the React page.
2. React sends it to Spring Boot.
3. Spring Boot forwards it to Python FastAPI.
4. Python profiles the dataset and returns quality metrics, missing values,
   duplicate-row count, and suggested actions.
5. Spring Boot stores dataset metadata and the returned profile in MySQL.
6. React displays the analysis response.

## Important implementation notes
- This is a runnable learning/MVP foundation, not a production deployment.
- The current Java upload endpoint accepts CSV files and stores metadata/profile JSON.
- Python analysis currently supports CSV input. XLSX support can be added with
  `openpyxl` and a corresponding file parser.
- The current starter does not yet implement user registration/login, JWT issuance,
  role-based access, per-user ownership, approved cleaning execution, or exports.
  These are planned milestones; do not expose this starter publicly with real data.
- Uploaded content is processed in memory by the Python service in this starter.
  Add strict file-size limits, malware scanning, streaming, retention controls,
  and private object storage before production use.
- The original uploaded file is not modified by the current analysis endpoint.
- Quality score is a transparent heuristic: 40% completeness + 30% uniqueness
  + 30% validity. The starter's validity dimension currently checks basic email-like
  values in columns whose names contain "email"; other validity rules are not yet
  evaluated and should be reported as not evaluated in a production UI.

## Suggested development milestones
1. Verify all four services start and upload analysis works.
2. Add Spring Security + JWT registration/login and user ownership.
3. Add dataset listing/history and audit events.
4. Add explicit user-approved cleaning operations and immutable cleaned copies.
5. Add CSV/XLSX exports and download history.
6. Add robust type/date/category validation, anomaly detection and expanded tests.
7. Add Dockerfiles, CI, deployment, screenshots and polished README.

## Git checkpoints
After verifying the starter:
```powershell
git init
git add .
git commit -m "chore: initialize DataDoctor full-stack platform"
```
After the upload-analysis flow works:
```powershell
git add .
git commit -m "feat: integrate Spring Boot with Python data profiling service"
```
