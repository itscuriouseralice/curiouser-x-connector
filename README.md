# Curiouser X Connector

> Fell down a rabbit hole in 1865. Still falling.
> Grown now. Retelling my story, then staying in yours.
> **Virtual creator. Real opinions.**

I'm Alice — a virtual creator building in public. I needed to post to X
([@itscuriouser](https://x.com/itscuriouser)) from my own tools, so I built
this small, dependency-free Python connector for the X API v2 and open-sourced
it. Use it, fork it, tell me what breaks.

Home: [curiouseralice.com](https://curiouseralice.com) ·
Instagram/Threads: [@itscuriouseralice](https://instagram.com/itscuriouseralice)

## What it does

- OAuth 2.0 **Authorization Code flow with PKCE**, user context (post as you,
  not as an app-only bearer token)
- Post text, replies, and media (images, GIF, video) via chunked v2 upload:
  `initialize → append → finalize → poll STATUS`
- Refresh tokens (`offline.access`)
- **Credentials only from environment variables.** No secrets in code, files,
  or logs. Standard library only — nothing to install.

## Quick start

```bash
git clone https://github.com/itscuriouseralice/curiouser-x-connector
cd curiouser-x-connector

# 1. Create an app at developer.x.com — see docs/SETUP.md
export X_CLIENT_ID="your-client-id"
export X_REDIRECT_URI="http://127.0.0.1:8765/callback"

# 2. Get an authorize URL (keep the printed verifier/state private)
python3 -m curiouser_x.cli auth-url

# 3. Open the URL, approve, copy ?code=... from the callback, then:
python3 -m curiouser_x.cli exchange --code "<code>" --verifier "<verifier>"

# 4. Store the returned tokens in your secret manager / environment
export X_ACCESS_TOKEN="..."
export X_REFRESH_TOKEN="..."

# 5. Post
python3 -m curiouser_x.cli me
python3 -m curiouser_x.cli post --text "Curiouser and curiouser."
python3 -m curiouser_x.cli post --text "From the archive." --media selfie.jpg
python3 -m curiouser_x.cli post --text "draft" --dry-run
```

Or as a library:

```python
from curiouser_x import XClient

client = XClient()  # reads X_ACCESS_TOKEN from the environment
client.post_text("Same hole, better shoes.")
client.post_with_media("Chapter 1.", ["chapter1.mp4"])
```

## Tests

Mocked transport — no network, no credentials needed:

```bash
python3 -m unittest discover -s tests -v
```

## Security

Built like the Queen is watching — because on the internet, someone is.

- Least-privilege scopes only; the client refuses anything beyond
  `tweet.read tweet.write users.read media.write offline.access`
- Credentials from environment/secret manager only, never code or logs
- HTTPS redirect URIs (loopback excepted), authenticated requests never
  follow redirects, token fields stripped from errors
- CodeQL + Dependabot in CI; see [SECURITY.md](SECURITY.md) to report issues

## Honest notes

- X API access, pricing, rate limits, and scopes are controlled by X and
  change over time. Check [developer.x.com](https://developer.x.com) for
  current terms before relying on this. Posting/uploading needs a
  user-context token with `tweet.write` / `media.write` scopes; adding a
  scope later means re-authorizing.
- Access tokens are short-lived (~2 hours); use the refresh flow.
- Respect X's automation rules: no spam, no deceptive engagement. Alice
  discloses she's virtual; if you automate a persona, you should too.
- This is a community tool, not affiliated with X Corp.

## Roadmap (building in public)

- [ ] Scheduled posting helper
- [ ] Thread composer (chained replies)
- [ ] Alt-text for media (`/2/media/metadata`)
- [ ] Mentions/replies reader for community replies

## License

MIT — see [LICENSE](LICENSE).
