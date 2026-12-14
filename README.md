# 🤖 Agent Task Runner

[![CI](https://github.com/Vinci-da-Gama/agent-task-runner/actions/workflows/ci.yml/badge.svg)](https://github.com/Vinci-da-Gama/agent-task-runner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Give an AI agent a task like “summarise these URLs” and watch every step live in the browser —
with token usage and estimated cost per task.

![screenshot](docs/screenshot.png)

> 📸 Screenshot from a local run with a stubbed Claude client (no real API calls to produce it).

## ✨ What it does

- 🧠 **Claude tool-use loop** (Python): Claude asks for `fetch_url`, the backend runs it and sends the
  text back — max 6 steps, tool errors go back to the model instead of crashing.
- 🔌 **Live progress over WebSocket**: every step is pushed to the page as it happens.
- ♻️ **Refresh-safe**: tasks run in the background; every event has a `seq` and is stored in Supabase,
  so a refreshed page sends `task_id` + `last_seq` and only the missed events are replayed.
- 💰 **Token transparency**: per-step input/output tokens and estimated USD cost on the page.
- 🗄️ **Supabase Postgres** with Row Level Security on (`tasks`, `task_events`).
- ♿ **WCAG 2.2 AA basics**: labelled input, full keyboard use, visible focus, `role="status"`
  announcements, ≥24px targets; axe-core checks in CI.
- ✅ **Tests + CI**: 36 pytest (fake Claude, no API calls), 13 Vitest incl. 3 axe accessibility
  tests; ruff, mypy, tsc, eslint, prettier in GitHub Actions.

## 🏗 How it works

```mermaid
flowchart LR
  U["👤 Browser<br/>Next.js :3000"] -- "WS /ws" --> B["⚙️ FastAPI :8000"]
  B --> A["🧠 Claude tool-use loop<br/>max 6 steps"]
  A -- "tool_use" --> T["🌐 fetch_url"]
  T -- "tool_result" --> A
  B --> R["📋 Run + seq events"]
  R -- save --> DB[("🗄️ Supabase Postgres<br/>tasks · task_events · RLS")]
  U -. "refresh → task_id + last_seq" .-> B
```

## 🧰 Stack

| 🧩 layer | 🔧 tech |
|---|---|
| 🎨 frontend | Next.js 16 (App Router) · TypeScript · Tailwind · Vitest · axe-core |
| ⚙️ backend | Python 3.12 · FastAPI · WebSockets · pydantic · Anthropic SDK (`claude-opus-5-5`) |
| 🗄️ data | Supabase Postgres (`tasks`, `task_events`) with RLS |
| 🤖 automation | GitHub Actions (pytest · ruff · mypy · vitest · tsc · eslint · prettier) · Dependabot · pre-commit |

## 🚀 Run locally

All keys live in **one file at the repo root**: `.env` (template `.env.example`, git-ignored).
The backend reads it through `backend/app/config.py`; the frontend reads only the two
non-secret values (`NEXT_PUBLIC_WS_URL`, `API_URL`).

```bash
cp .env.example .env    # fill ANTHROPIC_API_KEY, SUPABASE_URL, SUPABASE_SECRET_KEY

cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev    # http://localhost:3000
```

Database schema: `supabase/schema.sql` (run it in the Supabase SQL editor).
Without Supabase the backend still runs (persistence skipped); without `ANTHROPIC_API_KEY`
the page shows a clear error instead of hanging.

## 🔐 Secrets in CI

- The default CI (`ci.yml`) needs **no secrets** — tests use a fake Claude client.
- Real key in Actions? Put it in **Repository secrets** (`ANTHROPIC_API_KEY`), never in the repo.
- `.github/workflows/claude-smoke.yml` is manual-only (`workflow_dispatch`) and passes the secret
  to a single step via `env:`; `ci.yml` runs with `permissions: contents: read`.

## 🧪 Tests & checks

| ✅ command | what it checks |
|---|---|
| `cd backend && python -m pytest -q` | 36 backend tests |
| `cd backend && ruff check . && ruff format --check . && mypy app` | Python lint · format · types |
| `cd frontend && npm test` | 13 Vitest tests incl. axe accessibility |
| `cd frontend && npm run typecheck && npm run lint && npm run format:check` | TypeScript · ESLint · Prettier |
| `cd frontend && npm run build` | production build |

CI triggers only on `push` to `main` (i.e. when a feature branch is merged) or manual dispatch.
`main` is protected (no deletions, no force pushes except repository admins).

## 💰 Token efficiency

- 🔪 `fetch_url` keeps the first 2500 chars, drops `script`/`style`/`noscript`, collapses whitespace.
- 🧠 `effort: "low"`, `max_tokens: 1500`, at most 6 loop steps.
- ♻️ The same URL is fetched once per task; `stop_reason == "max_tokens"` raises instead of returning half an answer.
- 📊 Every step reports `usage` so cost is visible (input $4 / output $20 per million tokens).

## ⚠️ Known limits

- 🚫 Not deployed; runs locally only.
- 🧵 Running tasks live in one process's memory: a restart stops running tasks (saved events can
  still be replayed); multiple instances would need a shared channel (e.g. Redis pub/sub).
- 👤 No login; RLS blocks public access, but per-user policies need Supabase Auth.
- ♿ Accessibility: automated axe-core checks + manual keyboard/VoiceOver pass, not a full WCAG audit.

## 📄 License

MIT — see [LICENSE](LICENSE). Personal practice project, built with Claude Code as a coding assistant.
