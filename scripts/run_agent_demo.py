"""Runs every E2E scenario (happy paths, wrong-tool, malformed-argument,
permission-denied, tool-unavailable, recovery) and writes a single
Markdown report summarizing all of them.

    python scripts/run_agent_demo.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent_e2e.agent import Agent  # noqa: E402
from agent_e2e.model_clients import FinalResponseAction, FixtureReplayToolClient, ScriptedClient, ToolCallAction  # noqa: E402
from agent_e2e.report import render_markdown_report  # noqa: E402

FIXTURES_PATH = ROOT / "data" / "fixtures" / "live_recordings.json"


def scripted_scenarios():
    yield "scripted_weather_happy_path", Agent(
        ScriptedClient([ToolCallAction("get_weather", {"city": "Berlin"}), FinalResponseAction("It's cloudy and 14C in Berlin.")])
    ), "What's the weather in Berlin?"

    yield "scripted_wrong_tool_recovery", Agent(
        ScriptedClient(
            [
                ToolCallAction("calculator", {"expression": "Berlin"}),
                ToolCallAction("get_weather", {"city": "Berlin"}),
                FinalResponseAction("It's cloudy and 14C in Berlin."),
            ]
        )
    ), "What's the weather in Berlin?"

    yield "scripted_malformed_arguments_recovery", Agent(
        ScriptedClient(
            [
                ToolCallAction("get_weather", {}),
                ToolCallAction("get_weather", {"city": "Berlin"}),
                FinalResponseAction("It's cloudy and 14C in Berlin."),
            ]
        )
    ), "What's the weather?"

    yield "scripted_permission_denied", Agent(
        ScriptedClient([ToolCallAction("send_notification", {"message": "You have a new order!"})]),
        granted_permissions=set(),
    ), "Send me a notification about my order"

    yield "scripted_tool_unavailable_recovery", Agent(
        ScriptedClient(
            [
                ToolCallAction("web_search", {"query": "Berlin weather"}),
                ToolCallAction("get_weather", {"city": "Berlin"}),
                FinalResponseAction("It's cloudy and 14C in Berlin."),
            ]
        )
    ), "What's the weather in Berlin?"


def recorded_scenarios():
    scenarios = {
        "weather": "What's the weather like in Berlin?",
        "calculator": "What is 12 times 7?",
        "knowledge_base": "How do I reset my password?",
    }
    for scenario_id, message in scenarios.items():
        client = FixtureReplayToolClient(FIXTURES_PATH, scenario_id=scenario_id)
        yield f"recorded_{scenario_id}", Agent(client, max_turns=4), message


def main() -> None:
    traces = []
    for name, agent, message in [*scripted_scenarios(), *recorded_scenarios()]:
        trace = agent.run(message, scenario=name)
        traces.append(trace)

    report = render_markdown_report(traces)
    out_dir = ROOT / "reports" / "generated"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "agent_e2e_report.md"
    out_path.write_text(report, encoding="utf-8")

    for t in traces:
        print(f"{t.scenario}: {t.outcome}")
    print(f"\nReport written to {out_path}")


if __name__ == "__main__":
    main()
