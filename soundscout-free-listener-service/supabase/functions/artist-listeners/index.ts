// Supabase Edge Function: artist-listeners
// Deploy with Supabase JWT verification enabled.
// Secrets required:
//   SCRAPER_API_URL = private scraper API base URL, e.g. https://scraper.example.com
//   SCRAPER_API_KEY = scraper API key
//   SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are provided by Supabase.
//
// Frontend should call this function using supabase.functions.invoke(...).
// Do not expose the scraper key or service-role key in client code.

import { createClient } from "https://esm.sh/@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!;
const SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
const SCRAPER_API_URL = Deno.env.get("SCRAPER_API_URL");
const SCRAPER_API_KEY = Deno.env.get("SCRAPER_API_KEY");

const supabaseAdmin = createClient(SUPABASE_URL, SERVICE_ROLE_KEY, {
  auth: { persistSession: false, autoRefreshToken: false },
});

const ID_RE = /^[A-Za-z0-9]{22}$/;
const MAX_BATCH = 10;

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") {
    return new Response("ok", { headers: corsHeaders() });
  }
  if (req.method !== "POST") {
    return json({ error: "POST required" }, 405);
  }
  if (!SCRAPER_API_URL || !SCRAPER_API_KEY) {
    return json({ error: "Scraper API secrets are not configured" }, 503);
  }

  // Supabase's gateway verifies the caller's JWT when this function is deployed
  // with --no-verify-jwt omitted (the default). This also checks the bearer token
  // explicitly by resolving the user through Supabase Auth.
  const authHeader = req.headers.get("Authorization");
  if (!authHeader?.startsWith("Bearer ")) {
    return json({ error: "Authentication required" }, 401);
  }
  const userClient = createClient(SUPABASE_URL, Deno.env.get("SUPABASE_ANON_KEY") ?? "", {
    global: { headers: { Authorization: authHeader } },
    auth: { persistSession: false, autoRefreshToken: false },
  });
  const { data: userData, error: authError } = await userClient.auth.getUser();
  if (authError || !userData.user) return json({ error: "Invalid session" }, 401);

  let body: unknown;
  try { body = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  const artistIds = (body as { artist_ids?: unknown })?.artist_ids;
  if (!Array.isArray(artistIds) || artistIds.length < 1 || artistIds.length > MAX_BATCH ||
      !artistIds.every((id) => typeof id === "string" && ID_RE.test(id))) {
    return json({ error: `artist_ids must be 1-${MAX_BATCH} valid 22-character Spotify artist IDs` }, 422);
  }
  const uniqueIds = [...new Set(artistIds as string[])];

  // Use cached DB rows first; refresh missing/stale values (default 6h).
  const freshnessHours = 6;
  const cutoff = new Date(Date.now() - freshnessHours * 60 * 60 * 1000).toISOString();
  const { data: cached, error: readError } = await supabaseAdmin
    .from("artist_listener_counts")
    .select("spotify_artist_id,artist_name,monthly_listeners,listener_count_available,checked_at,source")
    .in("spotify_artist_id", uniqueIds)
    .gte("checked_at", cutoff);

  if (readError) return json({ error: "Database read failed" }, 500);
  const fresh = new Set((cached ?? []).map((r) => r.spotify_artist_id));
  const staleIds = uniqueIds.filter((id) => !fresh.has(id));
  let refreshed: Record<string, unknown>[] = [];

  if (staleIds.length) {
    let scraperResponse: Response;
    try {
      scraperResponse = await fetch(`${SCRAPER_API_URL.replace(/\/$/, "")}/v1/artists/listeners`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-API-Key": SCRAPER_API_KEY,
        },
        body: JSON.stringify({ artist_ids: staleIds }),
        signal: AbortSignal.timeout(15000),
      });
    } catch {
      return json({ error: "Scraper service unavailable" }, 502);
    }
    if (!scraperResponse.ok) {
      return json({ error: `Scraper returned HTTP ${scraperResponse.status}` }, 502);
    }
    let scraperBody: { results?: unknown };
    try { scraperBody = await scraperResponse.json(); } catch {
      return json({ error: "Scraper returned invalid JSON" }, 502);
    }
    if (!Array.isArray(scraperBody.results)) return json({ error: "Unexpected scraper response" }, 502);

    const now = new Date().toISOString();
    refreshed = scraperBody.results
      .filter((r: any) => r && typeof r.artist_id === "string" && staleIds.includes(r.artist_id))
      .map((r: any) => ({
        spotify_artist_id: r.artist_id,
        artist_name: typeof r.artist_name === "string" ? r.artist_name.slice(0, 300) : null,
        monthly_listeners: Number.isSafeInteger(r.monthly_listeners) && r.monthly_listeners >= 0
          ? r.monthly_listeners : null,
        listener_count_available: Number.isSafeInteger(r.monthly_listeners) && r.monthly_listeners >= 0,
        checked_at: now,
        source: "spotify_public_page_scraper",
      }));

    if (refreshed.length) {
      const { error: writeError } = await supabaseAdmin
        .from("artist_listener_counts")
        .upsert(refreshed, { onConflict: "spotify_artist_id" });
      if (writeError) return json({ error: "Database update failed" }, 500);
    }
  }

  const merged = new Map<string, any>();
  for (const row of (cached ?? [])) merged.set(row.spotify_artist_id, row);
  for (const row of refreshed) merged.set(row.spotify_artist_id, row);

  return json({
    results: uniqueIds.map((id) => merged.get(id) ?? {
      spotify_artist_id: id,
      artist_name: null,
      monthly_listeners: null,
      listener_count_available: false,
      checked_at: null,
      source: "spotify_public_page_scraper",
    }),
    note: "Scraped public-page data is experimental. Null means unavailable, not zero.",
  });
});

function corsHeaders() {
  // For browser deployments, restrict Access-Control-Allow-Origin to your exact
  // SoundScout domain. Supabase's authenticated function endpoint is preferable.
  return {
    "Access-Control-Allow-Origin": Deno.env.get("SOUNDSCOUT_ORIGIN") ?? "https://your-soundscout-domain.example",
    "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Vary": "Origin",
  };
}
function json(data: unknown, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { ...corsHeaders(), "Content-Type": "application/json; charset=utf-8" },
  });
}
