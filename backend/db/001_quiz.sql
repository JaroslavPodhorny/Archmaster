-- Quiz generator: problems, their solutions, students and their attempts.
-- Applied with: uv run --project backend python backend/try_bank.py migrate
-- Safe to run again (everything is "if not exists").
--
-- Only the backend talks to these tables, through a direct Postgres connection.
-- Row level security is on with no policies, so Supabase's public REST API
-- (the anon key a browser would hold) can neither read nor write them.

create table if not exists topics (
    id         text primary key,            -- the id in analysis/data/m9_mapa.md, e.g. 'procenta'
    name       text not null,
    area       smallint not null check (area between 1 and 4)
);

create table if not exists problems (
    id          uuid primary key default gen_random_uuid(),
    topic_id    text not null references topics (id),  -- the topic it was generated for
    topics      text[] not null default '{}',          -- every topic it practises, main first
    statement   text not null,                         -- Czech, maths in LaTeX between $…$
    answer_type text not null check (answer_type in ('number', 'expression', 'text', 'choice')),
    options     jsonb,                                 -- choice only: the options A–E
    answer      text not null,                         -- choice: the letter
    source      text not null default 'generated',
    model       text,                                  -- which model wrote it
    created_at  timestamptz not null default now()
);
create index if not exists problems_topic on problems (topic_id);

create table if not exists solutions (
    id                uuid primary key default gen_random_uuid(),
    problem_id        uuid not null references problems (id) on delete cascade,
    short_explanation text not null,                   -- the key idea in one sentence
    worked_solution   text not null,                   -- what to understand, the steps, the check
    model             text,
    created_at        timestamptz not null default now()
);
create index if not exists solutions_problem on solutions (problem_id);

create table if not exists students (
    id           uuid primary key default gen_random_uuid(),
    display_name text not null,
    created_at   timestamptz not null default now()
);

create table if not exists attempts (
    id              uuid primary key default gen_random_uuid(),
    student_id      uuid not null references students (id) on delete cascade,
    problem_id      uuid not null references problems (id) on delete cascade,
    answer          text not null,
    correct         boolean not null,
    solution_viewed boolean not null default false,   -- opened the solution before answering
    seconds         integer,
    created_at      timestamptz not null default now()
);
create index if not exists attempts_student on attempts (student_id, created_at);

-- Progress per student and topic, computed from the attempts (every topic a problem practises counts).
-- security_invoker: the view obeys the tables' row level security instead of bypassing it.
create or replace view topic_progress with (security_invoker = true) as
select a.student_id,
       t.topic_id,
       count(*)                                  as attempts,
       count(*) filter (where a.correct)         as correct,
       max(a.created_at)                         as last_attempt
from attempts a
join problems p on p.id = a.problem_id
cross join lateral unnest(p.topics) as t(topic_id)
group by a.student_id, t.topic_id;

alter table topics    enable row level security;
alter table problems  enable row level security;
alter table solutions enable row level security;
alter table students  enable row level security;
alter table attempts  enable row level security;
