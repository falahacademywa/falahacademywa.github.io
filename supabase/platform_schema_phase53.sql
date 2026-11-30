-- ================================================================
-- FALAH ACADEMY PLATFORM — Phase 53 (President 2026-11-30): one click onboards a new student
--
-- Admin -> Admissions -> Accept -> Enroll (now with "First day" and "Fees start") does, by itself:
--   1. the enrollment, fee plan, parents and emergency contact (accept_applicant, unchanged)
--   2. queues an "onboarding" row; the GitHub job "Onboard new students" (every 10 minutes, prod
--      only; scripts/onboard.py) then
--        - creates the parent's portal login (random temporary password, "change at first
--          sign-in") or links the existing one (a sibling's parent), as father + primary contact
--        - makes the welcome package (scripts/welcome_package.py: welcome letter, portal login
--          letter, supply list, orientation guide, the three pre-filled paper forms, print PDF)
--          and stores it in the private bucket "admission-packages"
--        - onboarding_finish(): the Office Staff task "hand over the package, collect forms and
--          documents", then an alert to the full admins
--      The other Office Staff task, "add the parents to the WhatsApp groups", is made at once on
--      Accept (President 2026-11-30). One of each per student; both due on the latest school day
--      7-10 days after Accept.
--   3. the Gmail script (onboarding-drafts.gs, school Gmail) makes a DRAFT to the parent with the
--      package attached; nothing is ever sent automatically (President 2026-11-30)
--   4. the President's PC (hourly task) files the package in records/17_Students and adds the
--      login to the credentials workbook; the temporary password is then deleted here.
-- Run in dev AND prod. Re-runnable.
-- ================================================================

create table if not exists public.onboarding (
  id              uuid primary key default gen_random_uuid(),
  student_id      uuid not null unique references public.students (id) on delete cascade,
  applicant_id    uuid references public.applicants (id) on delete set null,
  first_day       date,
  status          text not null default 'queued'
                  check (status in ('queued', 'working', 'package_ready', 'draft_ready', 'failed')),
  attempts        int not null default 0,
  error           text,
  login           text check (login in ('created', 'existing')),
  parent_id       uuid references public.profiles (id) on delete set null,
  files           jsonb not null default '[]'::jsonb,      -- [{name, path, bytes}] in admission-packages
  task_code       text,
  whatsapp_task_code text,                                 -- the second office task (WhatsApp groups)
  draft_id        text,
  queued_at       timestamptz not null default now(),
  package_at      timestamptz,
  draft_at        timestamptz,
  filed_at        timestamptz,                             -- copied into records/ by the PC
  creds_saved_at  timestamptz,                             -- login added to the credentials workbook
  created_by      uuid default auth.uid() references public.profiles (id) on delete set null,
  updated_at      timestamptz not null default now()
);
alter table public.onboarding add column if not exists whatsapp_task_code text;
drop trigger if exists onboarding_touch on public.onboarding;
create trigger onboarding_touch before update on public.onboarding
  for each row execute function public.trg_touch_updated_at();
alter table public.onboarding enable row level security;
drop policy if exists onboarding_admin on public.onboarding;
create policy onboarding_admin on public.onboarding for all using (public.is_admin()) with check (public.is_admin());
drop policy if exists onboarding_staff_view on public.onboarding;
create policy onboarding_staff_view on public.onboarding for select
  using (public.can_view('students') or public.can_view('admissions'));
revoke all on public.onboarding from anon;
grant select, insert, update on public.onboarding to authenticated;

-- the temporary password, until the PC has put it in the credentials workbook: service role only
create table if not exists public.onboarding_secrets (
  onboarding_id  uuid primary key references public.onboarding (id) on delete cascade,
  temp_password  text not null,
  created_at     timestamptz not null default now()
);
alter table public.onboarding_secrets enable row level security;   -- no policies: nobody but the service role
revoke all on public.onboarding_secrets from anon, authenticated;

