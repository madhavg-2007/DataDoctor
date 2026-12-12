# 🩺 DataDoctor
### AI-Assisted Data Quality & Cleaning Platform

DataDoctor is a full-stack data profiling workspace. Upload a CSV, inspect missing values, duplicate rows and basic email validity, and review a weighted quality score. The app includes account registration/login and keeps each user's analysis history isolated.

## Technology
- **Frontend:** React 18, Vite, JavaScript, CSS
- **API:** Java 17+, Spring Boot 3.4, Spring Security, JWT
- **Processing:** Python 3.12, FastAPI, Pandas, NumPy
- **Database:** MySQL 8

## Features
- CSV upload (20 MB limit in the starter configuration)
- Dataset profiling: row/column counts, missing cells, duplicate rows
- Basic email-like value validation
- Quality score: 40% completeness + 30% uniqueness + 30% validity
- Actionable issue suggestions
- Registration/login with BCrypt password hashing and JWT
- Per-account dataset history; users cannot see other users' analyses
- Original uploads are processed in memory and are not overwritten

> Validity currently checks only columns whose names contain `email`. If there are no such columns, validity defaults to 100 and is explicitly marked as not proof of validity.

## Architecture
```mermaid
flowchart TD
  U[User] --> F[React Frontend]
  F -->|JWT authenticated API| J[Spring Boot]
  J -->|private internal request| P[FastAPI Processing Service]
  P --> D[Pandas Profiling]
  D --> P --> J
  J --> M[(MySQL)]
```
The browser communicates only with Spring Boot. Keep the Python service private in production.

## Project layout
```text
DataDoctor/
├── frontend/
├── java-backend/
├── python-service/
├── docs/
├── docker-compose.yml
└── sample-data.csv
```

## Prerequisites
- JDK 17 or newer
- Python 3.12
- Node.js 20+ and npm
- MySQL 8
- Maven (or use your installed Maven wrapper if present)

## Setup (Windows PowerShell)

### 1. Database

Copy `.env.example` to `.env` at the project root and replace every placeholder with strong local values before starting Docker Compose. Never commit `.env`.
In MySQL Workbench:
```sql
CREATE DATABASE datadoctor CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```
The backend uses `spring.jpa.hibernate.ddl-auto=update` for local development.

### 2. Python processing service
```powershell
cd python-service
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```
Docs: http://127.0.0.1:8001/docs

### 3. Java backend
Open a second terminal:
```powershell
cd java-backend
$env:DB_URL="jdbc:mysql://127.0.0.1:3306/datadoctor?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC"
$env:DB_USERNAME="YOUR_MYSQL_USERNAME"
$env:DB_PASSWORD="ENTER_YOUR_PASSWORD_LOCALLY"
$env:PROCESSING_SERVICE_URL="http://127.0.0.1:8001"
$env:JWT_SECRET="REPLACE_WITH_A_RANDOM_SECRET_AT_LEAST_32_CHARACTERS_LONG"
```
Use your Maven command, for example:
```powershell
mvn spring-boot:run
```
If Maven is not on PATH, use the full path to your local `mvn.cmd`. Do not paste real database passwords or JWT secrets into source control or chat.

Health endpoint: http://localhost:8080/api/health

### 4. React frontend
Open a third terminal:
```powershell
cd frontend
npm install
npm run dev
```
Open the Vite URL shown in the terminal (commonly http://localhost:5173).

## First use
1. Create an account in the DataDoctor UI.
2. Sign in.
3. Upload `sample-data.csv`.
4. Review the score and findings.
5. Sign out and create a second test account to verify that analysis history is account-specific.

## API endpoints
| Method | Endpoint | Auth |
|---|---|---|
| GET | `/api/health` | No |
| POST | `/api/auth/register` | No |
| POST | `/api/auth/login` | No |
| POST | `/api/datasets/analyze` | JWT |
| GET | `/api/datasets` | JWT |

Registration body: `{"name":"Demo User","email":"demo@example.com","password":"AtLeast8Chars"}`  
Login body: `{"email":"demo@example.com","password":"AtLeast8Chars"}`

## Data migration note
Existing dataset rows are retained. The new `user_id` relationship is nullable so existing rows remain unassigned. They are not automatically assigned to the first account or shown in a user's history.

Existing dataset rows created before account ownership was introduced remain unassigned; they are not automatically exposed to a newly registered user.

## Security notes
See [docs/SECURITY.md](docs/SECURITY.md). The default JWT secret is for local development only. Configure a unique secret and keep the Python processing service private before deployment.

## Current limitations
- CSV only; XLSX support is not included yet.
- No password reset, email verification or role-based admin console.
- Cleaning is not yet applied: the platform reports issues and suggestions but does not modify source files.
- Production deployment hardening and full multi-user integration test coverage remain future milestones.

## License
Add a license file before distributing this project publicly.
