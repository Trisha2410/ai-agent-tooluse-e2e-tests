"""Integration tests using real recorded Ollama tool-calling decisions
(llama3.2:1b) via FixtureReplayToolClient, so they are fast, free, and
fully reproducible in CI without requiring a running model.

See docs/AGENT_FINDINGS.md for the narrative behind the malformed-argument
case this file asserts on: it was not scripted, it is genuine model output.
"""

from pathlib import Path

from agent_e2e.agent import Agent
from agent_e2e.model_clients import FixtureReplayToolClient

ROOT = Path(__file__).resolve().parents[1]
FIXTURES_PATH = ROOT / "data" / "fixtures" / "live_recordings.json"


def _run(scenario_id: str, user_message: str, max_turns: int = 4):
    client = FixtureReplayToolClient(FIXTURES_PATH, scenario_id=scenario_id)
    agent = Agent(client, max_turns=max_turns)
    return agent.run(user_message, scenario=scenario_id)


def test_recorded_weather_happy_path_reaches_success():
    trace = _run("weather", "What's the weather like in Berlin?")
    assert trace.outcome == "success"
    assert "berlin" in trace.final_response.lower() or "Berlin" in trace.final_response


def test_recorded_calculator_happy_path_reaches_success():
    trace = _run("calculator", "What is 12 times 7?")
    assert trace.outcome == "success"
    tool_result = next(s for s in trace.steps if s.step_type == "tool_result")
    assert tool_result.payload["result"]["result"] == 84


def test_recorded_knowledge_base_call_had_genuinely_malformed_arguments():
    """The real model nested the tool's own schema inside its arguments
    instead of providing a flat {"query": "..."} object. Our JSON Schema
    validation (additionalProperties: false, required: ["query"]) caught
    it, exactly as it would in production.
    """
    trace = _run("knowledge_base", "How do I reset my password?")

    error_step = next(s for s in trace.steps if s.step_type == "error")
    assert error_step.payload["error_type"] == "InvalidArgumentsError"

    tool_result_steps = [s for s in trace.steps if s.step_type == "tool_result"]
    assert tool_result_steps == [], "the malformed call must never have reached the tool handler"

    assert trace.outcome == "recovered"
    assert trace.final_response is not None
