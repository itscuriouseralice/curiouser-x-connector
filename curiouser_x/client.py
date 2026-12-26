"""Minimal X API v2 client: OAuth 2.0 Authorization Code + PKCE (user context).

Credentials come only from environment variables. Nothing is read from or
written to disk by this module, and no secret is ever printed.

Env vars:
  X_CLIENT_ID      OAuth 2.0 client ID from developer.x.com (required for auth)
  X_CLIENT_SECRET  Only for confidential clients; omit for public/PKCE clients
  X_REDIRECT_URI   Must exactly match the app settings (default local callback)
  X_ACCESS_TOKEN   User-context access token (required to post/upload)
  X_REFRESH_TOKEN  Refresh token from offline.access (required to refresh)
"""
from __future__ import annotations

import base64
import hashlib
import json
import mimetypes
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable, Optional

AUTHORIZE_URL = "https://x.com/i/oauth2/authorize"
TOKEN_URL = "https://api.x.com/2/oauth2/token"
API_BASE = "https://api.x.com/2"
DEFAULT_REDIRECT_URI = "http://127.0.0.1:8765/callback"
DEFAULT_SCOPES = ("tweet.read", "tweet.write", "users.read", "media.write", "offline.access")
ALLOWED_SCOPES = frozenset(DEFAULT_SCOPES)
CHUNK_BYTES = 4 * 1024 * 1024  # under X's 5 MB append limit

Transport = Callable[..., tuple[int, dict]]


class XError(RuntimeError):
    def __init__(self, message: str, status: Optional[int] = None, payload: Any = None):
        super().__init__(message)
        self.status = status
        self.payload = payload


def generate_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, code_challenge) for S256 PKCE."""
    verifier = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def build_authorize_url(
    client_id: Optional[str] = None,
    redirect_uri: Optional[str] = None,
    scopes: tuple[str, ...] = DEFAULT_SCOPES,
    state: Optional[str] = None,
) -> tuple[str, str, str]:
    """Return (authorize_url, code_verifier, state). Keep verifier + state secret."""
    client_id = client_id or os.environ.get("X_CLIENT_ID")
    if not client_id:
        raise XError("Set X_CLIENT_ID (from developer.x.com) first.")
    redirect_uri = redirect_uri or os.environ.get("X_REDIRECT_URI", DEFAULT_REDIRECT_URI)
    _validate_redirect_uri(redirect_uri)
    unknown = set(scopes) - ALLOWED_SCOPES
    if unknown:
        raise XError(f"Refusing non-least-privilege scopes: {sorted(unknown)}")
    verifier, challenge = generate_pkce_pair()
    state = state or secrets.token_urlsafe(24)
    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": " ".join(scopes),
        "state": state,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
    }
    return f"{AUTHORIZE_URL}?{urllib.parse.urlencode(params)}", verifier, state


def _validate_redirect_uri(uri: str) -> None:
    """HTTPS only, except loopback http for local development. No fragments."""
    parsed = urllib.parse.urlparse(uri)
    loopback = parsed.hostname in ("127.0.0.1", "localhost", "::1")
    if parsed.fragment or not parsed.hostname:
        raise XError("Redirect URI must have a host and no fragment.")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and loopback):
        raise XError("Redirect URI must be HTTPS (http allowed only on loopback).")


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects on authenticated requests (credential leak risk)."""
    def redirect_request(self, *args, **kwargs):
        return None


def _default_transport(method: str, url: str, *, headers: dict, body: Optional[bytes]) -> tuple[int, dict]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.build_opener(_NoRedirect()).open(request, timeout=60) as response:
            raw = response.read()
            return response.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as exc:
        raw = exc.read()
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"raw": raw.decode("utf-8", "replace")[:500]}
        return exc.code, payload


def _multipart(fields: dict[str, str], file_field: str, filename: str, data: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = f"----curiouser{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode()
        )
    chunks.append(
        (
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{file_field}\"; "
            f"filename=\"{filename}\"\r\nContent-Type: {content_type}\r\n\r\n"
        ).encode()
        + data
        + b"\r\n"
    )
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


