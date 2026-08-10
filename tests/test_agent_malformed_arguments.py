"""Malformed-argument scenario: the planner calls a real, correct tool but
with arguments that fail JSON Schema validation. The tool handler must
never run on invalid input; the agent should feed the validation error
back and allow recovery.
"""

from agent_e2e.agent import Agent
from agent_e2e.model_clients import FinalResponseAction, ScriptedClient, ToolCallAction


def test_missing_required_argument_is_caught_before_execution_and_recovers():
    client = ScriptedClient(
        [
            ToolCallAction("get_weather", {}),  # missing required "city"
            ToolCallAction("get_weather", {"city": "Berlin"}),  # recovers
            FinalResponseAction("It's cloudy and 14°C in Berlin."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("What's the weather?", scenario="missing_argument_recovery")

    assert trace.outcome == "recovered"
    error_step = next(s for s in trace.steps if s.step_type == "error")
    assert error_step.payload["error_type"] == "InvalidArgumentsError"
    assert "city" in str(error_step.payload["message"])


def test_wrong_type_argument_is_rejected():
    client = ScriptedClient(
        [
            ToolCallAction("get_weather", {"city": 12345}),  # wrong type: should be string
            ToolCallAction("get_weather", {"city": "Berlin"}),
            FinalResponseAction("It's cloudy and 14°C in Berlin."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("weather please", scenario="wrong_type_argument")

    error_step = next(s for s in trace.steps if s.step_type == "error")
    assert error_step.payload["error_type"] == "InvalidArgumentsError"


def test_unexpected_extra_field_is_rejected_by_strict_schema():
    """Mirrors a real artifact observed from a live local model: it can add
    an unrequested extra key to its tool-call arguments. additionalProperties:
    false on every tool schema exists specifically to catch this.
    """
    client = ScriptedClient(
        [
            ToolCallAction("get_weather", {"city": "Berlin", "properties": "unexpected"}),
            ToolCallAction("get_weather", {"city": "Berlin"}),
            FinalResponseAction("It's cloudy and 14°C in Berlin."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("weather in Berlin", scenario="extra_field_rejected")

    error_step = next(s for s in trace.steps if s.step_type == "error")
    assert error_step.payload["error_type"] == "InvalidArgumentsError"
    assert trace.outcome == "recovered"


def test_malformed_arguments_never_reach_the_handler():
    import dataclasses

    from agent_e2e.tools import TOOL_REGISTRY

    calls = []
    instrumented_registry = dict(TOOL_REGISTRY)
    instrumented_registry["get_weather"] = dataclasses.replace(
        TOOL_REGISTRY["get_weather"], handler=lambda args: calls.append(args)
    )

    client = ScriptedClient(
        [
            ToolCallAction("get_weather", {}),
            FinalResponseAction("Sorry, I need a city name."),
        ]
    )
    agent = Agent(client, tool_registry=instrumented_registry)
    agent.run("weather please", scenario="malformed_no_execution")

    assert calls == []


def test_persistent_malformed_arguments_end_in_failure():
    client = ScriptedClient(
        [
            ToolCallAction("get_weather", {}),
            ToolCallAction("get_weather", {}),
            ToolCallAction("get_weather", {}),
            ToolCallAction("get_weather", {}),
        ]
    )
    agent = Agent(client, max_turns=4)
    trace = agent.run("weather please", scenario="malformed_exhausted")

    assert trace.outcome == "failed"
