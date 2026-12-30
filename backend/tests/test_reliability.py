"""Tests for the structured-output hardening."""

from app.agents import AgentError, ProductManager
from app.llm import LLMClient, strip_json
from app.schemas import Spec
from app.usage import LLMResponse


def test_strip_json_unwraps_fences_prose_and_trailing_commas():
    messy = (
        "Sure! Here is the spec you asked for:\n"
        "```json\n"
        '{"feature": "x", "items": [1, 2,], }\n'
        "```\n"
        "Hope that helps!"
    )
    import json
    data = json.loads(strip_json(messy))
    assert data["feature"] == "x"
    assert data["items"] == [1, 2]


_VALID_SPEC = (
    '{"feature": "f", '
    '"user_stories": [{"as_a": "dev", "i_want": "x", "so_that": "y"}], '
    '"acceptance_criteria": ["does the thing"]}'
)


class FlakyClient(LLMClient):
    """Returns garbage first, then a valid spec -- exercises the repair loop."""

    def __init__(self, replies):
        self._replies = list(replies)
        self.calls = 0

    def generate(self, system: str, user: str, prefill: str = "") -> LLMResponse:
        reply = self._replies[min(self.calls, len(self._replies) - 1)]
        self.calls += 1
        return LLMResponse(text=reply, input_tokens=10, output_tokens=5)


def test_repair_loop_recovers_from_bad_then_good():
    client = FlakyClient(["not json at all", "```json\n" + _VALID_SPEC + "\n```"])
    spec = ProductManager(client).run("anything")
    assert isinstance(spec, Spec)
    assert client.calls == 2  # one failure, one success


def test_repair_loop_gives_up_cleanly():
    client = FlakyClient(["garbage"])  # always garbage
    try:
        ProductManager(client).run("anything")
        assert False, "expected AgentError"
    except AgentError as exc:
        assert "valid Spec" in str(exc)
