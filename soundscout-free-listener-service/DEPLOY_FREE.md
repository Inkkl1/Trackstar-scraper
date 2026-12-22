# SoundScout listener service — free-tier deployment

This package contains the experimental Python Spotify public-page scraper API, a Render Blueprint for the free web-service tier, and the Supabase Edge Function/database integration.

## Deploy the API for $0
1. Extract this ZIP and push the entire folder to a private GitHub repository (GitHub itself has a free plan).
2. In Render, choose **New → Blueprint** and connect that repository. Render reads `render.yaml` and provisions a free Docker web service.
3. Confirm the service is on Render's **Free** plan. Blueprint generates `SCRAPER_API_KEY` as a secret automatically. Do not copy it into frontend/Lovable client code.
4. After deploy, open the service's `/health` URL. It should return `{"status":"ok", ...}`.
5. Copy the Render service URL and its generated `SCRAPER_API_KEY` from Render's environment settings.
6. In Supabase project settings / Edge Function secrets, set `SCRAPER_API_URL` to the Render base URL and `SCRAPER_API_KEY` to the generated key. Deploy the `artist-listeners` Edge Function and apply the included migration.
7. Test from the authenticated SoundScout app with a real 22-character Spotify artist ID. A null count means the page parser could not verify a count; it must not be displayed as zero.

## Free-tier caveats
- Render free services sleep when idle and may take a little time to wake. Free tier limits and policies can change; verify the plan shown in Render before deploying.
- Scraping Spotify public pages is experimental, not an official Spotify API. Spotify may block it or change page markup. The API can return unavailable/null counts. Review Spotify's current terms and test real results before using them in Discover.
- Do not scrape on every page view. Use the Supabase cache and small batches; the service is limited to 10 artist IDs per request.
- API keys belong only in Render/Supabase secrets. Never expose them in Lovable's browser-side code, public environment variables, or Git commits.

## Local test
From `listener-api/`:
```bash
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt
pytest -q
```
To run locally:
```bash
export SCRAPER_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn src.api:app --host 127.0.0.1 --port 8000
```
