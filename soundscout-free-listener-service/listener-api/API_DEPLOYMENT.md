# SoundScout Listener Scraper API (experimental)

## Limitations
This scrapes Spotify's public website; it is not an official Spotify API. Spotify can block requests or change markup. `monthly_listeners: null` means the parser did not recognize a count, not zero. Review Spotify's current terms before deploying or scaling. Cache and throttling are in-memory/per-process; use a gateway and shared cache for multi-instance production.

## Local run
```bash
pip install -r requirements.txt
export SCRAPER_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn src.api:app --host 127.0.0.1 --port 8000
```
Keep the API key server-side in a secret manager. Never put it in frontend JavaScript or a public Vite/Next client variable.

## Request
```bash
curl -X POST http://127.0.0.1:8000/v1/artists/listeners \
  -H "Content-Type: application/json" -H "X-API-Key: $SCRAPER_API_KEY" \
  -d '{"artist_ids":["4Z8W4fKeB5Yx01234567890"]}'
```
Supply a real 22-character Spotify artist ID.

## Supabase integration pattern
Call this service only from a trusted Supabase Edge Function using a secret stored in Supabase project secrets. Validate IDs server-side, call the API, then upsert into a table with `spotify_artist_id text primary key`, `monthly_listeners bigint null`, `listener_count_checked_at timestamptz`, `listener_source text`, and `listener_count_available boolean`. Enable RLS and deny direct client writes. Never expose this API key or a Supabase service-role key in the browser. Keep null counts marked unavailable rather than treating them as zero.

## Production checklist
- Put behind HTTPS and a trusted backend/gateway.
- Set a strong `SCRAPER_API_KEY`; restrict inbound access where possible.
- Keep batches small and avoid scraping per page view; refresh in scheduled jobs.
- Monitor 401/429/503 responses and parser failures.
- Run `pip-audit -r requirements.txt` and update dependencies regularly.
- Verify live Spotify HTML exposes the expected listener count. Included fixture tests cannot validate live extraction or accuracy.
