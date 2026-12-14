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

-- 打开行级安全（RLS）。不写任何 policy = 前端用公开 key 读不到也写不了。
-- 后端用 secret key，会绕过 RLS，所以只有后端能读写。
alter table public.tasks enable row level security;