-- private buckets: the finished packages (admins and staff who see students), the templates (service role)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('admission-packages', 'admission-packages', false, 26214400, array['application/pdf'])
on conflict (id) do update set public = false;
insert into storage.buckets (id, name, public, file_size_limit)
values ('onboarding-assets', 'onboarding-assets', false, 26214400)
on conflict (id) do update set public = false;
drop policy if exists admission_packages_view on storage.objects;
create policy admission_packages_view on storage.objects for select to authenticated
  using (bucket_id = 'admission-packages' and (public.is_admin() or public.can_view('students')));

-- due date of the office task: the latest school day 7-10 days after p_from (holidays skipped);
-- if that window has none, the first school day after it
create or replace function public.onboarding_due(p_from date)
returns date language plpgsql stable security definer set search_path = public as $$
declare d date := p_from + 10; i int := 0;
begin
  while d >= p_from + 7 loop
    if public.is_school_day(d) then return d; end if;
    d := d - 1;
  end loop;
  d := p_from + 11;
  while not public.is_school_day(d) and i < 60 loop d := d + 1; i := i + 1; end loop;
  return d;
end; $$;

-- one office task for a student's onboarding: 'whatsapp' (made at Accept: add the parents to the WhatsApp
-- groups) or 'package' (made when the package exists: hand it over, collect forms and documents). Office Staff,
-- due on the latest school day 7-10 days after Accept. Made once per student; returns the task number.
create or replace function public.onboarding_task(p_id uuid, p_kind text)
returns text language plpgsql security definer set search_path = public as $$
declare o record; sno int; g text; who_id uuid; who_name text; who_title text; who_label text; no int; due date; t text;
begin
  select * into o from public.onboarding where id = p_id for update;
  if not found then return null; end if;
  if p_kind = 'package' and o.task_code is not null then return o.task_code; end if;
  if p_kind = 'whatsapp' and o.whatsapp_task_code is not null then return o.whatsapp_task_code; end if;
  select student_no into sno from public.students where id = o.student_id;
  select grade_name into g from public.enrollments where student_id = o.student_id and status = 'active' limit 1;
  due := public.onboarding_due((o.queued_at at time zone 'America/Los_Angeles')::date);
  select p.id, p.full_name, coalesce(nullif(p.title, ''), 'Office Staff') into who_id, who_name, who_title
    from public.profiles p
   where p.role = 'staff' and not coalesce(p.suspended, false) and p.title ilike '%office%'
   order by p.created_at limit 1;
  who_label := coalesce(case when who_name is not null then who_name || ' (' || who_title || ')' end, 'Office Staff');
  t := case p_kind
    when 'package' then
      'Onboard new student ' || sno || ' (' || coalesce(g, 'grade not set') || ')' ||
      coalesce(', first day ' || to_char(o.first_day, 'Dy Mon DD'), '') ||
      ': hand over the welcome package (Students → ' || sno || ' → Admission package; print it from there), ' ||
      'get the three signed paper forms back (medical & allergy, photo consent, contacts) and enter them in the portal, ' ||
      'collect the birth certificate and the immunization record (CIS), and check the parent has signed in to the portal.'
    else
      'Add the parents of new student ' || sno || ' (' || coalesce(g, 'grade not set') || ') to the school WhatsApp groups: ' ||
      'the ' || coalesce(g, '') || ' class teacher group and the announcements group. Both parents'' phone numbers are on ' ||
      'Students → ' || sno || ' → Parents.'
    end;
  no := public.task_no_take();
  insert into public.admin_tasks (code, task_no, is_done, category, task, assigned_to, assigned_user, due_text, due_date,
                                  status, source, notes, created_by, attachments)
  values (no::text, no, false, 'Students & Families', t, who_label, who_id, due::text, due, 'Not started', 'portal',
          'Made automatically when the student was accepted (phase 53).', o.created_by, '[]'::jsonb);
  if p_kind = 'package' then update public.onboarding set task_code = no::text where id = p_id;
  else update public.onboarding set whatsapp_task_code = no::text where id = p_id; end if;
  return no::text;
