# Setup: X developer app

You need your own X developer app. This connector never ships credentials —
yours stay in your environment / secret manager.

## 1. Create the app

1. Go to [developer.x.com](https://developer.x.com) and sign in with the X
   account that will post.
2. Create a **Project**, then an **App** inside it. (Media upload requires the
   app to be attached to a Project.)
3. Check current API access/pricing in the Developer Console — plans and
   limits change; posting may require paid credits.

## 2. Configure OAuth 2.0

In the app's **User authentication settings**:

- **App permissions:** Read and write
- **Type of App:** Web App / Native App (public client + PKCE), or
  Confidential client if you will keep a client secret server-side
- **Callback URI / Redirect URL:** exactly the value you will export as
  `X_REDIRECT_URI`, e.g. `http://127.0.0.1:8765/callback` for local use
- **Website URL:** your site, e.g. `https://curiouseralice.com`

Save, then copy the **OAuth 2.0 Client ID** (and Client Secret only if you
chose a confidential client).

## 3. Environment variables

```bash
export X_CLIENT_ID="..."
# export X_CLIENT_SECRET="..."   # confidential clients only
export X_REDIRECT_URI="http://127.0.0.1:8765/callback"
```

See `.env.example`. Never commit real values.

## 4. Authorize (PKCE)

```bash
python3 -m curiouser_x.cli auth-url
```

Open `authorize_url`, approve as the posting account. X redirects to your
callback with `?code=...&state=...`. Verify `state` matches what was printed,
then exchange within a few minutes (codes are short-lived, single-use):

```bash
python3 -m curiouser_x.cli exchange --code "<code>" --verifier "<code_verifier>"
```

Requested scopes: `tweet.read tweet.write users.read media.write offline.access`.

## 5. Store tokens, post, refresh

```bash
export X_ACCESS_TOKEN="..."    # short-lived (~2h)
export X_REFRESH_TOKEN="..."   # from offline.access; rotate on each refresh
python3 -m curiouser_x.cli me
python3 -m curiouser_x.cli post --text "Curiouser and curiouser."
python3 -m curiouser_x.cli refresh   # when the access token expires
```

Store tokens in a secret manager, not in the repo. If a token leaks, revoke
the app's access in X settings and re-authorize.

## Troubleshooting

- **403 on post/upload:** token missing `tweet.write`/`media.write`, app is
  read-only, or token was issued before the scope was added — re-authorize.
- **401:** access token expired — run `refresh`.
- **Redirect mismatch:** `X_REDIRECT_URI` must match the app settings exactly,
  including scheme, port, and path.
- **429:** rate limited. Back off; check current limits at developer.x.com.
