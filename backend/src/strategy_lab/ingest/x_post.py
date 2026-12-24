"""Owner-post verification for the basic-tier claim.

This is the one place outside CoinGecko ingestion that may make an HTTP
request: the public X oEmbed endpoint on a fixed host, with no API key.
The boundary check allows HTTP clients only inside the ingest package, so
the verification lives here and `api/auth.py` only maps outcomes to errors.
"""

from __future__ import annotations

import re

import httpx

POST_URL_RE = re.compile(
    r"^https://(?:x\.com|twitter\.com)/([A-Za-z0-9_]{1,15})/status/(\d{5,25})$"
)
OEMBED_URL = "https://publish.x.com/oembed"


class InvalidPostUrl(ValueError):
    """The pasted value is not an X post link."""


class PostAuthorMismatch(ValueError):
    """The post exists but belongs to a different account."""


class PostVerificationUnavailable(RuntimeError):
    """The oEmbed endpoint could not be reached or understood."""


def verify_owner_post(post_url: str, handle: str) -> None:
    """Prove a pasted X post belongs to `handle`. Raises on any doubt."""
    if POST_URL_RE.match(post_url) is None:
        raise InvalidPostUrl(post_url)
    try:
        response = httpx.get(
            OEMBED_URL,
            params={"url": post_url, "omit_script": "true"},
            timeout=5.0,
        )
    except httpx.HTTPError as exc:
        raise PostVerificationUnavailable(post_url) from exc
    if response.status_code != 200:
        raise PostVerificationUnavailable(post_url)
    try:
        payload = response.json()
    except ValueError as exc:
        raise PostVerificationUnavailable(post_url) from exc
    if not isinstance(payload, dict):
        raise PostVerificationUnavailable(post_url)
    author_url = str(payload.get("author_url", ""))
    author_handle = author_url.rstrip("/").rsplit("/", 1)[-1].lower()
    if author_handle != handle.lower():
        raise PostAuthorMismatch(post_url)