end; $$;
revoke execute on function public.onboarding_task(uuid, text) from public, anon, authenticated;

-- Accept -> Enroll + queue the onboarding + the WhatsApp-groups task at once (President 2026-11-30).
-- p_fee_start: the month fees begin (default: this month).
create or replace function public.accept_and_onboard(p_applicant uuid, p_monthly_fee numeric default 300,
                                                     p_first_day date default null, p_fee_start date default null)
returns jsonb language plpgsql security definer set search_path = public as $$
declare r jsonb; sid uuid; oid uuid; wa text;
begin
  r := public.accept_applicant(p_applicant, p_monthly_fee);          -- checks the admissions permission
  sid := (r ->> 'student_id')::uuid;
  if sid is null then return r; end if;
  if p_fee_start is not null and coalesce((r ->> 'already_accepted')::boolean, false) = false then
    update public.fee_plans f set start_date = date_trunc('month', p_fee_start)::date
      from public.enrollments e
     where e.id = f.enrollment_id and e.student_id = sid and e.status = 'active';
  end if;
  insert into public.onboarding (student_id, applicant_id, first_day)
  values (sid, p_applicant, p_first_day)
  on conflict (student_id) do update set first_day = coalesce(excluded.first_day, public.onboarding.first_day)
  returning id into oid;
  wa := public.onboarding_task(oid, 'whatsapp');
  return r || jsonb_build_object('onboarding', 'queued', 'whatsapp_task', wa);
end; $$;
revoke execute on function public.accept_and_onboard(uuid, numeric, date, date) from public, anon;
grant execute on function public.accept_and_onboard(uuid, numeric, date, date) to authenticated;

-- the job claims one queued row (so two runs never build the same package)
create or replace function public.onboarding_claim()
returns uuid language plpgsql security definer set search_path = public as $$
declare oid uuid;
begin
  if coalesce(auth.role(), '') <> 'service_role' then raise exception 'service role only'; end if;
  update public.onboarding set status = 'working', attempts = attempts + 1, error = null
   where id = (select id from public.onboarding
                where status = 'queued' or (status = 'working' and updated_at < now() - interval '30 minutes')
                order by queued_at limit 1 for update skip locked)
  returning id into oid;
  return oid;
end; $$;
revoke execute on function public.onboarding_claim() from public, anon, authenticated;

-- package made: record it, make the package task (the WhatsApp one exists since Accept), tell the full admins
create or replace function public.onboarding_finish(p_id uuid, p_files jsonb, p_login text, p_parent uuid)
returns jsonb language plpgsql security definer set search_path = public as $$
declare o record; sno int; sid uuid; t1 text; t2 text; due date;
begin
  if coalesce(auth.role(), '') <> 'service_role' then raise exception 'service role only'; end if;
  t1 := public.onboarding_task(p_id, 'package');
  t2 := public.onboarding_task(p_id, 'whatsapp');               -- only if Accept did not make it
  select * into o from public.onboarding where id = p_id;
  select id, student_no into sid, sno from public.students where id = o.student_id;
  due := public.onboarding_due((o.queued_at at time zone 'America/Los_Angeles')::date);
  update public.onboarding
     set files = coalesce(p_files, '[]'::jsonb), login = p_login, parent_id = p_parent,
         status = 'package_ready', package_at = now(), error = null
   where id = p_id;
  perform public.alert_admins('New student ' || sno || ': welcome package ready',
    case p_login when 'created' then 'Parent login created; ' when 'existing' then 'Parent already had a login (linked); ' else '' end ||
    'package made; office tasks #' || t1 || ' (package, forms) and #' || t2 || ' (WhatsApp groups), both due ' || to_char(due, 'Dy Mon DD') ||
    '. A Gmail draft to the parent follows within about 10 minutes — nothing is sent until you send it.',
    '/admin/students/' || sid, 'info', true);
  return jsonb_build_object('task', t1, 'whatsapp_task', t2);
