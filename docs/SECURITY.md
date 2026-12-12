# Security notes

## Implemented controls

- BCrypt password hashing; plaintext passwords are not persisted.
- JWT verification is performed by the Spring Security filter for protected API requests.
- Stateless Spring Security configuration; CSRF is disabled because the API uses bearer tokens rather than cookie authentication.
- Dataset preview/export resolves records by both dataset ID and authenticated owner email.
- Original files are saved under generated UUID names, not user-provided paths.
- Python processing endpoints are called server-to-server and should remain private.
- API errors avoid returning stack traces to clients; server-side unexpected exceptions are logged.

## Required before public production use

1. Store DB credentials and JWT secret in a secret manager; rotate any secret that has ever been committed or shared.
2. Serve all browser/API traffic over HTTPS.
3. Replace localStorage bearer-token storage with an HttpOnly, Secure, SameSite cookie/BFF design where feasible, and add appropriate CSRF defenses for cookie authentication.
4. Restrict CORS to the exact deployed frontend origin.
5. Add registration/login rate limiting, account lockout or abuse controls, email verification, password reset, and MFA if required.
6. Add malware scanning and stricter workbook/CSV resource limits for untrusted uploads.
7. Add retention/deletion controls, encrypted backups, monitoring, alerting, and an incident response process.
8. Keep Python's `/internal/*` endpoints inaccessible from the public internet.

This document describes the current application controls and does not constitute a security certification.
