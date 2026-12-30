"""Token-usage and cost accounting."""

import asyncio

from app.llm import MockClient
from app.orchestrator import Orchestrator
from app.schemas import AgentMessage
from app.usage import UsageTracker, cost_for


def test_cost_for_known_model():
    # 1M input + 1M output at (3, 15) per million = 18.0
    assert cost_for("claude-sonnet-4-5", 1_000_000, 1_000_000) == 18.0


def test_cost_for_unknown_model_is_zero():
    assert cost_for("mock", 1_000_000, 1_000_000) == 0.0


def test_tracker_aggregates_by_role():
    t = UsageTracker(model="claude-sonnet-4-5")
    t.record("pm", 100, 50)
    t.record("developer", 200, 80)
    t.record("developer", 50, 20)
    by_role = t.by_role()
    assert by_role["developer"]["input_tokens"] == 250
    assert t.totals() == (350, 150)


def test_run_records_usage_for_every_agent():
    messages: list[AgentMessage] = []

    async def emit(msg: AgentMessage):
        messages.append(msg)

    result = asyncio.run(Orchestrator(MockClient()).run("palindrome", emit))
    assert result.input_tokens > 0
    assert result.output_tokens > 0
    assert result.cost_estimated is True  # mock has no real price
    # PM, Developer and Tester all consumed tokens.
    assert {"pm", "developer", "tester"} <= set(result.usage_by_role.keys())
