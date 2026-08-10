"""Permission scenario: the planner requests a tool that requires a
permission this session was not granted. This is a hard stop, unlike the
other retryable errors -- retrying the same request won't grant permission,
so the agent should terminate immediately with an explanatory response.
"""

from agent_e2e.agent import Agent
from agent_e2e.model_clients import ScriptedClient, ToolCallAction


def test_permission_denied_tool_is_never_executed_and_terminates_immediately():
    client = ScriptedClient([ToolCallAction("send_notification", {"message": "You have a new order!"})])
    agent = Agent(client, granted_permissions=set())  # no permissions granted
    trace = agent.run("Send me a notification about my order", scenario="permission_denied")

    assert trace.outcome == "permission_denied"
    assert "can't" in trace.final_response.lower()
    assert trace.step_types() == ["user_intent", "tool_selected", "error", "final_response"]


def test_permission_denied_does_not_consume_a_retry_turn():
    """A single scripted action is enough -- the agent must not ask the
    planner for another turn after a permission denial."""
    client = ScriptedClient([ToolCallAction("send_notification", {"message": "hi"})])
    agent = Agent(client, granted_permissions=set(), max_turns=1)
    trace = agent.run("notify me", scenario="permission_denied_single_turn")

    assert trace.outcome == "permission_denied"


def test_tool_executes_when_permission_is_explicitly_granted():
    from agent_e2e.model_clients import FinalResponseAction

    client = ScriptedClient(
        [
            ToolCallAction("send_notification", {"message": "hi"}),
            FinalResponseAction("Notification sent."),
        ]
    )
    agent = Agent(client, granted_permissions={"send_notification"})
    trace = agent.run("notify me", scenario="permission_granted")

    assert trace.outcome == "success"
    tool_result = next(s for s in trace.steps if s.step_type == "tool_result")
    assert tool_result.payload["result"]["sent"] is True
