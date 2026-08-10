from agent_e2e.agent import Agent
from agent_e2e.model_clients import FinalResponseAction, ScriptedClient, ToolCallAction
from agent_e2e.report import render_markdown_report


def test_report_includes_summary_and_trace_for_each_scenario():
    happy_client = ScriptedClient(
        [ToolCallAction("get_weather", {"city": "Berlin"}), FinalResponseAction("It's cloudy in Berlin.")]
    )
    happy_trace = Agent(happy_client).run("weather in Berlin", scenario="happy-path")

    denied_client = ScriptedClient([ToolCallAction("send_notification", {"message": "hi"})])
    denied_trace = Agent(denied_client, granted_permissions=set()).run("notify me", scenario="permission-denied")

    report = render_markdown_report([happy_trace, denied_trace])

    assert "# Agent Tool-Use E2E Report" in report
    assert "happy-path" in report
    assert "permission-denied" in report
    assert "PASS (clean)" in report
    assert "PASS (correctly denied)" in report
    assert "tool_selected" in report
    assert "final_response" in report


def test_report_renders_failed_outcome_label():
    client = ScriptedClient([ToolCallAction("unknown_tool", {}), ToolCallAction("unknown_tool", {})])
    trace = Agent(client, max_turns=2).run("do something", scenario="failure-case")

    report = render_markdown_report([trace])

    assert "FAIL" in report
    assert "failure-case" in report
