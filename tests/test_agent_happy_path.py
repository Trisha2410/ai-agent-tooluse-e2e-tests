"""Happy-path E2E: intent -> tool_selected -> arguments -> tool_result -> final_response,
for each of the three ordinary tools.
"""

from agent_e2e.agent import Agent
from agent_e2e.model_clients import FinalResponseAction, ScriptedClient, ToolCallAction


def test_weather_happy_path_full_state_sequence():
    client = ScriptedClient(
        [
            ToolCallAction("get_weather", {"city": "Berlin"}),
            FinalResponseAction("It's cloudy and 14°C in Berlin."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("What's the weather in Berlin?", scenario="weather_happy_path")

    assert trace.outcome == "success"
    assert trace.final_response == "It's cloudy and 14°C in Berlin."
    assert trace.step_types() == [
        "user_intent",
        "tool_selected",
        "intent_check",
        "arguments_validated",
        "tool_result",
        "final_response",
    ]


def test_calculator_happy_path():
    client = ScriptedClient(
        [
            ToolCallAction("calculator", {"expression": "6 * 7"}),
            FinalResponseAction("6 * 7 is 42."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("What is 6 times 7?", scenario="calculator_happy_path")

    assert trace.outcome == "success"
    tool_result_step = next(s for s in trace.steps if s.step_type == "tool_result")
    assert tool_result_step.payload["result"]["result"] == 42


def test_knowledge_base_happy_path():
    client = ScriptedClient(
        [
            ToolCallAction("search_knowledge_base", {"query": "how do I cancel my subscription"}),
            FinalResponseAction("Go to Billing > Manage Plan > Cancel Subscription."),
        ]
    )
    agent = Agent(client)
    trace = agent.run("How do I cancel my subscription?", scenario="kb_happy_path")

    assert trace.outcome == "success"
    assert "Cancel Subscription" in trace.final_response


def test_direct_response_without_any_tool_call():
    client = ScriptedClient([FinalResponseAction("Hello! How can I help you today?")])
    agent = Agent(client)
    trace = agent.run("Hi there", scenario="direct_response")

    assert trace.outcome == "success"
    assert trace.step_types() == ["user_intent", "final_response"]
