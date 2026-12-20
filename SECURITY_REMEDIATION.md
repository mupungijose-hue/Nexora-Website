# Security remediation and exposure response

The public repository included `instance/nexora.db` and the application previously seeded a predictable administrator credential. Assume data and password hashes in Git history may have been accessed. Do not publish the database contents in issues or logs.

1. Preserve a restricted backup for incident investigation. Identify affected administrators and contacts privately; rotate every administrator password, revoke existing sessions by changing NEXORA_SECRET_KEY, and assess notification obligations.
2. Remove `instance/nexora.db` from the tracked branch and purge it from *all Git history* using a controlled history rewrite after coordinating with collaborators. Deleting the current file alone does not remove historical exposure. Revoke any compromised secrets and credentials regardless of history rewriting.
3. Set NEXORA_SECRET_KEY to a unique cryptographically random value of at least 32 characters in the deployment secret manager. Never commit it. Use HTTPS and keep NEXORA_LOCAL_HTTP unset in production.
4. Keep the SQLite database in private persistent storage with restrictive filesystem permissions. Do not deploy a database from source control.
5. After the default seed is removed, provision the first admin through a trusted offline management procedure with a unique strong password hash. Do not expose public setup endpoints.
6. Review GitHub repository visibility, audit logs, deployment copies and backups. This document does not establish whether unauthorized access occurred.
