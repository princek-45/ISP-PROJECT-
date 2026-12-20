
-- PreFile hosted schema: synthetic demonstration data only. Auth credentials/sessions are managed by Supabase Auth.
create table public.users (
 user_id uuid primary key references auth.users(id) on delete cascade,
 username text not null unique check (username ~ '^[a-z0-9][a-z0-9_-]{2,29}$'),
 name text not null check (length(name) between 1 and 120),
 email text not null unique,
 role text not null default 'customer' check (role in ('customer','officer','legal','signatory','admin')),
 organisation text, created_on timestamptz not null default now()
);
create table public.categories (
 category_id bigint generated always as identity primary key, name text not null unique, description text
);
insert into public.categories(name,description) values ('Section 7: term loan','Synthetic student-project demo; not legal advice.');
create table public.cases (
 case_id uuid primary key default gen_random_uuid(), case_no bigint generated always as identity unique,
 user_id uuid not null unique references public.users(user_id) on delete cascade,
 category_id bigint references public.categories(category_id),
 borrower text, lender text, loan_account text, facility text,
 status text not null default 'open' check (status in ('open','waiting_for_evidence','needs_human','closed')),
 stage text not null default 'upload' check (stage in ('upload','check1','check2','check3','denied','done')),
 received_on timestamptz, report_sent_on timestamptz, updated_on timestamptz not null default now(),
 expected_path text, note text, synthetic boolean not null default true check (synthetic)
);
create table public.case_state (
 case_id uuid primary key references public.cases(case_id) on delete cascade,
 data jsonb not null default '{}'::jsonb check (jsonb_typeof(data)='object'),
 updated timestamptz not null default now()
);
create table public.case_files (
 file_id uuid primary key default gen_random_uuid(), case_id uuid not null references public.cases(case_id) on delete cascade,
 file_name text not null, doc_type text not null check (doc_type in ('loan','sanction','statement','recall','nesl','consent','fee','authority')),
 doc_date date, pages int check(pages > 0), path text not null unique, mime_type text not null,
 byte_size bigint not null check(byte_size > 0 and byte_size <= 20971520), sha256 text not null check(sha256 ~ '^[a-f0-9]{64}$'),
 uploaded_on timestamptz not null default now(), unique(case_id,doc_type)
);
create table public.agent_runs (
 run_id uuid primary key default gen_random_uuid(), case_id uuid not null references public.cases(case_id) on delete cascade,
 status text not null default 'pending' check(status in ('pending','running','complete','failed')),
 overall_result text check(overall_result in ('READY','WARNING','BLOCKER')),
 reader text, results jsonb, created_on timestamptz not null default now(), completed_on timestamptz
);
create unique index agent_runs_single_pending on public.agent_runs(case_id) where status in ('pending','running');
create table public.facts (
 fact_id bigint generated always as identity primary key, case_id uuid not null references public.cases(case_id) on delete cascade,
 run_id uuid references public.agent_runs(run_id) on delete cascade, field text not null, value text,
 source_doc text, page integer check(page > 0), quote text,
 status text not null check(status in ('verified','conflict','missing','UNKNOWN')),
 check(status <> 'verified' or (source_doc is not null and page is not null and quote is not null and value is not null))
);
create table public.reports (
 report_id uuid primary key default gen_random_uuid(), case_id uuid not null references public.cases(case_id) on delete cascade,
 run_id uuid references public.agent_runs(run_id) on delete cascade,
 audience text not null check(audience in ('staff','customer')), generated_on timestamptz not null default now(),
 overall_result text, reader text, report_path text, fact_sheet_path text, results_path text, content jsonb,
 unique(case_id,audience)
);
create table public.problems (
 problem_id bigint generated always as identity primary key, case_id uuid not null references public.cases(case_id) on delete cascade,
 run_id uuid references public.agent_runs(run_id) on delete cascade, agent text not null,
 severity text not null check(severity in ('BLOCKER','WARNING')), field text, what text not null, evidence text, caught_at timestamptz not null default now(), who_fixes text
);
create table public.activity (
 id bigint generated always as identity primary key, case_id uuid not null references public.cases(case_id) on delete cascade,
 actor_id uuid references public.users(user_id) on delete set null, at timestamptz not null default now(), who text not null, text text not null
);
create index facts_case_idx on public.facts(case_id);
create index reports_case_idx on public.reports(case_id);
create index problems_case_idx on public.problems(case_id);
create index activity_case_at_idx on public.activity(case_id,at desc);
create index agent_runs_case_idx on public.agent_runs(case_id,created_on desc);
-- All application data is accessed through the authenticated Edge Function, never direct anonymous browser writes.
alter table public.users enable row level security;
alter table public.categories enable row level security;
alter table public.cases enable row level security;
alter table public.case_state enable row level security;
alter table public.case_files enable row level security;
alter table public.agent_runs enable row level security;
alter table public.facts enable row level security;
alter table public.reports enable row level security;
alter table public.problems enable row level security;
alter table public.activity enable row level security;
revoke all on public.users,public.categories,public.cases,public.case_state,public.case_files,public.agent_runs,public.facts,public.reports,public.problems,public.activity from anon,authenticated;
grant select,insert,update,delete on public.users,public.categories,public.cases,public.case_state,public.case_files,public.agent_runs,public.facts,public.reports,public.problems,public.activity to service_role;
grant usage,select on all sequences in schema public to service_role;
insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values ('prefile-documents','prefile-documents',false,20971520,array['application/pdf','image/png','image/jpeg']);
insert into storage.buckets(id,name,public,file_size_limit,allowed_mime_types)
values ('prefile-reports','prefile-reports',false,20971520,array['application/pdf','application/json']);
