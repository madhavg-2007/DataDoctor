# Roadmap

## Implemented in this release
- CSV upload and profiling through React, Spring Boot, FastAPI, Pandas and MySQL.
- Dataset analysis history.
- Email/password registration and login.
- BCrypt password hashing and signed JWT authentication.
- Per-account dataset history isolation. Legacy unowned records are preserved and remain unassigned.

## Next milestones
1. Add user profile and token-expiry handling in the UI.
2. Add preview-first cleaning recommendations and explicit user approval.
3. Save cleaned outputs as new immutable dataset versions; never overwrite source uploads.
4. Add audit events for cleaning decisions and exports.
5. Add CSV export and stronger column-level validity rules.
6. Add integration tests for authentication, authorization and cross-user isolation.
7. Add deployment hardening: private Python service network, HTTPS, rate limiting, secure cookie strategy, secrets manager and observability.