end; $$;
revoke execute on function public.onboarding_finish(uuid, jsonb, text, uuid) from public, anon, authenticated;

create or replace function public.onboarding_fail(p_id uuid, p_error text)
returns void language plpgsql security definer set search_path = public as $$
declare sno int; sid uuid;
begin
  if coalesce(auth.role(), '') <> 'service_role' then raise exception 'service role only'; end if;
  update public.onboarding set status = 'failed', error = left(p_error, 1000) where id = p_id returning student_id into sid;
  select student_no into sno from public.students where id = sid;
  perform public.alert_admins('Onboarding needs attention: student ' || sno,
    left(p_error, 300) || ' — open the student, Admission package, and press Try again (or ask Claude).',
    '/admin/students/' || sid, 'important', true);
end; $$;
revoke execute on function public.onboarding_fail(uuid, text) from public, anon, authenticated;

-- the Gmail script made the draft
create or replace function public.onboarding_draft_done(p_id uuid, p_draft text)
returns void language plpgsql security definer set search_path = public as $$
declare sno int; sid uuid;
begin
  if coalesce(auth.role(), '') <> 'service_role' then raise exception 'service role only'; end if;
  update public.onboarding set draft_id = p_draft, draft_at = now(), status = 'draft_ready'
   where id = p_id and status = 'package_ready' returning student_id into sid;
  if sid is null then return; end if;
  select student_no into sno from public.students where id = sid;
  perform public.alert_admins('Gmail draft ready: welcome package for student ' || sno,
    'Open the school Gmail → Drafts, check the e-mail and its attachments, then press Send.',
    '/admin/students/' || sid, 'info', true);
end; $$;
revoke execute on function public.onboarding_draft_done(uuid, text) from public, anon, authenticated;

-- the PC filed the package (and, when it could, saved the login in the workbook: then the password goes)
create or replace function public.onboarding_filed(p_id uuid, p_creds_saved boolean)
returns void language plpgsql security definer set search_path = public as $$
begin
  if coalesce(auth.role(), '') <> 'service_role' then raise exception 'service role only'; end if;
  update public.onboarding set filed_at = coalesce(filed_at, now()),
         creds_saved_at = case when p_creds_saved then coalesce(creds_saved_at, now()) else creds_saved_at end
   where id = p_id;
  if p_creds_saved then delete from public.onboarding_secrets where onboarding_id = p_id; end if;
end; $$;
revoke execute on function public.onboarding_filed(uuid, boolean) from public, anon, authenticated;

-- "Try again" on the student profile (full admins)
create or replace function public.onboarding_retry(p_student uuid)
returns void language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'full admins only'; end if;
  update public.onboarding set status = 'queued', error = null
   where student_id = p_student and status in ('failed', 'working');
end; $$;
revoke execute on function public.onboarding_retry(uuid) from public, anon;
grant execute on function public.onboarding_retry(uuid) to authenticated;

-- check: 6 rows
select 'onboarding table' as item, case when to_regclass('public.onboarding') is not null then 'yes' else 'NO' end as value
union all select 'buckets', (select count(*)::text from storage.buckets where id in ('admission-packages', 'onboarding-assets'))
union all select 'whatsapp task column', case when exists (select 1 from information_schema.columns
           where table_schema = 'public' and table_name = 'onboarding' and column_name = 'whatsapp_task_code') then 'yes' else 'NO' end
union all select 'accept_and_onboard', case when to_regprocedure('public.accept_and_onboard(uuid,numeric,date,date)') is not null then 'yes' else 'NO' end
union all select 'due if accepted Mon 2026-11-30', public.onboarding_due(date '2026-11-30')::text
union all select 'due if accepted Fri 2026-12-04', public.onboarding_due(date '2026-12-04')::text;
