-- Problem bank and quizzes made from it (28 Nov design changed on 5 Dec 2026).
-- Generated problems are stored one by one; a quiz is a list of problems, either drawn
-- from the bank or generated on the spot. Safe to run again.

-- Where a problem was made: 'bank' (generated for the bank; only these are drawn into
-- quizzes from the bank) or 'quiz' (generated with a quiz on the spot).
alter table problems add column if not exists origin text not null default 'quiz'
    check (origin in ('bank', 'quiz'));
-- What the figure check still found wrong after the AI's repair (generator.repair_figures).
alter table problems add column if not exists figure_issues text[];
create index if not exists problems_origin_topic on problems (origin, topic_id);

create table if not exists quizzes (
    id         uuid primary key default gen_random_uuid(),
    kind       text not null check (kind in ('bank', 'generated')),
    topic_id   text not null references topics (id),
    student_id uuid references students (id) on delete set null,  -- who it was made for, if anyone
    created_at timestamptz not null default now()
);
create index if not exists quizzes_created on quizzes (created_at desc);

create table if not exists quiz_problems (
    quiz_id    uuid not null references quizzes (id) on delete cascade,
    position   smallint not null,                                 -- 1, 2, …
    problem_id uuid not null references problems (id) on delete cascade,
    primary key (quiz_id, position)
);

alter table attempts add column if not exists quiz_id uuid references quizzes (id) on delete set null;

alter table quizzes       enable row level security;
alter table quiz_problems enable row level security;
