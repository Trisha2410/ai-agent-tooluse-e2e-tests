"""Verifies the full trace state machine shape across the recoverable
error categories, and that every terminal state is reachable and
well-formed (has a final_response and a terminal outcome).
"""

import pytest

from agent_e2e.agent import Agent
from agent_e2e.model_clients import FinalResponseAction, ScriptedClient, ToolCallAction

TERMINAL_OUTCOMES = {"success", "recovered", "failed", "permission_denied"}


@pytest.mark.parametrize(
    "script,expected_outcome",
    [
        pytest.param(
            [ToolCallAction("get_weather", {"city": "Berlin"}), FinalResponseAction("done")],
            "success",
            id="clean-success",
        ),
        pytest.param(
            [
                ToolCallAction("get_weather", {}),
                ToolCallAction("get_weather", {"city": "Berlin"}),
                FinalResponseAction("done"),
            ],
            "recovered",
            id="recovered-from-malformed-args",
        ),
        pytest.param(
            [ToolCallAction("send_notification", {"message": "hi"})],
            "permission_denied",
            id="permission-denied",
        ),
        pytest.param(
            [
                ToolCallAction("unknown_tool", {}),
                ToolCallAction("unknown_tool", {}),
                ToolCallAction("unknown_tool", {}),
            ],
            "failed",
            id="exhausted-turns",
        ),
    ],
)
def test_every_run_ends_in_a_well_formed_terminal_state(script, expected_outcome):
    client = ScriptedClient(script)
    agent = Agent(client, max_turns=3)
    trace = agent.run("some request", scenario=f"state-machine-{expected_outcome}")

    assert trace.outcome == expected_outcome
    assert trace.outcome in TERMINAL_OUTCOMES
    assert trace.final_response is not None
    assert trace.steps[-1].step_type == "final_response"
    assert trace.steps[0].step_type == "user_intent"
