# CLAUDE.md — AI Agile Team

Guidance for Claude Code working in this repo. Read before making changes.

## What this is

A role-based multi-agent system: a **PM**, **Developer**, and **Tester** agent
that collaborate to build and verify a small feature, plus a **Chrome extension**
that streams their conversation live. It models an Agile sprint loop:
spec → code → real test run → feedback → repeat until green or an iteration cap.

## Layout

```
backend/            Python/FastAPI — the real engineering
  app/
    schemas.py      Pydantic contracts exchanged between agents
    llm.py          LLMClient abstraction: AnthropicClient + offline MockClient
    agents.py       ProductManager / Developer / Tester + the repair loop
    orchestrator.py from-scratch control loop (PM -> Dev -> Tester -> feedback)
    sandbox.py      runs generated tests for real (subprocess | docker)
    usage.py        LLMResponse, UsageTracker, price table (token + $ cost)
    auth.py         bcrypt password hashing + JWT bearer tokens
    db.py           SQLAlchemy engine (SQLite default / Postgres via DATABASE_URL)
    models.py       User, RunRecord ORM models
    main.py         REST API: auth, SSE streaming, per-user run history
  tests/            pytest (orchestrator, reliability, sandbox, auth, persistence, usage)
  sandbox/Dockerfile  image for the hardened docker sandbox
extension-react/    PRIMARY extension: MV3 + React 19 + TypeScript + Vite/CRXJS
extension/          zero-build vanilla-JS version of the same UI
```

## Commands

Run everything from the right directory.

```bash
# Backend (from backend/, with .venv active)
source .venv/bin/activate            # if not already active
uvicorn app.main:app --reload --port 8000

# Tests (from backend/)
python -m pytest -q

# React extension (from extension-react/)
npm install
npm run build        # typecheck + production build into dist/
npm run dev          # HMR dev build
npm run typecheck
```

Load the extension in Chrome: `chrome://extensions` → Developer mode →
Load unpacked → `extension-react/dist/` (or the `extension/` folder for the
no-build version). The backend must be running on `http://localhost:8000`.

## Modes (environment variables)

- `LLM_PROVIDER=mock` (default) — deterministic, offline, no API key. Used in CI.
- `LLM_PROVIDER=anthropic` + `ANTHROPIC_API_KEY` + `LLM_MODEL` — real agents.
- `SANDBOX=subprocess` (default) — fast, host-local. `SANDBOX=docker` — hardened
  container (needs `docker build -t ai-agile-sandbox:latest backend/sandbox`).
- `DATABASE_URL` — defaults to SQLite file; set `postgresql+psycopg2://...` for Postgres.
- `JWT_SECRET` — signing secret for auth tokens (set a strong one in production).

## Deployment & BYOK

`render.yaml` deploys the backend to Render (web service + Postgres). The public
server runs `LLM_PROVIDER=mock`; users bring their own Anthropic key, sent
per-run via the `X-Anthropic-Key` header and used only to build that run's
client (`llm.client_for`) — never stored or logged. No key → mock demo.
`DEPLOY.md` has the full guide; `store/` has the privacy policy + listing text.
The extension's default backend URL lives in `extension-react/src/config.ts`.

## Auth & API

Starting/listing runs requires a JWT. `POST /auth/register` or `/auth/login`
returns a token; send it as `Authorization: Bearer <token>`. The SSE stream
(`GET /runs/{id}/stream`) is reached by run_id alone (a capability), since
EventSource can't send headers. Completed runs persist to the DB with their
token usage and cost; `GET /runs` lists the current user's history.

## Conventions & things not to break

- **Mock determinism**: `MockClient` in `llm.py` makes the Developer ship a bug
  on the first pass and fix it on the second, so `test_orchestrator.py` expects
  the loop to converge in exactly 2 iterations. Don't "fix" the mock bug.
- **Typed handoffs**: every agent reply is validated against a Pydantic schema
  via `_generate_validated` in `agents.py` (parse + validate + repair). Keep new
  agent outputs going through that path, not raw string passing.
- **Real execution**: the Tester must actually run the tests (`sandbox.run_tests`);
  never let it return a pass/fail the model merely claimed.
- **Guardrails**: the orchestrator caps iterations and catches `AgentError` /
  `SandboxError`. Preserve the caps — no unbounded loops.
- **Usage**: every `client.generate` returns an `LLMResponse` with token counts;
  `_generate_validated` records them on the run's `UsageTracker`. Keep new LLM
  calls going through that path so usage/cost stay accurate. Prices in
  `usage.py::PRICES` are EXAMPLES — update them.
- **Prices are not real yet**: `PRICES` holds placeholder figures; verify before
  trusting the dollar amounts.
- **Security**: generated code is executed. The subprocess sandbox is NOT a
  security boundary; use `SANDBOX=docker` for anything untrusted.
- Keep the two extensions' UI/behavior in sync when changing one.

## Good first tasks

- Add a human-in-the-loop step: PM pauses for approval before the Developer runs.
- Add a per-user usage/cost dashboard (aggregate across runs).
- Rate-limit runs per user; add token refresh.

## Checks before you finish

Run `python -m pytest -q` (backend) and `npm run build` (extension-react).
Both must be green.
