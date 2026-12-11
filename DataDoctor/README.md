# 🩺 DataDoctor
### AI-Assisted Data Quality & Cleaning Platform

**Transform messy datasets into meaningful insights.**

DataDoctor is a full-stack data quality and profiling platform that helps users identify data issues, understand dataset quality, and discover actionable improvement opportunities.

It combines React, Java Spring Boot, Python FastAPI, Pandas, and MySQL to provide an integrated dataset analysis workflow.

---

## ✨ Key Features

- **CSV Dataset Upload** – Upload datasets through an interactive React interface.
- **Data Profiling** – Analyze dataset dimensions, columns, and missing values.
- **Missing Value Detection** – Identify incomplete records and columns.
- **Duplicate Detection** – Find duplicate rows in uploaded datasets.
- **Email Validation** – Detect invalid email-like values.
- **Quality Score** – Calculate an overall dataset quality score using weighted metrics.
- **Actionable Suggestions** – Highlight detected data quality issues.
- **Dataset History** – Store and retrieve previous analysis results.

## 🛠️ Technology Stack

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript, CSS |
| Main Backend | Java 17+, Spring Boot 3.4 |
| Processing Service | Python 3.12, FastAPI |
| Data Processing | Pandas, NumPy |
| Database | MySQL 8 |
| Build Tools | Maven, npm, pip |
| Development | VS Code, MySQL Workbench |

## 🏗️ System Architecture

DataDoctor follows a service-oriented architecture where Spring Boot manages application APIs and database operations, while Python handles data processing.

```mermaid
flowchart TD
    U[User] --> F[React Frontend]
    F --> J[Spring Boot REST API]
    J --> P[Python FastAPI Service]
    P --> D[Pandas and NumPy]
    D --> P
    P --> J
    J --> M[(MySQL Database)]
    J --> F
    F --> R[Analysis Results and History]
```

### Service Responsibilities

- **React:** User interface, CSV uploads, and analysis results.
- **Spring Boot:** REST APIs, request orchestration, and database persistence.
- **Python FastAPI:** Dataset profiling and quality analysis.
- **MySQL:** Dataset metadata and analysis profile storage.

The browser communicates with Spring Boot only. Python is an internal processing service.

## 📊 Data Quality Scoring

The current quality score uses three weighted dimensions:

| Dimension | Weight |
|---|---:|
| Completeness | 40% |
| Uniqueness | 30% |
| Validity | 30% |

**Formula:**

`Quality Score = (Completeness × 0.40) + (Uniqueness × 0.30) + (Validity × 0.30)`

**Current validation scope:** The validity dimension currently checks basic email-like values in columns whose names contain "email". Other validity rules are not yet evaluated.

## 📁 Project Structure

```text
DataDoctor/
│
├── frontend/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── java-backend/
│   ├── src/
│   │   ├── main/
│   │   └── test/
│   └── pom.xml
│
├── python-service/
│   ├── app/
│   ├── tests/
│   └── requirements.txt
│
├── docs/
│   ├── ARCHITECTURE.md
│   ├── QUALITY_SCORE.md
│   └── ROADMAP.md
│
├── docker-compose.yml
├── sample-data.csv
├── .gitignore
└── README.md
```

## ⚙️ Getting Started

### Prerequisites

Install the following:

- JDK 17 or newer
- Python 3.12
- Node.js 20 LTS or newer
- npm
- MySQL 8 or Docker Desktop
- Maven

### 1. Clone the Repository

```bash
git clone https://github.com/madhavg-2007/DataDoctor.git
cd DataDoctor
```

### 2. Configure MySQL

Create the database:

```sql
CREATE DATABASE datadoctor
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
```

Alternatively, if Docker Desktop is configured:

```powershell
docker compose up -d mysql
```

### 3. Start Python Processing Service

Open terminal 1:

```powershell
cd python-service

py -3.12 -m venv .venv

.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip

pip install -r requirements.txt

uvicorn app.main:app --reload --port 8001
```

Python API documentation:

http://127.0.0.1:8001/docs

### 4. Start Java Spring Boot Backend

Open terminal 2:

```powershell
cd java-backend
```

Set your database and processing service environment variables:

```powershell
$env:DB_URL="jdbc:mysql://localhost:3306/datadoctor?useSSL=false&allowPublicKeyRetrieval=true&serverTimezone=UTC"

$env:DB_USERNAME="YOUR_MYSQL_USERNAME"

$env:DB_PASSWORD="YOUR_MYSQL_PASSWORD"

$env:PROCESSING_SERVICE_URL="http://localhost:8001"
```

Start the application:

```powershell
mvn spring-boot:run
```

Java API:

http://localhost:8080

Health endpoint:

http://localhost:8080/api/health

### 5. Start React Frontend

Open terminal 3:

```powershell
cd frontend

npm install

npm run dev
```

Open the Vite URL displayed in the terminal, normally:

http://localhost:5173

## 🔄 Application Workflow

1. The user uploads a CSV dataset through React.
2. React sends the file to the Spring Boot REST API.
3. Spring