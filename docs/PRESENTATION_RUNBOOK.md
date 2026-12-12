# DataDoctor Upgraded — Presentation Runbook

## Demo sequence
1. Start MySQL and confirm its health check is healthy.
2. Start the Python processing service and open `/health`.
3. Start the Spring Boot API and open `/api/health`.
4. Start the React frontend.
5. Register a demo account, sign in, and upload `sample-data.csv`.
6. Explain rows, columns, missing cells, duplicate rows, email validity, and the weighted score.
7. Sign out, create a second account, and show that dataset history is account-scoped.

## What to say
DataDoctor is a data quality workspace. React provides the user interface, Spring Boot
owns authentication and application APIs, Python performs Pandas-based profiling, and
MySQL stores dataset metadata and profile summaries. The original upload is analyzed
without overwriting it. Quality scoring is a transparent heuristic, not a guarantee
that the data is correct.

## Scope to disclose honestly
- CSV analysis is implemented; do not claim XLSX support unless it is added and tested.
- Validity checks currently cover email-like columns only.
- Cleaning suggestions are advisory; the current flow does not apply destructive edits.
- This package is presentation/demo hardened, not a certification of production security.

## Pre-demo checklist
- Use throwaway demo credentials and a local demo database.
- Set unique DB and JWT secrets in local environment files.
- Never display `.env` files or real customer data in screenshots.
- Verify the three services are running before the demo.
- Keep a copy of `sample-data.csv` ready.
