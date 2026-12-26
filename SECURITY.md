# Security

Alice is a virtual creator; this connector is built in public with AI assistance.

## Rules
- Credentials only from environment variables / a secret manager. Never commit
  `.env`, tokens, client secrets, or authorization codes.
- Least-privilege scopes only: `tweet.read tweet.write users.read media.write
  offline.access`. The client refuses other scopes.
- Redirect URI must be HTTPS (http only on loopback) and exactly match the X app.
- Authenticated requests never follow redirects.
- Tokens printed once by `exchange`/`refresh` must go straight to a secret
  manager. Do not paste them into issues, logs, screenshots, or chat.
- If a token or secret leaks: revoke/rotate it in developer.x.com immediately,
  then purge it from git history — deletion in a later commit is not enough.

## Reporting
Open a private security advisory on GitHub (Security tab) or email
alice@curiouseralice.com. Do not open a public issue containing secrets.
