"""Records real Ollama tool-calling decisions to disk so CI can replay
them deterministically.

Runs each happy-path scenario against a live local model and saves every
turn (tool call or final response) it produces, exactly as returned by
Ollama's native tool-calling API, including any messiness the model
introduces on its own.

    python scripts/record_agent_fixtures.py --model llama3.2:1b
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent_e2e.agent import Agent  # noqa: E402
from agent_e2e.model_clients import OllamaToolClient, RecordingPlannerClient  # noqa: E402
from agent_e2e.tools import as_ollama_tool_defs  # noqa: E402

SCENARIOS = {
    "weather": "What's the weather like in Berlin?",
    "calculator": "What is 12 times 7?",
    "knowledge_base": "How do I reset my password?",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default="llama3.2:1b", help="Ollama model tag with native tool-calling support.")
    args = parser.parse_args()

    fixtures_path = ROOT / "data" / "fixtures" / "live_recordings.json"
    tool_defs = as_ollama_tool_defs()

    for scenario_id, user_message in SCENARIOS.items():
        live_client = OllamaToolClient(model=args.model, tool_defs=tool_defs)
        recording_client = RecordingPlannerClient(live_client, fixtures_path, scenario_id=scenario_id)
        agent = Agent(recording_client, max_turns=4)

        print(f"Recording scenario={scenario_id!r} model={args.model!r} ...")
        trace = agent.run(user_message, scenario=scenario_id)
        print(f"  outcome={trace.outcome!r} final_response={trace.final_response!r}")

    print(f"\nFixtures written to {fixtures_path}")


if __name__ == "__main__":
    main()
