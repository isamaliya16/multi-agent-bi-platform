# Security

Implemented and tested: Argon2 passwords, expiring tokens revoked on logout, role checks, organisation and
department scoping, login rate limit, upload type/size/zip-bomb checks, injection patterns, untrusted-data
delimiting, no model-written code execution, allow-listed search results, idempotent publishing, masked logs.
Dashboard: HttpOnly SameSite cookie, CSRF token and Origin check on every form, content security policy that
allows scripts only from the app itself, escaped templates, sandboxed report preview.

Known limits (address before real company data):
- Injection pattern matching is easy to evade; the real protection is that agents have no consequential tools.
- PII masking covers emails, phone and card-like numbers only. Names are not masked.
- Rate limits are per process and reset on restart.
- There is no refresh token, password reset, MFA or user deactivation screen. The session cookie is marked Secure
  only over HTTPS or with COOKIE_SECURE=true.
- Files are not encrypted at rest or virus scanned. Parsers are not sandboxed.
- A manager can approve their own workflow.
- Set ALLOW_ORG_SIGNUP=false after creating your organisation, and serve only over HTTPS.
- No external penetration test or dependency audit has been done.
