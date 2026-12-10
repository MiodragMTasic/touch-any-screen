-- Touch Any Screen: accounts own laptops; a phone joins a laptop's session by scanning a QR code.
create table if not exists public.sessions (
  id uuid primary key default gen_random_uuid(),
  owner uuid not null references auth.users(id) on delete cascade,
  pair_code text not null unique,
  screen_w int, screen_h int,
  homography jsonb,          -- camera px -> screen px, saved after calibration
  tap_offset jsonb,          -- per-user tap bias from the seven-tap calibration
  created_at timestamptz default now()
);
alter table public.sessions enable row level security;
create policy "owner reads own sessions" on public.sessions for select using (auth.uid() = owner);
create policy "owner creates sessions" on public.sessions for insert with check (auth.uid() = owner);
create policy "owner updates sessions" on public.sessions for update using (auth.uid() = owner);
