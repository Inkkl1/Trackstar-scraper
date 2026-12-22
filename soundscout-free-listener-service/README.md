# SoundScout Supabase Listener Integration

Included:
- `supabase/functions/artist-listeners/index.ts` — authenticated Edge Function
- `supabase/migrations/202612230001_artist_listener_counts.sql` — cache table and RLS
- `LOVABLE_INTEGRATION_PROMPT.md` — paste into Lovable to wire up frontend

## Configure
Set Supabase function secrets:
- `SCRAPER_API_URL`: HTTPS base URL of your deployed scraper service
- `SCRAPER_API_KEY`: secret API key for scraper
- `SOUNDSCOUT_ORIGIN`: exact website origin, e.g. `https://soundscout.example`

Supabase provides `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` to Edge Functions. Do not expose the service role key in the frontend.

## Deploy
1. Apply the SQL migration in Supabase SQL Editor or through your migration workflow.
2. Deploy function with JWT verification enabled:
   `supabase functions deploy artist-listeners`
3. Configure secrets in Supabase:
   `supabase secrets set SCRAPER_API_URL=https://your-scraper-host SCRAPER_API_KEY=... SOUNDSCOUT_ORIGIN=https://your-domain`
4. From authenticated frontend, call:
   ```ts
   const { data, error } = await supabase.functions.invoke("artist-listeners", {
     body: { artist_ids: artistIds },
   });
   ```
5. Paste `LOVABLE_INTEGRATION_PROMPT.md` into Lovable.

## Security / caveats
- Edge Function checks the Supabase user session and validates IDs.
- API key and service-role key are server-only.
- Table RLS permits authenticated reads, but no direct client writes.
- Function batches up to 10 IDs and refreshes cached values older than 6 hours.
- Null count is explicitly unavailable, not zero.
- This still depends on the separate scraper's live HTML parser. It is experimental, may break or be blocked, and may violate Spotify's terms. Confirm policy and live extraction before production use.
- CORS origin is set from `SOUNDSCOUT_ORIGIN`; set it to the exact deployed site origin.
