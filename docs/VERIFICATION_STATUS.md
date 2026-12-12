# Verification status

This file is a checklist for verification on the machine where the project is run. Do not mark a check as passed until its command or manual test has actually succeeded.

## Automated checks

- [ ] Python tests: `cd python-service; python -m pytest -v`
- [ ] Frontend build: `cd frontend; npm ci; npm run build`
- [ ] Java tests: `cd java-backend; mvn test`
- [ ] Docker image build/start: `docker compose up --build -d`
- [ ] Docker health and logs: `docker compose ps` and `docker compose logs`

## Manual end-to-end checks

- [ ] Register a new account and sign in.
- [ ] Upload a CSV containing a missing value and duplicate row.
- [ ] Confirm profile counts and quality score are displayed.
- [ ] Preview duplicate removal and confirm the original row count remains unchanged.
- [ ] Preview a missing-value strategy and verify the table shows the proposed result.
- [ ] Export cleaned CSV and confirm the downloaded rows match the preview operation.
- [ ] Repeat export as XLSX and open the workbook.
- [ ] Upload an XLSX source file and confirm profiling works.
- [ ] Sign out and sign in as another account; verify the first account's dataset cannot be previewed/exported by the second account (a 404 is expected).
- [ ] Restart services and verify dataset history remains available.

## Known scope gaps

- Automated Java integration tests for ownership-protected preview/export are not yet comprehensive.
- Cleaning operations are not recorded as immutable audit events in MySQL.
- Local Docker Compose is a development/demo baseline, not hardened public production hosting.
