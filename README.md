# 🤖 Agent Task Runner

[![CI](https://github.com/Vinci-da-Gama/agent-task-runner/actions/workflows/ci.yml/badge.svg)](https://github.com/Vinci-da-Gama/agent-task-runner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

Give an AI agent a task like "summarise these URLs" and watch every step live in the browser —
with token usage and estimated cost per task.

![screenshot](docs/screenshot.png)

*📸 Local run with a stubbed Claude client (no real API calls).*

## ✨ What it does

- 🧠 **Claude tool-use loop**: Claude asks for `fetch_url`, the backend runs it and returns the text — max 6 steps, tool errors go back to the model instead of crashing.
- 🔌 **Live progress over WebSocket**, one event per step.
- ♻️ **Refresh-safe**: tasks run in the background; every event has a `seq` and is stored in Supabase, so a refreshed page sends `task_id` + `last_seq` and only the missed events are replayed.
- 💰 **Cost transparency**: input/output tokens per step and an estimated USD cost, shown on the page.
- ♿ **WCAG 2.2 AA basics**: labels, keyboard access, visible focus, `role="status"` announcements, ≥24px targets; axe-core checks in CI.
- ✅ **36 pytest · 13 Vitest** (incl. 3 axe tests) plus ruff, mypy, tsc, eslint and prettier in GitHub Actions.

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

## 🚀 Run locally

All keys live in one git-ignored `.env` at the repo root (template: `.env.example`).

```bash
cp .env.example .env    # fill ANTHROPIC_API_KEY, SUPABASE_URL, SUPABASE_SECRET_KEY

cd backend && python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt && uvicorn app.main:app --reload --port 8000

cd frontend && npm install && npm run dev    # http://localhost:3000
```

Schema: `supabase/schema.sql`. Without Supabase it still runs (persistence skipped); without a
key the page shows a clear error. CI runs only on pushes to `main` and needs no secrets; the
manual `claude-smoke.yml` workflow can use the `ANTHROPIC_API_KEY` repository secret.

## 🧪 Tests

```bash
cd backend && python -m pytest -q          # 36 tests
cd frontend && npm test                    # 13 tests incl. axe accessibility
```

## ⚠️ Limits

- Not deployed (local only); running tasks live in one process's memory.
- No login: RLS blocks public access, per-user policies would need Supabase Auth.
- Accessibility: automated axe checks + a manual keyboard pass, not a full WCAG audit.

## 📄 License

MIT — see [LICENSE](LICENSE).
