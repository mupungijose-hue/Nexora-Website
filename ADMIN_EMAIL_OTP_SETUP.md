# Nexora admin email OTP setup (staging first)

The requested authorized administrator mailbox is `mupungijose@gmail.com`. Set `NEXORA_ADMIN_EMAIL=mupungijose@gmail.com` as a **Render environment variable**, not as a hardcoded value in application source.

Configure the following private Render environment variables: `NEXORA_SECRET_KEY` (random 32+ characters), `NEXORA_ADMIN_EMAIL`, `NEXORA_SMTP_HOST`, `NEXORA_SMTP_PORT` (587 STARTTLS or 465 SSL), `NEXORA_SMTP_USER`, `NEXORA_SMTP_PASSWORD`, `NEXORA_SMTP_FROM`. Use a dedicated SMTP account or provider, never a personal account password. Do not commit SMTP secrets.

Before staging, securely back up the private database. Run `python provision_admin_email.py` in a trusted Render shell with `NEXORA_ADMIN_EMAIL` set, only after confirming the database has exactly one expected administrator. The script refuses to modify an unexpected account. The SQLite database must be persistent across deployments.

For staging, use `gunicorn otp_entrypoint:app` after all environment variables are configured. Test actual email delivery, incorrect and expired codes, throttling, authorized versus unauthorized emails, logout, and session handling. Keep the live site on `gunicorn public_root:app` until all checks pass.

Security debt: the original app.py still seeds publicly known default credentials and the old login route exists internally. Remove that seed and verify all security controls before production rollout. Do not merge this branch merely to enable the sidebar.
