from typing import Any, Dict, Optional
from urllib.parse import urlparse

import requests

from utils.logger import get_logger

ALLOWED_HOST = "open.spotify.com"
MAX_RESPONSE_BYTES = 5 * 1024 * 1024


def validate_spotify_url(url: str) -> str:
    """Accept only HTTPS URLs on Spotify's public web host."""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("URL must be a non-empty string")
    parsed = urlparse(url.strip())
    if (parsed.scheme != "https" or parsed.hostname != ALLOWED_HOST
            or parsed.username is not None or parsed.password is not None
            or parsed.port not in (None, 443)):
        raise ValueError(f"Only HTTPS URLs on https://{ALLOWED_HOST} are allowed")
    return url.strip()


class SessionManager:
    """Restricted HTTP client for public Spotify pages; never follows redirects."""

    def __init__(self, user_agent: Optional[str] = None, timeout: int = 10) -> None:
        self.logger = get_logger(self.__class__.__name__)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": user_agent or "SoundScout-public-artist-metadata/1.0",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.1",
        })
        self.timeout = (3.05, max(1, int(timeout)))

    def _get_response(self, url: str, params: Optional[Dict[str, Any]] = None) -> requests.Response:
        safe_url = validate_spotify_url(url)
        self.logger.debug("GET %s", safe_url)
        response = self.session.get(safe_url, params=params, timeout=self.timeout,
                                   allow_redirects=False, stream=True)
        if response.is_redirect or response.is_permanent_redirect:
            response.close()
            raise requests.HTTPError("Redirect blocked; only direct Spotify-host requests are allowed")
        response.raise_for_status()
        length = response.headers.get("Content-Length")
        if length and length.isdigit() and int(length) > MAX_RESPONSE_BYTES:
            response.close()
            raise ValueError("Response exceeds the 5 MiB safety limit")
        chunks, total = [], 0
        for chunk in response.iter_content(chunk_size=65536):
            if not chunk:
                continue
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES:
                response.close()
                raise ValueError("Response exceeds the 5 MiB safety limit")
            chunks.append(chunk)
        response._content = b"".join(chunks)
        response.close()
        return response

    def get_text(self, url: str, params: Optional[Dict[str, Any]] = None) -> str:
        try:
            return self._get_response(url, params=params).text
        except requests.RequestException as exc:
            self.logger.error("HTTP error while fetching Spotify page: %s", exc)
            raise

    def get_json(self, url: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        payload = self._get_response(url, params=params).json()
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object response")
        return payload

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "SessionManager":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
