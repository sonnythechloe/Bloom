-- BLOOM schema reference, 2026-12-14. Existing project: DO NOT RUN.
-- Reconstructed from the original table definitions and current control functions.
-- No private key, code hash, sensor data or active lamp command included.
-- For a fresh project only. Configure a new private exhibition code separately.
begin;
create table if not exists public.lumen_state (
  id integer primary key check (id = 1),
  payload jsonb not null default '{}'::jsonb
);
create table if not exists public.lumen_command (
  id integer primary key check (id = 1),
  request_id uuid not null,
  desired_on boolean not null,
  requested_at timestamptz not null default now()
);
create table if not exists public.lumen_control_secret (
  id integer primary key check (id = 1),
  code_hash text not null
);
alter table public.lumen_state enable row level security;
alter table public.lumen_command enable row level security;
alter table public.lumen_control_secret enable row level security;
revoke all on public.lumen_state, public.lumen_command, public.lumen_control_secret from public, anon, authenticated;
grant select on public.lumen_state to anon, authenticated;
grant select, insert, update on public.lumen_state to service_role;
grant select on public.lumen_command to service_role;
drop policy if exists lumen_public_read on public.lumen_state;
create policy lumen_public_read on public.lumen_state for select to anon, authenticated using (true);

create schema if not exists bloom_private;
revoke all on schema bloom_private from public, anon, authenticated;
grant usage on schema bloom_private to anon, authenticated;
create table if not exists bloom_private.exhibition_access (
 id integer primary key check (id=1), open_until timestamptz not null
);
alter table bloom_private.exhibition_access enable row level security;
revoke all on bloom_private.exhibition_access from public, anon, authenticated;
insert into bloom_private.exhibition_access(id,open_until)
values(1,'2027-01-18 00:00:00+09'::timestamptz)
on conflict(id) do update set open_until=excluded.open_until;
create or replace function bloom_private.request_with_code(p_on boolean,p_code text)
returns uuid language plpgsql security definer set search_path = '' as $function$
declare v_id uuid := gen_random_uuid();
declare exhibition boolean := false;
begin
 if p_on is null then raise exception 'Invalid lamp state'; end if;
 if p_code = '' then
   select exists(select 1 from bloom_private.exhibition_access where id=1 and open_until > clock_timestamp()) into exhibition;
   if not exhibition then raise exception 'Exhibition control is closed'; end if;
 elsif p_code is null or length(p_code) <> 32 or not exists (
 select 1 from public.lumen_control_secret
 where id=1 and code_hash=encode(sha256(convert_to(p_code,'UTF8')),'hex')
 ) then raise exception 'Invalid exhibition access code'; end if;
 insert into public.lumen_command as c (id,request_id,desired_on,requested_at)
 values (1,v_id,p_on,clock_timestamp())
 on conflict(id) do update set request_id=excluded.request_id,
 desired_on=excluded.desired_on,requested_at=excluded.requested_at
 where c.requested_at < clock_timestamp() - (case when exhibition then interval '1 second' else interval '0.4 seconds' end);
 if not found then raise exception 'Please try again shortly'; end if;
 return v_id;
end; $function$;
revoke all on function bloom_private.request_with_code(boolean,text) from public, anon, authenticated;
grant execute on function bloom_private.request_with_code(boolean,text) to anon, authenticated;
create or replace function public.lumen_request(p_on boolean,p_code text)
returns uuid language sql security invoker set search_path = '' as $function$
 select bloom_private.request_with_code(p_on,p_code);
$function$;
revoke all on function public.lumen_request(boolean,text) from public, anon, authenticated;
grant execute on function public.lumen_request(boolean,text) to anon, authenticated;
commit;
-- Fresh project only: set up a new private 32-character code separately.
-- The existing project already has its code; never rerun initialization to restore a local folder.
