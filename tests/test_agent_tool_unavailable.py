"""Tool-unavailable scenario: the planner hallucinates a tool name that
doesn't exist in the registry at all (distinct from wrong-tool, where the
tool exists but doesn't match intent, and from malformed-arguments, where
the tool exists but its arguments are invalid).
"""

from agent_e2e.agent import Agent
from agent_e2e.model_clients import FinalResponseAction, ScriptedClient, ToolCallAction


def test_hallucinated_tool_name_does_not_crash_the_agent():
    client = ScriptedClient(
        [
            ToolCallAction("send_sms", {"to": "+491234", "message": "hi"}),  # never registered
            FinalResponseAction("I don't have a way to send SMS messages, sorry."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("Text me a reminder", scenario="tool_unavailable")

    assert trace.outcome == "recovered"
    error_step = next(s for s in trace.steps if s.step_type == "error")
    assert error_step.payload["error_type"] == "ToolNotFoundError"


def test_hallucinated_tool_name_recovers_to_a_real_tool():
    client = ScriptedClient(
        [
            ToolCallAction("web_search", {"query": "Berlin weather"}),  # never registered
            ToolCallAction("get_weather", {"city": "Berlin"}),  # recovers using a real tool
            FinalResponseAction("It's cloudy and 14°C in Berlin."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("What's the weather in Berlin?", scenario="tool_unavailable_recovery")

    assert trace.outcome == "recovered"
    assert trace.final_response == "It's cloudy and 14°C in Berlin."
