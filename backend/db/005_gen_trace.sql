-- The generator's trace: every run, every problem it produced (drafts included) and every step
-- (AI calls and code checks), plus variant experiments and blind ratings (generator_design.md §4.9,
-- generator_design/02 §A5). Written by backend/core/generator/trace.py. Safe to run again.

create table if not exists gen_experiments (
    id         uuid primary key default gen_random_uuid(),
    name       text not null,
    created_at timestamptz not null default now(),
    requests   jsonb not null,            -- the fixed list of requests every variant runs on
    variants   jsonb not null,            -- [{name, config}]
    notes      text
);

-- One run: one press of "Vygenerovat", one script call, or one request of an experiment.
create table if not exists gen_runs (
    id                 uuid primary key default gen_random_uuid(),
    created_at         timestamptz not null default now(),
    finished_at        timestamptz,
    trigger            text not null check (trigger in ('page', 'script', 'experiment', 'test')),
    experiment_id      uuid references gen_experiments (id) on delete set null,
    variant            text,               -- e.g. 'baseline'
    topic_id           text references topics (id),
    request            jsonb not null,     -- what code asked for: topic, count, note, ...
    config             jsonb not null,     -- prompt files with their sha, model per step, flags
    git_commit         text,               -- git rev-parse HEAD (+ '-dirty')
    status             text not null default 'running' check (status in ('running', 'done', 'failed')),
    error              text,
    -- sums over the steps (input_tokens is the uncached part; the prompts' size is
    -- input + cache_read + cache_write)
    input_tokens       int,
    output_tokens      int,
    cache_read_tokens  int,
    cache_write_tokens int,
    cost_usd           numeric(10, 4),
    duration_ms        int
);
create index if not exists gen_runs_created on gen_runs (created_at desc);

-- Every problem a run produced, including drafts that were rewritten or rejected.
create table if not exists gen_candidates (
    id         uuid primary key default gen_random_uuid(),
    run_id     uuid not null references gen_runs (id) on delete cascade,
    position   smallint not null,                       -- 1..count within the run
    attempt    smallint not null default 0,             -- 0 = first draft, 1 = after the rewrite
    parent_id  uuid references gen_candidates (id) on delete cascade,  -- the draft a rewrite came from
    problem    jsonb not null,                          -- the generator.PROBLEM_SCHEMA item
    verdict    text check (verdict in ('ok', 'review', 'rejected')),
    reasons    jsonb,                                   -- the failing checks' reasons
    -- the bank problem it was saved as; no foreign key, so that emptying problems
    -- (the tests' truncate) does not need to know about the trace
    problem_id uuid
);
create index if not exists gen_candidates_run on gen_candidates (run_id, position, attempt);

-- Every step: AI calls and code checks alike.
create table if not exists gen_steps (
    id                 uuid primary key default gen_random_uuid(),
    run_id             uuid not null references gen_runs (id) on delete cascade,
    candidate_id       uuid references gen_candidates (id) on delete cascade,  -- null for run-level steps
    seq                int not null,      -- order within the run
    kind               text not null,     -- 'write', 'solve', 'maths', 'scope', 'copy', 'figure', 'rewrite', 'save', ...
    started_at         timestamptz not null default now(),
    duration_ms        int,
    -- AI steps
    prompt_name        text,              -- prompts/<name>.md
    prompt_sha         text,              -- sha256 of the template file
    inputs             jsonb,             -- the values the template was rendered with (for replay)
    system_text        text,              -- exactly as passed to ask()
    prompt_text        text,              -- exactly as passed to ask()
    schema             jsonb,             -- the output schema (for replay)
    schema_sha         text,
    model              text,
    effort             text,
    raw_output         jsonb,             -- the whole CLI reply (result, structured_output, usage, cost)
    input_tokens       int,
    output_tokens      int,
    thinking_tokens    int,               -- part of output_tokens
    cache_read_tokens  int,
    cache_write_tokens int,
    cost_usd           numeric(10, 4),
    -- every step
    output             jsonb,             -- the parsed result
    verdict            text check (verdict in ('pass', 'fail', 'error', 'skip')),
    reasons            jsonb,             -- [{code, message, detail}]
    error              text,
    replay_of          uuid references gen_steps (id) on delete set null
);
create index if not exists gen_steps_run on gen_steps (run_id, seq);
create index if not exists gen_steps_candidate on gen_steps (candidate_id);

-- Blind ratings of candidates (by the owner or an AI judge).
create table if not exists gen_ratings (
    candidate_id   uuid not null references gen_candidates (id) on delete cascade,
    rater          text not null,         -- 'owner', or 'judge:<model>'
    blind_label    text,                  -- what the rater saw ('A' / 'B')
    score          smallint,
    preferred_over uuid references gen_candidates (id) on delete cascade,
    tags           text[],                -- 'wrong-maths', 'off-scope', 'too-easy', 'copy-like', 'bad-figure'
    comment        text,
    created_at     timestamptz not null default now(),
    primary key (candidate_id, rater)
);

-- The bank: what the checks decided, and the run that made the problem.
alter table problems add column if not exists status text not null default 'ok'
    check (status in ('ok', 'review', 'rejected'));
alter table problems add column if not exists run_id uuid references gen_runs (id) on delete set null;

alter table gen_experiments enable row level security;
alter table gen_runs        enable row level security;
alter table gen_candidates  enable row level security;
alter table gen_steps       enable row level security;
alter table gen_ratings     enable row level security;
