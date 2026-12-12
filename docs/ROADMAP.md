# Roadmap

## Implemented in this release
- CSV and XLSX upload and profiling through React, Spring Boot, FastAPI, Pandas and MySQL.
- Dataset analysis history scoped to the authenticated account.
- Registration/login, BCrypt password hashing and signed JWT authentication.
- Non-destructive cleaning preview for exact duplicate removal and missing-value strategies.
- Explicit cleaned CSV/XLSX export; source uploads remain unchanged.
- Ownership checks on preview and export routes.
- Docker Compose baseline for MySQL, Java API, private Python processing and React/Nginx frontend.

## Recommended next milestones
1. Add automated Java integration tests for login, authenticated upload, preview/export, and cross-account denial.
2. Persist cleaning decisions and export events as immutable audit records.
3. Add saved cleaning recipes, per-column strategies and richer preview pagination.
4. Add token-expiry UX, password reset, email verification, rate limiting and MFA if required.
5. Add stronger domain-specific validity rules and configurable quality-score weights.
6. Harden deployment with HTTPS, reverse proxy, secret manager, automated backups, monitoring, malware scanning and retention controls.
