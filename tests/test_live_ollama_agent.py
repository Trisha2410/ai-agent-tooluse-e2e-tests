"""Opt-in test that hits a real, running local Ollama instance.

Skipped by default (including in CI). Run explicitly with:

    RUN_LIVE_OLLAMA=1 pytest -m live tests/test_live_ollama_agent.py -v
"""

import os

import pytest

from agent_e2e.agent import Agent
from agent_e2e.model_clients import OllamaToolClient
from agent_e2e.tools import as_ollama_tool_defs

pytestmark = pytest.mark.live

requires_live = pytest.mark.skipif(
    os.environ.get("RUN_LIVE_OLLAMA") != "1",
    reason="set RUN_LIVE_OLLAMA=1 to run against a real local Ollama instance",
)


@requires_live
def test_live_agent_run_against_real_model_produces_a_well_formed_trace():
    client = OllamaToolClient(model=os.environ.get("LIVE_MODEL", "llama3.2:1b"), tool_defs=as_ollama_tool_defs())
    agent = Agent(client, max_turns=4)

    trace = agent.run("What's the weather like in Madrid?", scenario="live-smoke-test")

    assert trace.outcome in {"success", "recovered", "failed", "permission_denied"}
    assert trace.final_response is not None
