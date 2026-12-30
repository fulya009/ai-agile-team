"""Token-usage and cost accounting.

Every LLM call returns an ``LLMResponse`` carrying token counts. A ``UsageTracker``
accumulates those per agent role across a run, and turns them into a dollar cost
using ``PRICES``.

NOTE ON PRICES: the figures below are EXAMPLES in USD per million tokens and may
be out of date -- set the real numbers for your model from the official pricing
page, or override per-model via code. Unknown models cost 0 and are flagged as
estimates in the UI.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


# (input_per_million, output_per_million) in USD. EXAMPLE values -- verify these.
PRICES: dict[str, tuple[float, float]] = {
    "claude-sonnet-4-5": (3.0, 15.0),
    "claude-opus-4-5": (15.0, 75.0),
    "claude-haiku-4-5": (1.0, 5.0),
}


def cost_for(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES.get(model, (0.0, 0.0))
    return round((input_tokens / 1_000_000) * pin + (output_tokens / 1_000_000) * pout, 6)


@dataclass
class UsageTracker:
    """Accumulates token usage per agent role for one run."""

    model: str = "mock"
    events: list[tuple[str, int, int]] = field(default_factory=list)  # (role, in, out)

    def record(self, role: str, input_tokens: int, output_tokens: int) -> None:
        self.events.append((role, input_tokens, output_tokens))

    def totals(self) -> tuple[int, int]:
        return (
            sum(e[1] for e in self.events),
            sum(e[2] for e in self.events),
        )

    def by_role(self) -> dict[str, dict[str, int | float]]:
        out: dict[str, dict[str, int | float]] = {}
        for role, i, o in self.events:
            agg = out.setdefault(role, {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0})
            agg["input_tokens"] += i
            agg["output_tokens"] += o
        for role, agg in out.items():
            agg["cost_usd"] = cost_for(self.model, agg["input_tokens"], agg["output_tokens"])
        return out

    def cost(self) -> float:
        i, o = self.totals()
        return cost_for(self.model, i, o)

    def is_estimated(self) -> bool:
        """True when we don't have real prices for this model (e.g. mock mode)."""
        return self.model not in PRICES
