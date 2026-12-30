"""The three role agents.

Each agent owns its system prompt and turns the model's raw text into a
*validated* schema object. The reliability work lives in ``_generate_validated``:
it parses JSON **and** validates it against the target Pydantic model in one
loop, and on failure it re-asks the model with the specific error fed back --
up to a few attempts -- before giving up. Combined with the prefill +
temperature=0 in ``llm.py``, this is what makes real (non-deterministic) model
output dependable enough to drive an automated loop.
"""

from __future__ import annotations

import json

from pydantic import BaseModel, ValidationError

from .llm import LLMClient, strip_json
from .schemas import CodeArtifact, Spec, TestResult
from .sandbox import run_tests
from .usage import UsageTracker

ATTEMPTS = 3


class AgentError(RuntimeError):
    pass


class _TesterOut(BaseModel):
    test_code: str


def _generate_validated(
    client: LLMClient,
    system: str,
    user: str,
    model: type[BaseModel],
    role: str = "",
    tracker: UsageTracker | None = None,
    attempts: int = ATTEMPTS,
):
    """Generate -> parse JSON -> validate against `model`, repairing on error.

    Records token usage for every attempt (including repairs) onto `tracker`.
    """
    last_err: Exception | None = None
    convo = user
    for _ in range(attempts):
        resp = client.generate(system, convo, prefill="{")
        if tracker is not None:
            tracker.record(role, resp.input_tokens, resp.output_tokens)
        try:
            data = json.loads(strip_json(resp.text))
            return model(**data)
        except (json.JSONDecodeError, ValidationError, TypeError) as exc:
            last_err = exc
            convo = (
                user
                + "\n\nYour previous reply could not be used. Error:\n"
                + str(exc)
                + "\n\nReturn ONLY one JSON object matching the schema exactly. "
                "No prose, no markdown fences."
            )
    raise AgentError(
        f"Could not get a valid {model.__name__} after {attempts} attempts: {last_err}"
    )


# --------------------------------------------------------------------------

class ProductManager:
    SYSTEM = (
        "You are the Product Manager agent on a small software team. "
        "Given a one-line feature request, produce a concise, buildable spec. "
        "Scope it to a SINGLE self-contained Python function. "
        "Respond with ONLY a JSON object, no prose, no code fences, matching:\n"
        '{"feature": "<short title>", '
        '"user_stories": [{"as_a": "...", "i_want": "...", "so_that": "..."}], '
        '"acceptance_criteria": ["concrete, testable statement", "..."]}'
    )

    def __init__(self, client: LLMClient, tracker: UsageTracker | None = None):
        self.client = client
        self.tracker = tracker

    def run(self, feature: str) -> Spec:
        return _generate_validated(
            self.client, self.SYSTEM, f"Feature request: {feature}", Spec,
            role="pm", tracker=self.tracker,
        )


class Developer:
    SYSTEM = (
        "You are the Developer agent. Implement the spec as a single, "
        "self-contained Python module with NO external dependencies. "
        "Define functions at module level so they can be imported as `solution`. "
        "If you are given failing-test feedback, fix the SPECIFIC problem shown. "
        "Respond with ONLY a JSON object, no prose, no code fences, matching:\n"
        '{"language": "python", "filename": "solution.py", '
        '"code": "<the full module source>", "explanation": "<one line>"}'
    )

    def __init__(self, client: LLMClient, tracker: UsageTracker | None = None):
        self.client = client
        self.tracker = tracker

    def run(self, spec: Spec, feedback: TestResult | None = None) -> CodeArtifact:
        user = f"Spec:\n{spec.model_dump_json(indent=2)}"
        if feedback is not None:
            user += (
                "\n\nPREVIOUS ATTEMPT FAILED. Test output:\n"
                f"{feedback.raw_output}\n"
                "Return corrected code that makes every test pass."
            )
        return _generate_validated(
            self.client, self.SYSTEM, user, CodeArtifact,
            role="developer", tracker=self.tracker,
        )


class Tester:
    SYSTEM = (
        "You are the Tester agent. Write a pytest module that imports from "
        "`solution` and verifies EVERY acceptance criterion, including edge cases. "
        "Do not weaken tests to make them pass. "
        "Respond with ONLY a JSON object, no prose, no code fences, matching:\n"
        '{"test_code": "<the full pytest module source>"}'
    )

    def __init__(self, client: LLMClient, tracker: UsageTracker | None = None):
        self.client = client
        self.tracker = tracker

    def run(self, spec: Spec, code: CodeArtifact) -> TestResult:
        user = (
            "Acceptance criteria:\n- "
            + "\n- ".join(spec.acceptance_criteria)
            + f"\n\nCode under test:\n{code.code}"
        )
        out = _generate_validated(
            self.client, self.SYSTEM, user, _TesterOut,
            role="tester", tracker=self.tracker,
        )
        if not out.test_code.strip():
            raise AgentError("Tester produced no test code")
        # Actually execute -- this is what drives the loop.
        return run_tests(code.code, out.test_code)
