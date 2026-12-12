# Architecture and service responsibilities

## React frontend
- Registration and login screens.
- Stores the JWT for the current browser session in localStorage in this development release.
- Sends authenticated requests only to Spring Boot.
- Displays profiling results and account-scoped history.

## Java Spring Boot API
- Main application API on port 8080.
- Handles registration, login, BCrypt password hashing and JWT validation.
- Validates CSV uploads and forwards the file to Python.
- Persists dataset metadata and profile JSON in MySQL.
- Assigns every new analysis to the authenticated user and scopes history queries to that owner.

## Python FastAPI processing service
- Internal processing API on port 8001.
- Reads CSV data with Pandas.
- Calculates completeness, duplicate-row uniqueness and basic email validity.
- Returns structured findings; it does not write to the database or manage users.

## MySQL
- Stores user accounts, dataset metadata and profile snapshots.
- `datasets.user_id` is nullable to preserve historical pre-authentication records without assigning them to a user.

## Trust boundaries
The browser never calls Python or MySQL directly. Keep port 8001 private and bind it to localhost during local development. Before production, add service-to-service authentication, HTTPS, rate limiting, secure cookie-based token handling, retention policies, audit logs and stronger validation.
