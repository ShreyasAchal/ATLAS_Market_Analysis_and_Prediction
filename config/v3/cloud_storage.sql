-- Applied through Supabase migrations. Does not change atlas_v3.records roles.
-- Membership is provisioned by the project owner, never by the application.
create table public.atlas_cloud_access (
  user_id uuid primary key references auth.users(id) on delete cascade,
  access_role text not null check (access_role in ('reader','admin'))
);
alter table public.atlas_cloud_access enable row level security;
revoke all on public.atlas_cloud_access from anon, authenticated;
grant select on public.atlas_cloud_access to authenticated;
create policy cloud_own_membership on public.atlas_cloud_access for select to authenticated
  using (user_id=(select auth.uid()));

create table public.atlas_cloud_releases (
  revision uuid primary key,
  object_path text not null unique check (object_path='v3/releases/'||revision::text||'.zip'),
  sha256 text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  byte_size bigint not null check (byte_size>0 and byte_size<=50331648),
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  operation text not null check (length(operation)<100)
);
alter table public.atlas_cloud_releases enable row level security;
revoke all on public.atlas_cloud_releases from anon, authenticated;
grant select,insert on public.atlas_cloud_releases to authenticated;
create policy cloud_read_releases on public.atlas_cloud_releases for select to authenticated
  using (exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid())));
create policy cloud_append_releases on public.atlas_cloud_releases for insert to authenticated
  with check (created_by=(select auth.uid()) and exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid()) and access_role='admin'));

create table public.atlas_cloud_head (
  channel text primary key check (channel='primary'),
  revision uuid not null references public.atlas_cloud_releases(revision)
);
alter table public.atlas_cloud_head enable row level security;
revoke all on public.atlas_cloud_head from anon, authenticated;
grant select,insert,update on public.atlas_cloud_head to authenticated;
create policy cloud_read_head on public.atlas_cloud_head for select to authenticated
  using (exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid())));
create policy cloud_create_head on public.atlas_cloud_head for insert to authenticated
  with check (exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid()) and access_role='admin'));
create policy cloud_advance_head on public.atlas_cloud_head for update to authenticated
  using (exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid()) and access_role='admin'))
  with check (exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid()) and access_role='admin'));

-- Immutable objects: INSERT and SELECT only. No upsert, UPDATE or DELETE.
create policy cloud_read_private_releases on storage.objects for select to authenticated
  using (bucket_id='atlas-v3-private' and name ~ '^v3/releases/[0-9a-f-]{36}\.zip$'
    and exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid())));
create policy cloud_append_private_releases on storage.objects for insert to authenticated
  with check (bucket_id='atlas-v3-private' and name ~ '^v3/releases/[0-9a-f-]{36}\.zip$'
    and exists(select 1 from public.atlas_cloud_access where user_id=(select auth.uid()) and access_role='admin'));
