"""Typed contracts exchanged between agents.

Every handoff between the PM, Developer and Tester is one of these Pydantic
models, not free-form text. That means a malformed response from the model is
caught and repaired at the boundary instead of silently corrupting the run --
which is the whole point of "working with APIs" done properly.
"""

from __future__ import annotations

import time
import uuid
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class AgentRole(str, Enum):
    USER = "user"
    PM = "pm"
    DEVELOPER = "developer"
    TESTER = "tester"
    ORCHESTRATOR = "orchestrator"


class MessageType(str, Enum):
    STATUS = "status"           # orchestrator narration
    SPEC = "spec"               # PM -> Developer
    CODE = "code"               # Developer -> Tester
    TEST_RESULT = "test_result" # Tester -> Orchestrator/Developer
    REVISION = "revision"       # Orchestrator -> Developer (feedback loop)
    DONE = "done"               # terminal success
    ERROR = "error"             # terminal failure


# --- Agent work products -------------------------------------------------

class UserStory(BaseModel):
    as_a: str = Field(description="The persona, e.g. 'registered user'")
    i_want: str = Field(description="The capability they want")
    so_that: str = Field(description="The value / reason")


class Spec(BaseModel):
    """Produced by the PM agent from a one-line feature request."""
    feature: str
    user_stories: list[UserStory]
    acceptance_criteria: list[str]


class CodeArtifact(BaseModel):
    """Produced by the Developer agent. `code` is a self-contained Python module."""
    language: str = "python"
    filename: str = "solution.py"
    code: str
    explanation: str = ""


class Failure(BaseModel):
    test_name: str = ""
    message: str = ""


class TestResult(BaseModel):
    """Produced by the Tester agent after actually running the tests."""
    passed: bool
    total: int = 0
    failures: list[Failure] = Field(default_factory=list)
    raw_output: str = ""


# --- The message bus envelope -------------------------------------------

class AgentMessage(BaseModel):
    """One event on the shared project board. Streamed to the extension."""
    id: str = Field(default_factory=lambda: uuid.uuid4().hex[:8])
    ts: float = Field(default_factory=time.time)
    sender: AgentRole
    type: MessageType
    iteration: int = 0
    summary: str = ""              # human-readable, shown in the side panel
    payload: dict[str, Any] = Field(default_factory=dict)  # structured content


class RunRequest(BaseModel):
    feature: str = Field(min_length=3, description="One-line feature request")
    max_iterations: int = Field(default=4, ge=1, le=8)


class RunResult(BaseModel):
    run_id: str
    feature: str
    success: bool
    iterations: int
    spec: Spec | None = None
    final_code: CodeArtifact | None = None
    test_result: TestResult | None = None
    # Usage / cost (filled from the UsageTracker)
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    cost_estimated: bool = True
    usage_by_role: dict[str, dict] = Field(default_factory=dict)


# --- Auth & history ------------------------------------------------------

class RegisterRequest(BaseModel):
    email: str = Field(min_length=3)
    password: str = Field(min_length=6)


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    email: str


class RunSummary(BaseModel):
    """One row in a user's run history."""
    run_id: str
    feature: str
    success: bool
    iterations: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    created_at: str
