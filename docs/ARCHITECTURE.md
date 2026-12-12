# Architecture and service responsibilities

## React frontend
- Registration and login screens.
- Stores the JWT in localStorage in this development release.
- Sends authenticated requests only to Spring Boot.
- Displays profile findings, non-destructive cleaning options, preview rows, and explicit cleaned-file download.

## Java Spring Boot API
- Main API on port 8080.
- Handles registration, login, BCrypt password hashing and JWT validation.
- Validates uploads, stores original files under generated names, and forwards them to Python.
- Persists dataset metadata/profile snapshots in MySQL.
- Scopes history, preview and export by authenticated owner.

## Python FastAPI processing service
- Internal processing API on port 8001.
- Reads CSV and XLSX data with Pandas.
- Calculates completeness, exact duplicate-row uniqueness and basic email-like validity.
- Produces cleaning previews and CSV/XLSX exports from the original bytes and requested options.
- Does not access MySQL or manage users.

## MySQL and file storage
- MySQL stores accounts and dataset metadata/profile snapshots.
- Original uploads are stored in private server-side storage; the database stores their generated relative path.
- `datasets.user_id` remains nullable for legacy records; legacy rows are not automatically assigned to new users.

## Trust boundaries
The browser never calls Python or MySQL directly. In Docker Compose, Python is not published to the host. For production, add service-to-service authentication, HTTPS, rate limiting, secure cookie-based token handling, retention policies, audit logs and stronger upload validation.
