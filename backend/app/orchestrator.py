"""The from-scratch orchestrator: the loop that makes the agents a *team*.

No framework. The control flow is explicit and auditable:

    PM.spec  ->  Developer.code  ->  Tester.run (real pytest)
                      ^                        |
                      |------ feedback --------|   (while failing & under cap)

Every step is emitted as an ``AgentMessage`` onto an async callback so the UI
can watch the conversation in real time. Guardrails: a hard iteration cap and
structured error handling so a bad model response ends the run cleanly instead
of looping forever.
"""

from __future__ import annotations

import asyncio
import uuid
from typing import Awaitable, Callable

from .agents import AgentError, Developer, ProductManager, Tester
from .llm import LLMClient
from .sandbox import SandboxError
from .usage import UsageTracker
from .schemas import (
    AgentMessage,
    AgentRole,
    MessageType,
    RunResult,
    TestResult,
)

Emit = Callable[[AgentMessage], Awaitable[None]]


class Orchestrator:
    def __init__(self, client: LLMClient):
        self.tracker = UsageTracker(model=getattr(client, "model", "mock"))
        self.pm = ProductManager(client, self.tracker)
        self.dev = Developer(client, self.tracker)
        self.tester = Tester(client, self.tracker)

    def _result(self, **kwargs) -> RunResult:
        """Build a RunResult with the current usage totals attached."""
        total_in, total_out = self.tracker.totals()
        return RunResult(
            input_tokens=total_in,
            output_tokens=total_out,
            cost_usd=self.tracker.cost(),
            cost_estimated=self.tracker.is_estimated(),
            usage_by_role=self.tracker.by_role(),
            **kwargs,
        )

    async def run(self, feature: str, emit: Emit, max_iterations: int = 4) -> RunResult:
        run_id = uuid.uuid4().hex[:8]

        async def say(sender, mtype, summary, payload=None, iteration=0):
            await emit(AgentMessage(
                sender=sender, type=mtype, summary=summary,
                payload=payload or {}, iteration=iteration,
            ))

        async def say_usage():
            total_in, total_out = self.tracker.totals()
            est = " (estimated)" if self.tracker.is_estimated() else ""
            await say(AgentRole.ORCHESTRATOR, MessageType.STATUS,
                      f"Usage: {total_in} in / {total_out} out tokens, "
                      f"${self.tracker.cost():.4f}{est}",
                      {"input_tokens": total_in, "output_tokens": total_out,
                       "cost_usd": self.tracker.cost(),
                       "by_role": self.tracker.by_role()})

        await say(AgentRole.ORCHESTRATOR, MessageType.STATUS,
                  f'Kickoff: "{feature}"')

        try:
            # 1. PM writes the spec (LLM call offloaded from the event loop)
            spec = await asyncio.to_thread(self.pm.run, feature)
            await say(AgentRole.PM, MessageType.SPEC,
                      f"Spec ready: {len(spec.acceptance_criteria)} acceptance criteria",
                      spec.model_dump())

            feedback: TestResult | None = None
            code = None
            result: TestResult | None = None

            # 2-4. Dev/Tester feedback loop
            for i in range(1, max_iterations + 1):
                code = await asyncio.to_thread(self.dev.run, spec, feedback)
                verb = "Revised" if feedback else "Wrote"
                await say(AgentRole.DEVELOPER, MessageType.CODE,
                          f"{verb} {code.filename} ({len(code.code.splitlines())} lines)",
                          code.model_dump(), iteration=i)

                result = await asyncio.to_thread(self.tester.run, spec, code)
                if result.passed:
                    await say(AgentRole.TESTER, MessageType.TEST_RESULT,
                              f"All tests passed ({result.total}) on iteration {i}",
                              result.model_dump(), iteration=i)
                    await say_usage()
                    await say(AgentRole.ORCHESTRATOR, MessageType.DONE,
                              f"Done in {i} iteration(s).")
                    return self._result(run_id=run_id, feature=feature, success=True,
                                        iterations=i, spec=spec, final_code=code,
                                        test_result=result)

                await say(AgentRole.TESTER, MessageType.TEST_RESULT,
                          f"{len(result.failures)} failing on iteration {i} "
                          f"-> back to Developer",
                          result.model_dump(), iteration=i)
                feedback = result

            # Ran out of iterations
            await say_usage()
            await say(AgentRole.ORCHESTRATOR, MessageType.ERROR,
                      f"Stopped: still failing after {max_iterations} iterations.")
            return self._result(run_id=run_id, feature=feature, success=False,
                                iterations=max_iterations, spec=spec,
                                final_code=code, test_result=result)

        except SandboxError as exc:
            await say(AgentRole.ORCHESTRATOR, MessageType.ERROR, f"Sandbox error: {exc}")
            return self._result(run_id=run_id, feature=feature, success=False,
                                iterations=0)
        except AgentError as exc:
            await say(AgentRole.ORCHESTRATOR, MessageType.ERROR, f"Agent error: {exc}")
            return self._result(run_id=run_id, feature=feature, success=False,
                                iterations=0)
