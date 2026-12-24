# Security

Implemented and tested: Argon2 passwords, expiring tokens revoked on logout, role checks, organisation and
department scoping, login rate limit, upload type/size/zip-bomb checks, injection patterns, untrusted-data
delimiting, no model-written code execution, allow-listed search results, idempotent publishing, masked logs.

Known limits (address before real company data):
- Injection pattern matching is easy to evade; the real protection is that agents have no consequential tools.
- PII masking covers emails, phone and card-like numbers only. Names are not masked.
- Rate limits are per process and reset on restart.
- The browser keeps the token in sessionStorage; there is no refresh token, password reset, MFA or user deactivation screen.
- Files are not encrypted at rest or virus scanned. Parsers are not sandboxed.
- A manager can approve their own workflow.
- Set ALLOW_ORG_SIGNUP=false after creating your organisation, and serve only over HTTPS.
- No external penetration test or dependency audit has been done.
