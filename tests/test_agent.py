"""
tests/test_agent.py — Shard receptionist eval tests.

Uses the LiveKit Agents AgentSession + LLM-judge pattern to evaluate agent
behaviour using a second LLM as a judge rather than asserting on exact strings.

Coverage:
  - test_greeting_collects_name: the agent's opening response asks for the
    visitor's full name before doing anything else

Run with credentials loaded from .env.local:

    env $(grep -v '^#' .env.local | grep -v '^$' | xargs) uv run pytest tests/test_agent.py -v

Without LIVEKIT_API_KEY set, all tests are skipped cleanly, so the full suite
(including test_tools.py) still passes on a fresh clone with no credentials:

    uv run pytest
"""

import os

import pytest
from livekit.agents import AgentSession, inference, llm

from agents import ReceptionAgent

pytestmark = pytest.mark.skipif(
    not os.getenv("LIVEKIT_API_KEY"), reason="requires LiveKit credentials"
)


def _llm() -> llm.LLM:
    return inference.LLM(model="openai/gpt-4.1-mini")


@pytest.mark.asyncio
async def test_greeting_collects_name() -> None:
    """
    Verify the first thing the agent asks for is the visitor's full name (for auditability and security reasons).
    """

    async with (
        _llm() as eval_llm,
        AgentSession(llm=eval_llm) as session,
    ):
        await session.start(ReceptionAgent())

        result = await session.run(user_input="Hello")

        # contains_message() finds the first assistant message regardless of
        # position — safe here because on_enter may produce one or two messages.
        await result.expect.contains_message(role="assistant").judge(
            eval_llm,
            intent="""
                Asks the visitor for their full name before doing anything else.

                The response must:
                - Request the visitor's name (first name and surname)

                The response must NOT:
                - Ask who the visitor is here to see before collecting their name
                - Skip name collection and proceed directly to check-in
                - Assume or guess the visitor's identity
                - Give building information or directions
                """,
        )
