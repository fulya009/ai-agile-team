"""LLM client abstraction.

Two implementations behind one interface:

* ``AnthropicClient``  -- real calls to the Anthropic Messages API.
* ``MockClient``       -- deterministic, offline, no API key. Used by default
                          and in CI so the whole pipeline is runnable and
                          testable without spending a cent.

Reliability measures for real structured output (see also ``agents.py``):

* **Prefill** -- the assistant turn is primed with ``{`` so the model starts a
  JSON object immediately instead of chatting first.
* **temperature=0** -- deterministic as the API allows.
* **Forgiving extraction** -- ``strip_json`` unwraps code fences, drops any
  prose around the object, and removes trailing commas.
"""

from __future__ import annotations

import json
import os
import re

from .usage import LLMResponse


class LLMClient:
    model: str = "mock"

    def generate(self, system: str, user: str, prefill: str = "") -> LLMResponse:  # pragma: no cover
        raise NotImplementedError


def _estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token) for mock mode."""
    return max(1, len(text) // 4)


def strip_json(text: str) -> str:
    """Pull a JSON object out of a messy model reply.

    Handles ```json fences, leading/trailing prose, and trailing commas --
    the three ways models most often break otherwise-valid JSON.
    """
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fence:
        text = fence.group(1).strip()
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    text = re.sub(r",\s*([}\]])", r"\1", text)  # trailing commas -> valid
    return text


# --------------------------------------------------------------------------
# Real client
# --------------------------------------------------------------------------

class AnthropicClient(LLMClient):
    def __init__(self, model: str | None = None, api_key: str | None = None):
        # Imported lazily so the project installs and runs in mock mode
        # without the anthropic SDK present.
        import anthropic

        self.model = model or os.getenv("LLM_MODEL", "claude-sonnet-4-5")
        self._client = anthropic.Anthropic(
            api_key=api_key or os.getenv("ANTHROPIC_API_KEY")
        )

    def generate(self, system: str, user: str, prefill: str = "") -> LLMResponse:
        messages: list[dict] = [{"role": "user", "content": user}]
        if prefill:
            # Prefilling the assistant turn forces the reply to continue the
            # JSON object we started -- dramatically fewer "Sure! here's..." replies.
            messages.append({"role": "assistant", "content": prefill})

        resp = self._client.messages.create(
            model=self.model,
            max_tokens=3000,
            temperature=0,
            system=system,
            messages=messages,
        )
        text = "".join(block.text for block in resp.content if block.type == "text")
        return LLMResponse(
            text=prefill + text if prefill else text,
            input_tokens=resp.usage.input_tokens,
            output_tokens=resp.usage.output_tokens,
        )


# --------------------------------------------------------------------------
# Mock client -- deterministic demo of the PM -> Dev -> Tester loop
# --------------------------------------------------------------------------

class MockClient(LLMClient):
    """Pretends to be the three agents for a canned "is_palindrome" task.

    The Developer deliberately ships a BUG on the first pass and only fixes it
    after it sees test feedback -- so the feedback loop is exercised for real:
    the Tester's pytest genuinely fails, then genuinely passes.
    """

    model = "mock"

    def generate(self, system: str, user: str, prefill: str = "") -> LLMResponse:
        text = self._reply(system, user)
        return LLMResponse(
            text=text,
            input_tokens=_estimate_tokens(system + user),
            output_tokens=_estimate_tokens(text),
        )

    def _reply(self, system: str, user: str) -> str:
        if "Product Manager" in system:
            return json.dumps(
                {
                    "feature": "is_palindrome(s) helper",
                    "user_stories": [
                        {
                            "as_a": "developer",
                            "i_want": "a function that reports whether a string is a palindrome",
                            "so_that": "I can validate symmetric inputs",
                        }
                    ],
                    "acceptance_criteria": [
                        "Returns True for 'racecar'",
                        "Returns False for 'hello'",
                        "Treats the empty string as a palindrome",
                    ],
                }
            )

        if "Developer" in system:
            has_feedback = "PREVIOUS ATTEMPT FAILED" in user
            if not has_feedback:
                code = "def is_palindrome(s):\n    # BUG: ignores the actual check\n    return True\n"
                explanation = "First attempt."
            else:
                code = "def is_palindrome(s):\n    return s == s[::-1]\n"
                explanation = "Fixed: compare the string to its reverse."
            return json.dumps(
                {
                    "language": "python",
                    "filename": "solution.py",
                    "code": code,
                    "explanation": explanation,
                }
            )

        if "Tester" in system:
            return json.dumps(
                {
                    "test_code": (
                        "from solution import is_palindrome\n\n"
                        "def test_racecar():\n    assert is_palindrome('racecar')\n\n"
                        "def test_hello():\n    assert not is_palindrome('hello')\n\n"
                        "def test_empty():\n    assert is_palindrome('')\n"
                    )
                }
            )

        return "{}"


def build_client() -> LLMClient:
    """Pick a client from the environment. Defaults to the mock."""
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    if provider == "anthropic":
        return AnthropicClient()
    return MockClient()


def client_for(api_key: str | None, model: str | None = None) -> LLMClient:
    """Bring-your-own-key: if the caller supplied an Anthropic key, use it for
    this run; otherwise fall back to the server default (mock in production).

    The key is used transiently to construct a client and is never stored.
    """
    if api_key:
        return AnthropicClient(model=model, api_key=api_key)
    return build_client()
