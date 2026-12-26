"""Curiouser X Connector — post to X via API v2, OAuth 2.0 PKCE user context."""

from .client import XClient, XError, build_authorize_url, generate_pkce_pair

__all__ = ["XClient", "XError", "build_authorize_url", "generate_pkce_pair"]
__version__ = "0.1.0"
