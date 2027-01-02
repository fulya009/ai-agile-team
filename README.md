# AI Agile Team
[![CI](https://github.com/fulya009/ai-agile-team/actions/workflows/ci.yml/badge.svg)](https://github.com/fulya009/ai-agile-team/actions/workflows/ci.yml)

A role-based **multi-agent system**: a Product Manager, a Developer and a Tester
agent that talk to each other to build and verify a small feature — and a
**Chrome extension** that lets you watch their conversation live.

It models a real Agile sprint loop: the PM writes a spec, the Developer writes
code, the Tester **actually runs pytest** against it, and failures loop back to
the Developer until the suite is green or an iteration cap is hit.

```
        feature request
              │
              ▼
          ┌───────┐   spec    ┌───────────┐   code   ┌────────┐
   you ──▶│  PM   │ ────────▶ │ Developer │ ───────▶ │ Tester │──┐
          └───────┘           └───────────┘          └────────┘  │
                                   ▲                              │
                                   └──── failing tests (feedback)─┘
```

## Why this project

- **Works with APIs** — a typed REST API (FastAPI) with Server-Sent Events for
  live streaming, plus LLM API integration with schema-validated,
  self-repairing JSON handoffs between agents.
- **Multi-agent orchestration, from scratch** — no framework. The control loop
  is explicit and auditable (`backend/app/orchestrator.py`).
- **Real test execution** — the loop is driven by genuine pytest runs, in an
  isolated subprocess or a **locked-down Docker container**, not by a model
  claiming the code works.
- **Reliable structured output** — prefill + `temperature=0` + a parse-and-
  validate repair loop that re-asks the model with the specific error. This is
  what makes non-deterministic model output dependable enough to automate.
- **Accounts, persistence & cost** — JWT auth, a per-user run history stored in
  SQLite/Postgres via SQLAlchemy, and token-usage + dollar-cost tracked for
  every run and every agent.
- **Engineering rigor** — guardrails (iteration + error caps), a pytest suite,
  and GitHub Actions CI.

## Reliability & the sandbox (the two hard parts)

**Structured output** (`app/llm.py`, `app/agents.py`): every agent reply is
parsed *and* validated against a Pydantic model; on failure the model is re-asked
up to 3 times with the exact error, the assistant turn is prefilled with `{` to
force JSON, and `temperature=0` keeps it deterministic. `strip_json` also unwraps
code fences and trailing commas.

**Execution sandbox** (`app/sandbox.py`), chosen by `SANDBOX`:

| Mode | Use | Isolation |
|------|-----|-----------|
| `subprocess` (default) | local, single-user | `python -I`, timeout, host privileges |
| `docker` | anything untrusted | no network, read-only FS, dropped caps, non-root, memory/CPU/PID limits |

```bash
docker build -t ai-agile-sandbox:latest backend/sandbox
SANDBOX=docker uvicorn app.main:app --port 8000
```

## Architecture

| Piece | File | Role |
|-------|------|------|
| Schemas (typed handoffs) | `backend/app/schemas.py` | Pydantic contracts between agents |
| LLM client | `backend/app/llm.py` | Anthropic + offline **mock** behind one interface |
| Agents | `backend/app/agents.py` | PM / Developer / Tester prompts + parsing |
| Orchestrator | `backend/app/orchestrator.py` | the from-scratch feedback loop |
| Sandbox | `backend/app/sandbox.py` | runs the generated tests for real |
| Usage/cost | `backend/app/usage.py` | token tracking + price table |
| Auth | `backend/app/auth.py` | bcrypt hashing + JWT bearer tokens |
| Persistence | `backend/app/db.py`, `models.py` | SQLAlchemy (SQLite default / Postgres) |
| API | `backend/app/main.py` | auth, `POST /runs`, SSE stream, run history |
| Extension (TS/React) | `extension-react/` | **MV3 side panel — Vite + CRXJS + React 19 + TypeScript** |
| Extension (no-build) | `extension/` | Same UI in plain JS; loads unpacked with zero build |

## Run it (no API key needed)

The default `LLM_PROVIDER=mock` runs a deterministic demo: the Developer ships a
bug on the first pass, the Tester's pytest **really fails**, the Developer fixes
it, and it passes on iteration 2.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Load the extension

**TypeScript + React (recommended, `extension-react/`):**
```bash
cd extension-react && npm install && npm run build
```
Then at `chrome://extensions` → **Developer mode** → **Load unpacked** → select
`extension-react/dist/`.

**Zero-build fallback (`extension/`):** **Load unpacked** → select the
`extension/` folder directly (plain JS, no build step).

Either way: click the extension icon to open the side panel, type a feature,
**Run the team**.

### Accounts, history & cost

Starting and listing runs now requires an account. Register (or log in) to get a
JWT, then pass it as a bearer token. The React extension has a login screen; the
vanilla one takes a pasted token in its settings.

```bash
# register -> get a token
TOKEN=$(curl -s -X POST localhost:8000/auth/register -H 'content-type: application/json' \
  -d '{"email":"you@example.com","password":"secret123"}' | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# start a run
RID=$(curl -s -X POST localhost:8000/runs -H "authorization: Bearer $TOKEN" \
  -H 'content-type: application/json' -d '{"feature":"a palindrome checker"}' \
  | python -c "import sys,json;print(json.load(sys.stdin)['run_id'])")

curl -N localhost:8000/runs/$RID/stream          # live stream (run_id is the capability)
curl -s localhost:8000/runs -H "authorization: Bearer $TOKEN"   # your run history
```

**Database:** defaults to a local SQLite file. Use Postgres by setting
`DATABASE_URL=postgresql+psycopg2://user:pass@host:5432/aiagile`.
**Auth:** set a strong `JWT_SECRET` in production.
**Usage/cost:** token counts are real in `anthropic` mode and estimated in mock
mode; prices live in `app/usage.py::PRICES` — set the current figures there.

## Use the real Anthropic API

```bash
cp .env.example .env    # set LLM_PROVIDER=anthropic, ANTHROPIC_API_KEY, LLM_MODEL
export $(grep -v '^#' .env | xargs)
uvicorn app.main:app --reload --port 8000
```

In real mode the PM, Developer and Tester are all generated by the model for
whatever feature you type.

## Going live

Deploy the backend to Render and share the extension as a zip (or publish to the
Chrome Web Store) — full steps in [`DEPLOY.md`](DEPLOY.md). The public backend
uses **bring-your-own-key**: each user optionally supplies their own Anthropic
API key (stored only in their browser, never persisted server-side), so the
hosted app costs you nothing and, with no key, runs the free deterministic demo.
`render.yaml` is a ready-to-apply Render Blueprint.

## Tests

```bash
cd backend && python -m pytest -q
```

## Next steps (good interview talking points)

- **Human-in-the-loop**: pause for your approval of the PM's spec before coding.
- **Persistence**: swap the in-memory run store for Redis/Postgres; add auth.
- **Observability**: record per-agent token usage and cost per run.
- **Persistence + accounts**: a Postgres run history with JWT auth would add the
  classic full-stack CRUD layer (not needed for the live demo).

## Safety note

Generated code is executed. The default `subprocess` sandbox is fine for local,
single-user use but is **not** a real security boundary — switch to
`SANDBOX=docker` before exposing this to any untrusted input.
