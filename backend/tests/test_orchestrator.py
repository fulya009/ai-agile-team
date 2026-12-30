"""End-to-end test of the agent loop with the mock LLM.

This proves the feedback loop works *for real*: the mock Developer ships a bug
first, the Tester's pytest actually fails, the Developer fixes it, and the
suite passes on the second iteration. No API key, no network.
"""

import asyncio

from app.llm import MockClient
from app.orchestrator import Orchestrator
from app.schemas import AgentMessage, MessageType


def _run(feature: str):
    messages: list[AgentMessage] = []

    async def emit(msg: AgentMessage):
        messages.append(msg)

    orchestrator = Orchestrator(MockClient())
    result = asyncio.run(orchestrator.run(feature, emit, max_iterations=4))
    return result, messages


def test_loop_succeeds_after_fixing_a_real_failure():
    result, messages = _run("palindrome checker")

    assert result.success is True
    # Bug on pass 1, fix on pass 2 -> exactly two iterations.
    assert result.iterations == 2
    assert result.test_result.passed is True

    # The Tester reported at least one genuine failure before the fix.
    test_events = [m for m in messages if m.type == MessageType.TEST_RESULT]
    assert any(not m.payload["passed"] for m in test_events)
    assert test_events[-1].payload["passed"] is True


def test_every_role_speaks():
    _, messages = _run("palindrome checker")
    senders = {m.sender for m in messages}
    # pm, developer, tester, orchestrator all appear on the bus.
    assert {"pm", "developer", "tester", "orchestrator"} <= {s.value for s in senders}


def test_spec_is_structured():
    result, _ = _run("palindrome checker")
    assert result.spec is not None
    assert len(result.spec.acceptance_criteria) >= 1
