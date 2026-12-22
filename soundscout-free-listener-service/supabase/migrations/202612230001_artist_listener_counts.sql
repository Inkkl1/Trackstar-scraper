-- SoundScout listener-count cache
create table if not exists public.artist_listener_counts (
  spotify_artist_id text primary key
    check (spotify_artist_id ~ '^[A-Za-z0-9]{22}$'),
  artist_name text,
  monthly_listeners bigint null check (monthly_listeners is null or monthly_listeners >= 0),
  listener_count_available boolean not null default false,
  checked_at timestamptz,
  source text not null default 'spotify_public_page_scraper',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  constraint availability_matches_count check (
    (listener_count_available = true and monthly_listeners is not null)
    or (listener_count_available = false and monthly_listeners is null)
  )
);

create index if not exists artist_listener_counts_checked_at_idx
  on public.artist_listener_counts (checked_at desc);

alter table public.artist_listener_counts enable row level security;

-- Signed-in users can read cached data. No client write policy is granted.
drop policy if exists "Authenticated users can read listener counts"
  on public.artist_listener_counts;
create policy "Authenticated users can read listener counts"
  on public.artist_listener_counts
  for select to authenticated using (true);

-- Only trusted server-side code using the service role should write.
revoke insert, update, delete on public.artist_listener_counts from anon, authenticated;
grant select on public.artist_listener_counts to authenticated;

create or replace function public.set_artist_listener_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists artist_listener_counts_updated_at
  on public.artist_listener_counts;
create trigger artist_listener_counts_updated_at
before update on public.artist_listener_counts
for each row execute function public.set_artist_listener_updated_at();
