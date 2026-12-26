"""CLI: python -m curiouser_x.cli <auth-url|exchange|refresh|me|post> ...

Tokens returned by exchange/refresh are printed once so you can store them in
your secret manager / environment. Never commit them.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .client import XClient, XError, build_authorize_url


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="curiouser-x", description="Post to X via API v2 (OAuth 2.0 PKCE).")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("auth-url", help="Print authorize URL + PKCE verifier/state to keep private")
    exchange = sub.add_parser("exchange", help="Exchange authorization code for tokens")
    exchange.add_argument("--code", default=None, help="Prefer X_AUTH_CODE env var (shell history risk)")
    exchange.add_argument("--verifier", default=None, help="Prefer X_CODE_VERIFIER env var")
    sub.add_parser("refresh", help="Refresh using X_REFRESH_TOKEN")
    sub.add_parser("me", help="Show the authenticated user")
    post = sub.add_parser("post", help="Post text, optionally with media files")
    post.add_argument("--text", default="")
    post.add_argument("--media", action="append", default=[], help="Image/GIF/video path (repeatable, max 4 images)")
    post.add_argument("--reply-to", default=None)
    post.add_argument("--dry-run", action="store_true", help="Validate and print payload shape, post nothing")

    args = parser.parse_args(argv)
    client = XClient()
    try:
        if args.command == "auth-url":
            url, verifier, state = build_authorize_url()
            print(json.dumps({"authorize_url": url, "code_verifier": verifier, "state": state}, indent=2))
            print("Keep code_verifier + state private; verify state matches on callback.", file=sys.stderr)
        elif args.command == "exchange":
            code = args.code or os.environ.get("X_AUTH_CODE")
            verifier = args.verifier or os.environ.get("X_CODE_VERIFIER")
            if not code or not verifier:
                parser.error("exchange needs --code/--verifier or X_AUTH_CODE/X_CODE_VERIFIER")
            print("Store tokens in a secret manager now; do not commit or log them.", file=sys.stderr)
            print(json.dumps(client.exchange_code(code, verifier), indent=2))
        elif args.command == "refresh":
            print("Store rotated tokens in a secret manager now; do not commit or log them.", file=sys.stderr)
            print(json.dumps(client.refresh(), indent=2))
        elif args.command == "me":
            print(json.dumps(client.me(), indent=2))
        elif args.command == "post":
            if args.dry_run:
                print(json.dumps({"text": args.text, "media": args.media, "reply_to": args.reply_to, "dry_run": True}, indent=2))
            elif args.media:
                print(json.dumps(client.post_with_media(args.text, args.media), indent=2))
            else:
                print(json.dumps(client.post_text(args.text, reply_to=args.reply_to), indent=2))
    except XError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
