
"""Authenticated, bounded API for SoundScout's Spotify public-page scraper."""
import os
import time
import threading
import hmac
import re

from collections import defaultdict, deque
from typing import List

from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field

from listener_extract import fetch_listeners

app = FastAPI(
    title="SoundScout Listener Scraper",
    version="1.1.0",
    description="Experimental Spotify public-page monthly listener scraper."
)

ARTIST_ID_RE = re.compile(r"^[A-Za-z0-9]{22}$")

CACHE_TTL_SECONDS = max(
    60, min(int(os.getenv("CACHE_TTL_SECONDS", "21600")), 86400)
)

REQUESTS_PER_MINUTE = max(
    1, min(int(os.getenv("API_REQUESTS_PER_MINUTE", "30")), 120)
)

API_KEY = os.getenv("SCRAPER_API_KEY", "")
MAX_BATCH = 10

_cache = {}
_cache_lock = threading.Lock()

_rate = defaultdict(deque)
_rate_lock = threading.Lock()

_scrape_lock = threading.Semaphore(2)


class ListenerRequest(BaseModel):
    artist_ids: List[str] = Field(min_length=1, max_length=MAX_BATCH)


def require_api_key(x_api_key: str = Header(default="")):
    if not API_KEY:
        raise HTTPException(
            503,
            "API not configured: SCRAPER_API_KEY is missing"
        )

    if not x_api_key or not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(401, "Invalid API key")


def rate_limit(x_api_key: str = Header(default="")):
    key = x_api_key[:128] or "anonymous"
    now = time.monotonic()

    with _rate_lock:
        bucket = _rate[key]

        while bucket and now - bucket[0] >= 60:
            bucket.popleft()

        if len(bucket) >= REQUESTS_PER_MINUTE:
            raise HTTPException(
                429,
                "Rate limit exceeded; retry in a minute"
            )

        bucket.append(now)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "soundscout-listener-scraper"
    }


@app.post(
    "/v1/artists/listeners",
    dependencies=[Depends(require_api_key), Depends(rate_limit)]
)
def get_listener_counts(payload: ListenerRequest):
    ids = list(dict.fromkeys(payload.artist_ids))

    if any(not ARTIST_ID_RE.fullmatch(i) for i in ids):
        raise HTTPException(
            422,
            "artist_ids must be 22-character Spotify artist IDs"
        )

    now = time.time()
    results = {}
    uncached = []

    # Read cache
    with _cache_lock:
        for aid in ids:
            item = _cache.get(aid)

            if item and now - item["cached_at"] < CACHE_TTL_SECONDS:
                results[aid] = {
                    **item["data"],
                    "cache": "hit"
                }
            else:
                uncached.append(aid)

    # Scrape uncached artists
    if uncached:
        if not _scrape_lock.acquire(blocking=False):
            raise HTTPException(
                503,
                "Scraper busy; retry later"
            )

        try:
            for aid in uncached:
                try:
                    data = fetch_listeners(aid)

                except Exception:
                    data = {
                        "artist_id": aid,
                        "artist_name": None,
                        "monthly_listeners": None,
                        "available": False,
                        "status": "error",
                        "source": "Spotify public artist page",
                        "note": "Listener lookup failed."
                    }

                # Cache only stable results.
                # Temporary failures should be retried on the next request.
                if data.get("status") in ("ok", "not_found"):
                    with _cache_lock:
                        _cache[aid] = {
                            "cached_at": time.time(),
                            "data": data
                        }

                results[aid] = {
                    **data,
                    "cache": "miss"
                }

        finally:
            _scrape_lock.release()

    return {
        "results": [results[i] for i in ids],
        "count": len(ids),
        "cache_ttl_seconds": CACHE_TTL_SECONDS,
        "experimental": True
    }
