"""FastAPI surface: auth, run streaming, and per-user run history.

Endpoints
---------
POST /auth/register        -> {access_token, ...}     create an account
POST /auth/login           -> {access_token, ...}     log in
POST /runs                 -> {run_id}                 start a run (auth)
GET  /runs/{id}/stream     -> text/event-stream        live agent messages (SSE)
GET  /runs                 -> [RunSummary]             your run history (auth)
GET  /runs/{id}            -> RunResult                one of your runs (auth)
GET  /healthz              -> {"status": "ok"}

Auth notes
----------
Starting and listing runs requires a JWT. The SSE stream is reached by the
run_id alone -- an unguessable capability returned only to the authenticated
creator -- because EventSource cannot send an Authorization header. Completed
runs are persisted to the database with their token usage and cost.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from fastapi import Depends, FastAPI, Header, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import create_token, get_current_user, hash_password, verify_password
from .db import get_session, init_db, session_scope
from .llm import client_for
from .models import RunRecord, User
from .orchestrator import Orchestrator
from .schemas import (
    AgentMessage,
    LoginRequest,
    RegisterRequest,
    RunRequest,
    RunResult,
    RunSummary,
    TokenResponse,
)

@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="AI Agile Team", version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- in-memory live runs (for streaming) --------------------------------

@dataclass
class Run:
    user_id: int
    queue: asyncio.Queue = field(default_factory=asyncio.Queue)
    result: RunResult | None = None
    done: bool = False


RUNS: dict[str, Run] = {}
_SENTINEL = "__END__"


@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


# --- auth ---------------------------------------------------------------

@app.post("/auth/register", response_model=TokenResponse)
def register(req: RegisterRequest, session: Session = Depends(get_session)):
    email = req.email.strip().lower()
    if session.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Email already registered")
    user = User(email=email, hashed_password=hash_password(req.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return TokenResponse(access_token=create_token(user.id), email=user.email)


@app.post("/auth/login", response_model=TokenResponse)
def login(req: LoginRequest, session: Session = Depends(get_session)):
    email = req.email.strip().lower()
    user = session.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(req.password, user.hashed_password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    return TokenResponse(access_token=create_token(user.id), email=user.email)


# --- runs ---------------------------------------------------------------

def _persist_run(user_id: int, result: RunResult) -> None:
    with session_scope() as session:
        session.merge(RunRecord(
            id=result.run_id,
            user_id=user_id,
            feature=result.feature,
            success=result.success,
            iterations=result.iterations,
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            cost_usd=result.cost_usd,
            result_json=result.model_dump_json(),
        ))
        session.commit()


@app.post("/runs")
async def start_run(
    req: RunRequest,
    user: User = Depends(get_current_user),
    anthropic_key: str | None = Header(default=None, alias="X-Anthropic-Key"),
    llm_model: str | None = Header(default=None, alias="X-LLM-Model"),
):
    # Bring-your-own-key: the user's key (if any) is used only to build the
    # client for this run and is never persisted.
    orchestrator = Orchestrator(client_for(anthropic_key, llm_model))
    run = Run(user_id=user.id)
    run_id = uuid.uuid4().hex[:8]
    RUNS[run_id] = run
    user_id = user.id

    async def emit(msg: AgentMessage):
        await run.queue.put(msg.model_dump_json())

    async def execute():
        try:
            result = await orchestrator.run(req.feature, emit, req.max_iterations)
            # stamp with the same run_id the client is streaming
            result.run_id = run_id
            run.result = result
            await asyncio.to_thread(_persist_run, user_id, result)
        finally:
            run.done = True
            await run.queue.put(_SENTINEL)

    asyncio.create_task(execute())
    return {"run_id": run_id}


@app.get("/runs/{run_id}/stream")
async def stream_run(run_id: str):
    run = RUNS.get(run_id)
    if run is None:
        raise HTTPException(404, "unknown run_id")

    async def event_source():
        while True:
            item = await run.queue.get()
            if item == _SENTINEL:
                payload = run.result.model_dump_json() if run.result else "{}"
                yield f"event: result\ndata: {payload}\n\n"
                yield "event: end\ndata: {}\n\n"
                return
            yield f"data: {item}\n\n"

    return StreamingResponse(event_source(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache"})


@app.get("/runs", response_model=list[RunSummary])
def list_runs(user: User = Depends(get_current_user),
              session: Session = Depends(get_session)):
    rows = session.scalars(
        select(RunRecord).where(RunRecord.user_id == user.id)
        .order_by(RunRecord.created_at.desc())
    ).all()
    return [
        RunSummary(
            run_id=r.id, feature=r.feature, success=r.success,
            iterations=r.iterations, input_tokens=r.input_tokens,
            output_tokens=r.output_tokens, cost_usd=r.cost_usd,
            created_at=r.created_at.isoformat(),
        )
        for r in rows
    ]


@app.get("/runs/{run_id}")
def get_run(run_id: str, user: User = Depends(get_current_user),
            session: Session = Depends(get_session)):
    # Live run still in memory?
    run = RUNS.get(run_id)
    if run is not None and run.user_id == user.id:
        if not run.done:
            return {"status": "running"}
        if run.result:
            return json.loads(run.result.model_dump_json())
    # Otherwise from the database.
    record = session.get(RunRecord, run_id)
    if record is None or record.user_id != user.id:
        raise HTTPException(404, "unknown run_id")
    return json.loads(record.result_json)
