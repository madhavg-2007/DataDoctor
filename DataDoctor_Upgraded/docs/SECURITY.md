# Authentication and data isolation

- Registration and login are served by Spring Boot at `/api/auth/register` and `/api/auth/login`.
- Passwords are hashed with BCrypt; plaintext passwords are never stored.
- Successful authentication returns a signed JWT. Protected API calls must send `Authorization: Bearer <token>`.
- JWT expiry defaults to 24 hours and can be changed with `JWT_EXPIRATION_MS`.
- Set a unique random `JWT_SECRET` (at least 32 UTF-8 bytes) in the backend environment before deployment. The built-in value is for local development only.
- Dataset upload and history endpoints require authentication. Every new dataset is saved with its authenticated owner; history queries are scoped to that owner.
- The `datasets.user_id` column is nullable solely to preserve pre-authentication records. Legacy records remain unassigned and are not exposed in any user's history. No legacy record is automatically transferred.
- The Python service is an internal processing component. Do not expose port 8001 publicly in production; put it on a private network and add service-to-service authentication before public deployment.
- The frontend stores the JWT in browser localStorage for this development version. For a hardened production deployment, consider secure, HttpOnly, SameSite cookies plus CSRF protection, HTTPS, rate limiting, account recovery, email verification, and audit logging.
