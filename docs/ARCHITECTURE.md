# Architecture and service responsibilities

## React frontend
- Presents upload, results, and analysis history.
- Calls only the Spring Boot API.
- Does not connect directly to MySQL or the Python internal API.

## Java Spring Boot API
- Public application API on port 8080.
- Validates CSV upload requests and forwards the file to Python.
- Persists dataset metadata and profile JSON in MySQL.
- Planned ownership: authentication, authorization, user-scoped datasets, approval workflow.

## Python FastAPI processing service
- Internal processing API on port 8001.
- Reads CSV data with Pandas.
- Calculates completeness, duplicate-row uniqueness and basic email validity.
- Returns structured findings; it does not write to the database.

## MySQL
- Stores dataset metadata and profile snapshots.
- Hibernate creates the starter `datasets` table automatically.

## Trust boundaries
The Python endpoint is currently unauthenticated and must remain local/private.
Do not expose port 8001 publicly. Before production, secure service-to-service
communication, add JWT/user ownership, file limits, retention policies, audit logs,
and robust validation.
