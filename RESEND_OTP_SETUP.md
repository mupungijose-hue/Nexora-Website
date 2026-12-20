# Resend HTTPS API for Render Free staging

Render Free blocks SMTP ports 465 and 587. The OTP staging entrypoint now uses Resend's HTTPS API instead.

1. Create a Resend account using `mupungijose@gmail.com` and generate an API key with email sending permission.
2. Set `RESEND_API_KEY` to that key in the Render **test** service's Environment settings. Never commit or share the key.
3. Set `NEXORA_ADMIN_EMAIL=mupungijose@gmail.com` and a unique strong `NEXORA_SECRET_KEY`. Optional `RESEND_FROM_EMAIL` defaults to `Nexora <onboarding@resend.dev>` for testing. Resend restricts this sender to the email associated with your Resend account. To send to other recipients, verify your own domain and set a sender at that domain.
4. Existing Gmail SMTP variables are unused by this branch and may be removed from the test service. Revoke the Gmail App Password if it will no longer be used.
5. The admin account must exist with the authorized email in the test database. Use the guarded `provision_admin_email.py` script in a trusted environment before testing.
6. **Important:** Render Free's local SQLite database is ephemeral, so login data and OTP counters can be lost on restart/redeploy. This is a staging proof of concept only, not a production-ready authentication system. Use a persistent external database before rollout.
7. Keep the production service on `gunicorn public_root:app`. Deploy the test branch with `gunicorn otp_entrypoint:app` only after provisioning and security review.
