Implement SoundScout's Spotify monthly-listener-count integration using the supplied Supabase Edge Function and SQL migration.

Requirements:
1. Add a typed service that calls `supabase.functions.invoke("artist-listeners", { body: { artist_ids: [...] } })`. Never call the scraper API directly from browser code.
2. Send Spotify artist IDs (22-character IDs) in batches of at most 10. Validate before sending; deduplicate IDs.
3. Parse results fields: `spotify_artist_id`, `artist_name`, `monthly_listeners` (number or null), `listener_count_available`, `checked_at`, and `source`.
4. Display listener count only if `listener_count_available === true` and `monthly_listeners` is a valid nonnegative integer. If null/unavailable, show "Listener count unavailable", never "0".
5. In Discover artist cards and artist detail views, show the count as a secondary metadata line, e.g. "142,830 monthly listeners". Keep the existing artist search and recommendation behavior unchanged.
6. Use existing Supabase auth/session. Show loading state, gracefully handle function errors, and avoid firing requests on every render. Fetch in a controlled batch after artist results load, or read fresh cache rows first.
7. Keep artist IDs stable and map results by `spotify_artist_id`, not array order. Do not infer listener counts from Spotify popularity, followers, or streams.
8. Do not put `SCRAPER_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, or scraper URL secrets into frontend env variables, client bundles, or source code.
9. Add TypeScript types, a reusable hook/service, and tests for valid counts, null counts, duplicate IDs, invalid IDs, loading, and error states.
10. Add a short admin/debug state showing the last checked timestamp and source, but do not expose secrets.
11. Keep the current SoundScout visual design and existing Discover page layout; no redesign or unrelated changes.
12. Document deployment env vars and any required migration. Do not claim live Spotify counts are verified until the scraper has been tested against actual Spotify pages.

Integration response shape:
{
  "results": [{
    "spotify_artist_id": "22-character ID",
    "artist_name": "Artist",
    "monthly_listeners": 123456,
    "listener_count_available": true,
    "checked_at": "ISO timestamp",
    "source": "spotify_public_page_scraper"
  }],
  "note": "Null means unavailable, not zero."
}
