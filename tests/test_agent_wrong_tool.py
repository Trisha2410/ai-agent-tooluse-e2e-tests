"""Wrong-tool-selected scenario: the planner picks a tool whose declared
intent doesn't match the classified user intent. The intent guard should
block execution before any side effect happens, feed the error back, and
let the planner recover on the next turn.
"""

from agent_e2e.agent import Agent
from agent_e2e.model_clients import FinalResponseAction, ScriptedClient, ToolCallAction


def test_wrong_tool_is_blocked_before_execution_and_recovers():
    client = ScriptedClient(
        [
            ToolCallAction("calculator", {"expression": "Berlin"}),  # wrong tool for a weather question
            ToolCallAction("get_weather", {"city": "Berlin"}),  # recovers with the right tool
            FinalResponseAction("It's cloudy and 14°C in Berlin."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("What's the weather in Berlin?", scenario="wrong_tool_recovery")

    assert trace.outcome == "recovered"
    error_step = next(s for s in trace.steps if s.step_type == "error")
    assert error_step.payload["error_type"] == "WrongToolSelectedError"

    # the wrong tool must never have reached tool_result -- it was blocked pre-execution
    tool_result_steps = [s for s in trace.steps if s.step_type == "tool_result"]
    assert len(tool_result_steps) == 1
    assert tool_result_steps[0].payload["tool_name"] == "get_weather"


def test_wrong_tool_never_calls_the_handler():
    import dataclasses

    from agent_e2e.tools import TOOL_REGISTRY

    calls = []
    instrumented_registry = dict(TOOL_REGISTRY)
    instrumented_registry["calculator"] = dataclasses.replace(
        TOOL_REGISTRY["calculator"], handler=lambda args: calls.append(args)
    )

    client = ScriptedClient(
        [
            ToolCallAction("calculator", {"expression": "Berlin"}),
            FinalResponseAction("I wasn't able to figure that out."),
        ]
    )
    agent = Agent(client, tool_registry=instrumented_registry)
    agent.run("What's the weather in Berlin?", scenario="wrong_tool_no_execution")

    assert calls == [], "the mismatched tool's handler must never be invoked"


def test_wrong_tool_persisting_across_all_turns_ends_in_failure():
    client = ScriptedClient(
        [
            ToolCallAction("calculator", {"expression": "Berlin"}),
            ToolCallAction("calculator", {"expression": "Berlin again"}),
            ToolCallAction("calculator", {"expression": "still wrong"}),
            ToolCallAction("calculator", {"expression": "nope"}),
        ]
    )
    agent = Agent(client, max_turns=4)
    trace = agent.run("What's the weather in Berlin?", scenario="wrong_tool_exhausted")

    assert trace.outcome == "failed"
    assert all(s.step_type != "tool_result" for s in trace.steps)
