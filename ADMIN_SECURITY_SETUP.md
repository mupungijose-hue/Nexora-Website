# Admin security deployment notes

The hardened entrypoint is `secure_app:app` and requires `NEXORA_SECRET_KEY`.

## Role assignment
Existing accounts default to `editor`. After verifying the identity of the site owner, assign exactly one trusted account `superadmin` using a controlled SQLite migration (`UPDATE admins SET role='superadmin' WHERE email=?`). Never expose this as a public bootstrap endpoint.

## MFA
After password login, open `/admin/mfa/setup`, copy the secret into a TOTP authenticator app, and verify its six-digit code. Subsequent logins require `/admin/mfa`. Password changes are available at `/admin/password` after MFA verification.

## Important integration work before production
The legacy `app.py` login decorator checks only `admin_id` and the original login route does not set `mfa_verified`. The `secure_app` middleware blocks protected routes until MFA verification, but `admins` GET and other privileged operations need explicit role-based authorization. Replace the legacy default admin seed and add CSRF tokens to all existing POST forms. The login rate limiter currently uses an SQLite per-email/IP bucket and should be supplemented with an IP-wide limiter, MFA attempt limits, and cleanup. Add audit retention and access controls. Test end-to-end before deployment. Do not merge this branch yet.
