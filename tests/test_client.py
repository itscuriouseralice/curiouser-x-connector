import base64
import hashlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from curiouser_x.client import XClient, XError, build_authorize_url, generate_pkce_pair


class FakeTransport:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def __call__(self, method, url, *, headers, body):
        self.calls.append({"method": method, "url": url, "headers": headers, "body": body})
        return self.responses.pop(0)


class PkceTests(unittest.TestCase):
    def test_challenge_is_s256_of_verifier(self):
        verifier, challenge = generate_pkce_pair()
        expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(challenge, expected)

    def test_authorize_url_scopes_and_pkce(self):
        with patch.dict(os.environ, {"X_CLIENT_ID": "cid", "X_REDIRECT_URI": "http://127.0.0.1:8765/callback"}):
            url, verifier, state = build_authorize_url()
        self.assertIn("code_challenge_method=S256", url)
        self.assertIn("tweet.write", url)
        self.assertIn("media.write", url)
        self.assertIn("offline.access", url)
        self.assertTrue(verifier and state)


class PostTests(unittest.TestCase):
    def test_post_text_payload_and_bearer(self):
        fake = FakeTransport([(201, {"data": {"id": "123", "text": "Curiouser."}})])
        client = XClient(access_token="tok", transport=fake)
        result = client.post_text("Curiouser.")
        self.assertEqual(result["data"]["id"], "123")
        self.assertEqual(fake.calls[0]["headers"]["Authorization"], "Bearer tok")
        self.assertEqual(json.loads(fake.calls[0]["body"]), {"text": "Curiouser."})

    def test_missing_token_raises_without_network(self):
        with patch.dict(os.environ, {}, clear=True):
            client = XClient(transport=FakeTransport([]))
            with self.assertRaises(XError):
                client.post_text("hello")

    def test_api_error_surfaces_status(self):
        fake = FakeTransport([(403, {"detail": "missing scope"})])
        client = XClient(access_token="tok", transport=fake)
        with self.assertRaises(XError) as ctx:
            client.post_text("hello")
        self.assertEqual(ctx.exception.status, 403)


class MediaTests(unittest.TestCase):
    def test_chunked_upload_flow(self):
        import tempfile

        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            tmp.write(b"\x89PNG fake image bytes")
            path = tmp.name
        fake = FakeTransport(
            [
                (200, {"data": {"id": "999"}}),  # initialize
                (200, {}),  # append
                (200, {"data": {"id": "999"}}),  # finalize, no processing
                (201, {"data": {"id": "555"}}),  # post
            ]
        )
        client = XClient(access_token="tok", transport=fake)
        result = client.post_with_media("A picture.", [path])
        self.assertEqual(result["data"]["id"], "555")
        urls = [c["url"] for c in fake.calls]
        self.assertTrue(urls[0].endswith("/media/upload/initialize"))
        self.assertTrue(urls[1].endswith("/media/upload/999/append"))
        self.assertTrue(urls[2].endswith("/media/upload/999/finalize"))
        self.assertEqual(json.loads(fake.calls[3]["body"])["media"], {"media_ids": ["999"]})


if __name__ == "__main__":
    unittest.main()

class SecurityTests(unittest.TestCase):
    def test_rejects_broad_scope_and_http_redirect(self):
        import os
        os.environ["X_CLIENT_ID"]="x"
        with self.assertRaises(Exception): build_authorize_url(scopes=("tweet.write","dm.write"))
        with self.assertRaises(Exception): build_authorize_url(redirect_uri="http://evil.example/cb")