class XClient:
    """User-context client. Inject `transport` in tests to avoid the network."""

    def __init__(
        self,
        access_token: Optional[str] = None,
        client_id: Optional[str] = None,
        client_secret: Optional[str] = None,
        redirect_uri: Optional[str] = None,
        transport: Optional[Transport] = None,
    ):
        self.access_token = access_token or os.environ.get("X_ACCESS_TOKEN")
        self.client_id = client_id or os.environ.get("X_CLIENT_ID")
        self.client_secret = client_secret or os.environ.get("X_CLIENT_SECRET")
        self.redirect_uri = redirect_uri or os.environ.get("X_REDIRECT_URI", DEFAULT_REDIRECT_URI)
        self.transport = transport or _default_transport

    # -- low level ---------------------------------------------------------
    def _request(self, method: str, url: str, *, headers: Optional[dict] = None, body: Optional[bytes] = None) -> dict:
        status, payload = self.transport(method, url, headers=headers or {}, body=body)
        if status >= 400:
            detail = ""
            if isinstance(payload, dict):
                detail = str(payload.get("detail") or payload.get("title") or payload.get("error") or "")
            safe = {k: v for k, v in payload.items() if "token" not in k.lower() and "secret" not in k.lower()} if isinstance(payload, dict) else payload
            raise XError(f"X API {method} {url} failed ({status}) {detail}".strip(), status, safe)
        return payload

    def _bearer_headers(self, content_type: str = "application/json") -> dict:
        if not self.access_token:
            raise XError("Set X_ACCESS_TOKEN (user-context token) first. See docs/SETUP.md.")
        return {"Authorization": f"Bearer {self.access_token}", "Content-Type": content_type}

    def _token_request(self, form: dict[str, str]) -> dict:
        if not self.client_id:
            raise XError("Set X_CLIENT_ID first.")
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if self.client_secret:  # confidential client: HTTP Basic, secret never in body/logs
            basic = base64.b64encode(f"{self.client_id}:{self.client_secret}".encode()).decode()
            headers["Authorization"] = f"Basic {basic}"
        else:
            form = {**form, "client_id": self.client_id}
        body = urllib.parse.urlencode(form).encode()
        return self._request("POST", TOKEN_URL, headers=headers, body=body)

    # -- auth --------------------------------------------------------------
    def exchange_code(self, code: str, code_verifier: str) -> dict:
        """Exchange an authorization code for tokens. Caller stores them securely."""
        return self._token_request(
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": self.redirect_uri,
                "code_verifier": code_verifier,
            }
        )

    def refresh(self, refresh_token: Optional[str] = None) -> dict:
        token = refresh_token or os.environ.get("X_REFRESH_TOKEN")
        if not token:
            raise XError("Set X_REFRESH_TOKEN (requires offline.access scope) first.")
        return self._token_request({"grant_type": "refresh_token", "refresh_token": token})

    # -- API ---------------------------------------------------------------
    def me(self) -> dict:
        return self._request("GET", f"{API_BASE}/users/me", headers=self._bearer_headers())

    def post_text(self, text: str, media_ids: Optional[list[str]] = None, reply_to: Optional[str] = None) -> dict:
        if not text and not media_ids:
            raise XError("A post needs text and/or media.")
        payload: dict[str, Any] = {}
        if text:
            payload["text"] = text
        if media_ids:
            payload["media"] = {"media_ids": [str(m) for m in media_ids]}
        if reply_to:
            payload["reply"] = {"in_reply_to_tweet_id": str(reply_to)}
        return self._request(
            "POST", f"{API_BASE}/tweets", headers=self._bearer_headers(), body=json.dumps(payload).encode()
        )

    def upload_media(self, path: str | Path, media_category: Optional[str] = None, poll_seconds: int = 120) -> str:
        """Chunked v2 upload: initialize -> append -> finalize -> (poll STATUS)."""
        file_path = Path(path)
        data = file_path.read_bytes()
        mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        category = media_category or (
            "tweet_video" if mime.startswith("video/")
            else "tweet_gif" if mime == "image/gif"
            else "tweet_image"
        )
        init = self._request(
            "POST",
            f"{API_BASE}/media/upload/initialize",
            headers=self._bearer_headers(),
            body=json.dumps(
                {"media_type": mime, "total_bytes": len(data), "media_category": category}
            ).encode(),
        )
        media_id = str((init.get("data") or {}).get("id") or init.get("media_id") or "")
        if not media_id:
            raise XError("Media initialize returned no media id.", payload=init)

        for index, start in enumerate(range(0, len(data), CHUNK_BYTES)):
            body, content_type = _multipart(
                {"segment_index": str(index)}, "media", file_path.name.replace("\r", "_").replace("\n", "_").replace(chr(34), "_"), data[start : start + CHUNK_BYTES], mime
            )
            self._request(
                "POST",
                f"{API_BASE}/media/upload/{media_id}/append",
                headers=self._bearer_headers(content_type),
                body=body,
            )

        final = self._request(
            "POST", f"{API_BASE}/media/upload/{media_id}/finalize", headers=self._bearer_headers(), body=b""
        )
        processing = (final.get("data") or {}).get("processing_info") or final.get("processing_info")
        deadline = time.time() + poll_seconds
        while processing and processing.get("state") in ("pending", "in_progress"):
            if time.time() > deadline:
                raise XError(f"Media {media_id} still processing after {poll_seconds}s.")
            time.sleep(min(int(processing.get("check_after_secs") or 2), 10))
            status = self._request(
                "GET",
                f"{API_BASE}/media/upload?command=STATUS&media_id={urllib.parse.quote(media_id)}",
                headers=self._bearer_headers(),
            )
            processing = (status.get("data") or {}).get("processing_info") or status.get("processing_info")
        if processing and processing.get("state") == "failed":
            raise XError(f"Media processing failed for {media_id}.", payload=processing)
        return media_id

    def post_with_media(self, text: str, media_paths: list[str | Path]) -> dict:
        if len(media_paths) > 4:
            raise XError("X allows at most 4 images (or 1 GIF/video) per post.")
        media_ids = [self.upload_media(p) for p in media_paths]
        return self.post_text(text, media_ids=media_ids)
