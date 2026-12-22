# Security notes and hardening

This version is hardened for local public-page experiments; it is not a guarantee of safety or Spotify policy compliance.

## Changes
- HTTP requests are restricted to HTTPS `open.spotify.com` URLs.
- Redirects are disabled to prevent a Spotify URL redirecting to another host.
- Responses are capped at 5 MiB, with connect/read timeouts.
- JSON requests parse the response already fetched; no accidental second request.
- Crawl limits are validated (depth 0–5, artist count 1–500).
- JSON output is written atomically; CSV strings are escaped against spreadsheet formula injection.
- Runtime dependencies are version-pinned; pytest is separated into development requirements.

## Safe usage
- Run in a virtual environment and install only from the pinned requirements.
- Do not provide Spotify credentials, browser cookies, tokens, or Supabase secrets.
- Use a non-privileged account and keep the scraper away from private networks and sensitive files.
- Run `python -m pip install pip-audit && pip-audit -r requirements.txt` before use and repeat periodically.
- Treat scraped data as untrusted; do not execute, render as trusted HTML, or interpolate it into SQL.
- This tool scrapes Spotify public pages, which may be blocked and may violate Spotify's terms. Review those terms before use.
- Static code review and tests cannot prove a project or its dependencies are malware-free.

## API protections
- Endpoint returns 503 until a server-side API key is configured; key comparison is constant-time.
- Per-key throttling, bounded request batch, strict artist-ID validation, deduplication, limited concurrent scrape execution, and in-memory TTL caching.
- Deploy behind HTTPS and a gateway; these in-process limits are not a shared limiter and do not replace production infrastructure.
