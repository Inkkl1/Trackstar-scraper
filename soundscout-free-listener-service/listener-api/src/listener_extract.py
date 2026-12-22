"""
Monthly listener extraction for the SoundScout listener scraper.

Why the old method failed: when a request looks like a web browser (a Chrome /
Firefox User-Agent), open.spotify.com answers with an empty application shell
and fills the page in with JavaScript, so the HTML holds no listener figure.
A request with a plain, non-browser User-Agent gets the server-rendered page,
which carries the exact figure in
    <div data-testid="monthly-listeners-label">46,788,624 monthly listeners</div>

Rules kept here:
- input is a 22-character Spotify artist id or a canonical artist URL, never a name;
- the page must declare the same artist id (og:url / canonical) or the result is rejected;
- only the exact figure is used; the rounded "46.8M" in the page description is ignored;
- no figure -> status "unavailable" with monthly_listeners None, never 0 and never an estimate.

Standard library only, no extra dependencies.
"""
from __future__ import annotations

import html
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

SOURCE = "Spotify public artist page"
USER_AGENT = "soundscout-listener-scraper/1.1"
TIMEOUT_SECONDS = 15

_ID = re.compile(r"^[A-Za-z0-9]{22}$")
_URL = re.compile(r"^https://open\.spotify\.com/(?:intl-[a-z-]+/)?artist/([A-Za-z0-9]{22})(?:[/?#].*)?$")
_LABEL = re.compile(r'data-testid="monthly-listeners-label"[^>]*>([^<]+)<')
_OG_URL = re.compile(r'<meta property="og:url" content="https://open\.spotify\.com/artist/([A-Za-z0-9]{22})"')
_CANONICAL = re.compile(r'<link rel="canonical" href="https://open\.spotify\.com/artist/([A-Za-z0-9]{22})"')
_OG_TITLE = re.compile(r'<meta property="og:title" content="([^"]*)"')


def parse_artist_id(value: object) -> str | None:
    """The artist id from an id or canonical artist URL; None for anything else (names included)."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if _ID.match(value):
        return value
    m = _URL.match(value)
    return m.group(1) if m else None


def _result(artist_id, status, note, name=None, listeners=None):
    return {
        "artist_id": artist_id,
        "artist_name": name,
        "monthly_listeners": listeners,
        "available": listeners is not None,
        "status": status,  # ok | unavailable | not_found | blocked | identity_mismatch | invalid_input | error
        "source": SOURCE,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "note": note,
    }


def parse_artist_page(artist_id: str, page: str) -> dict:
    """Reads the listener figure from a server-rendered artist page. Pure: no network."""
    declared = _OG_URL.search(page) or _CANONICAL.search(page)
    if not declared:
        return _result(artist_id, "unavailable",
                       "Page did not identify an artist (JavaScript shell or changed layout); null does not mean zero.")
    if declared.group(1) != artist_id:
        return _result(artist_id, "identity_mismatch",
                       f"Page belongs to artist {declared.group(1)}, not the one requested; count rejected.")
    title = _OG_TITLE.search(page)
    name = html.unescape(title.group(1)) if title else None
    label = _LABEL.search(page)
    if not label:
        return _result(artist_id, "unavailable",
                       "No exact monthly listener figure on the page; null does not mean zero.", name)
    digits = re.sub(r"[^\d]", "", html.unescape(label.group(1)).split("monthly")[0])
    if not digits:
        return _result(artist_id, "unavailable", "Listener label held no number; null does not mean zero.", name)
    return _result(artist_id, "ok", "Exact figure shown on the artist's public Spotify page.", name, int(digits))


def fetch_listeners(value: object) -> dict:
    """Monthly listeners for one Spotify artist id or canonical artist URL."""
    artist_id = parse_artist_id(value)
    if artist_id is None:
        return _result(str(value)[:100], "invalid_input",
                       "A 22-character Spotify artist id or canonical artist URL is required; names are not looked up.")
    req = urllib.request.Request(
        f"https://open.spotify.com/artist/{artist_id}",
        headers={"User-Agent": USER_AGENT, "Accept-Language": "en", "Accept": "text/html"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            page = res.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return _result(artist_id, "not_found", "Spotify has no artist with this id.")
        if e.code in (401, 403, 429):
            return _result(artist_id, "blocked", f"Spotify refused the request (HTTP {e.code}); try again later.")
        return _result(artist_id, "error", f"Spotify answered HTTP {e.code}.")
    except Exception as e:  # timeout, DNS, connection reset
        return _result(artist_id, "error", f"Could not reach Spotify: {type(e).__name__}.")
    return parse_artist_page(artist_id, page)
