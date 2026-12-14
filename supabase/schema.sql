create table if not exists public.tasks (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  prompt text not null,
  status text not null check (status in ('done', 'failed')),
  result text,
  input_tokens int not null default 0,
  output_tokens int not null default 0,
  steps jsonb not null default '[]'::jsonb
);

-- Enable row level security (RLS). No policy = a public key can neither read nor write.
-- The backend uses the secret key, which bypasses RLS, so only the backend can read/write.
alter table public.tasks enable row level security;

create table if not exists public.task_events (
  task_id uuid not null,
  seq int not null,               -- event sequence number: 1, 2, 3 ...
  event jsonb not null,           -- event payload
  created_at timestamptz not null default now(),
  primary key (task_id, seq)      -- one row per sequence number per task
);

alter table public.task_events enable row level security;  -- backend only, same as above
