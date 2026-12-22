import pathlib
import sys
from unittest.mock import Mock

import pytest
import requests

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.append(str(SRC_DIR))

from crawler.session_manager import SessionManager, validate_spotify_url
from crawler.artist_crawler import ArtistCrawler

@pytest.mark.parametrize("url", [
    "https://open.spotify.com/artist/abc123",
    "https://open.spotify.com/playlist/abc123?si=xyz",
])
def test_allows_spotify_https_urls(url):
    assert validate_spotify_url(url) == url

@pytest.mark.parametrize("url", [
    "http://open.spotify.com/artist/abc",
    "https://spotify.com/artist/abc",
    "https://evil.example/artist/abc",
    "https://open.spotify.com.evil.example/artist/abc",
    "https://user:pass@open.spotify.com/artist/abc",
    "https://open.spotify.com:444/artist/abc",
    "file:///etc/passwd",
])
def test_rejects_untrusted_urls(url):
    with pytest.raises(ValueError):
        validate_spotify_url(url)

def test_get_json_uses_single_request():
    manager = SessionManager()
    response = Mock()
    response.is_redirect = False
    response.is_permanent_redirect = False
    response.headers = {"Content-Length": "2"}
    response.iter_content.return_value = [b"{}"]
    response.json.return_value = {"ok": True}
    response.raise_for_status.return_value = None
    manager.session.get = Mock(return_value=response)
    assert manager.get_json("https://open.spotify.com/artist/abc") == {"ok": True}
    assert manager.session.get.call_count == 1
    assert manager.session.get.call_args.kwargs["allow_redirects"] is False

def test_rejects_redirects():
    manager = SessionManager()
    response = Mock()
    response.is_redirect = True
    response.is_permanent_redirect = False
    manager.session.get = Mock(return_value=response)
    with pytest.raises(requests.HTTPError):
        manager.get_text("https://open.spotify.com/artist/abc")

def test_crawler_limits():
    with pytest.raises(ValueError):
        ArtistCrawler(max_depth=6)
    with pytest.raises(ValueError):
        ArtistCrawler(max_artists=501)
