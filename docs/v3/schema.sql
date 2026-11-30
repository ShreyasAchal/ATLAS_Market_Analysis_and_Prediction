-- V3 isolated development schema. No public access and no service-role worker.
create schema if not exists atlas_v3;
do $$ begin
 if not exists(select 1 from pg_roles where rolname='atlas_v3_reader') then create role atlas_v3_reader nologin; end if;
 if not exists(select 1 from pg_roles where rolname='atlas_v3_worker') then create role atlas_v3_worker nologin; end if;
 if not exists(select 1 from pg_roles where rolname='atlas_v3_curator') then create role atlas_v3_curator nologin; end if;
end $$;
create table atlas_v3.records (
 id text primary key check(length(id)=64),
 kind text not null check(kind in ('observation','source','baseline','fundamentals','news_weekly','news_article','context','forecast','outcome','configuration','model','diagnostic')),
 logical_key text not null,
 payload jsonb not null,
 created_at timestamptz not null default now(),
 unique(kind,logical_key,id)
);
create index records_kind_created on atlas_v3.records(kind,created_at desc);
alter table atlas_v3.records enable row level security;
grant usage on schema atlas_v3 to atlas_v3_reader,atlas_v3_worker,atlas_v3_curator;
grant select on atlas_v3.records to atlas_v3_reader,atlas_v3_worker,atlas_v3_curator;
grant insert on atlas_v3.records to atlas_v3_worker,atlas_v3_curator;
create policy read_records on atlas_v3.records for select to atlas_v3_reader,atlas_v3_worker,atlas_v3_curator using(true);
create policy worker_append on atlas_v3.records for insert to atlas_v3_worker with check(kind in ('news_weekly','news_article','diagnostic'));
create policy curator_append on atlas_v3.records for insert to atlas_v3_curator with check(true);
revoke all on schema atlas_v3 from public,anon,authenticated;
revoke all on atlas_v3.records from public,anon,authenticated;
-- Private object storage; only trusted administrator paths may upload.
insert into storage.buckets(id,name,public,file_size_limit) values ('atlas-v3-private','atlas-v3-private',false,52428800) on conflict(id) do nothing;
-- Administrator may assume scoped roles to verify their actual RLS behaviour.
grant atlas_v3_reader,atlas_v3_worker,atlas_v3_curator to postgres;
