# Agent Task Runner

A small practice project: give an AI agent a task like "summarise these URLs" and watch
each step live in the browser, with token usage and cost per task.

![screenshot](docs/screenshot.png)

> Screenshot is from a local run with a stubbed Claude client (no real API calls were made
> to produce it), because the machine that built it had no API key configured.

## What it does

- **Claude tool-use loop** (Python): Claude asks to call `fetch_url`, the backend runs it and
  sends the result back, until the task is done. Max 6 steps; tool errors are returned to the
  model instead of crashing.
- **Live progress over WebSocket**: FastAPI pushes every step to the page.
- **Refresh-safe progress**: tasks run in the background; every event has a sequence number and is saved to Supabase, so a refreshed or reconnected page sends `last_seq` and the server replays only the missed events.
- **Token transparency**: input/output tokens per step and estimated USD cost.
- **Supabase**: tasks, events and token usage stored in Postgres with Row Level Security on.
- **Next.js 16**: client-rendered live page, server-rendered `/history` page.
- **Accessibility (WCAG 2.2 AA basics)**: labelled input, full keyboard use, visible focus, live status announcements for screen readers, 24x24 px minimum targets, colour contrast checked in Lighthouse.
- **Tests + CI**: pytest (with a fake Claude client, no API calls), Vitest and an axe-core accessibility check on GitHub Actions.

## Tech stack

Next.js · TypeScript · Python · FastAPI · WebSockets · Claude API (`claude-opus-5-5`) · Supabase · pytest · Vitest · GitHub Actions

## Run locally

```bash
# backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill ANTHROPIC_API_KEY, SUPABASE_URL, SUPABASE_SECRET_KEY
uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
npm install
npm run dev            # http://localhost:3000
```

Frontend env (`frontend/.env.local`):

```
NEXT_PUBLIC_WS_URL=ws://localhost:8000/ws
API_URL=http://localhost:8000
```

Database schema: `supabase/schema.sql` (run it in the Supabase SQL editor).
Without `SUPABASE_URL` / `SUPABASE_SECRET_KEY` the backend still runs; persistence is just skipped.
Without `ANTHROPIC_API_KEY` the WebSocket will answer with an error event on the first task.

## Tests

```bash
cd backend && python -m pytest -q
cd frontend && npm test   # includes the axe-core accessibility test
cd frontend && npm run lint && npm run build
```

## Not done yet (known limits)

- Not deployed; runs locally only.
- Running tasks live in one server process's memory: a server restart stops running tasks (saved events can still be replayed), and more than one server instance would need a shared channel such as Redis pub/sub.
- No user login; RLS blocks public access, but per-user policies need Supabase Auth.
- Accessibility: automated axe-core check plus a manual keyboard and VoiceOver pass; not a full WCAG audit or a test with real assistive-technology users.

## Built with

Personal practice project, built in about half a day with Claude Code as a coding assistant.
