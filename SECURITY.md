# Security incident and deployment checklist

The public repository contains a committed SQLite database in Git history and previously shipped predictable administrator credentials. Treat database contents and administrator credentials as potentially exposed until investigated.

1. Preserve a restricted forensic copy and inspect it offline for personal data and account records. Check hosting and GitHub access logs. Follow applicable notification requirements.
2. Rotate administrator passwords and the Flask signing secret; invalidate existing sessions.
3. Remove the database from Git history with a coordinated history rewrite. Deleting the tracked file in a new commit does not remove historical copies, clones, or forks.
4. Provision a fresh database in private persistent storage, never in the source repository. Configure a unique random NEXORA_SECRET_KEY (at least 32 characters) and HTTPS in production.
5. Do not run Flask's debug server in production. Test the security branch before merging.

No database contents were inspected or published during this change. Existing production data must be backed up securely before replacement.
