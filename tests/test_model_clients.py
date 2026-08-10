import json

import pytest

from agent_e2e.model_clients import (
    FinalResponseAction,
    FixtureReplayToolClient,
    RecordingPlannerClient,
    ScriptedClient,
    ToolCallAction,
    action_from_dict,
    action_to_dict,
)


def test_action_to_dict_and_back_for_tool_call():
    action = ToolCallAction("get_weather", {"city": "Berlin"})
    data = action_to_dict(action)
    assert data == {"type": "tool_call", "tool_name": "get_weather", "arguments": {"city": "Berlin"}}
    restored = action_from_dict(data)
    assert restored == action


def test_action_to_dict_and_back_for_final_response():
    action = FinalResponseAction("done")
    data = action_to_dict(action)
    assert data == {"type": "final_response", "text": "done"}
    assert action_from_dict(data) == action


def test_scripted_client_raises_when_exhausted():
    client = ScriptedClient([FinalResponseAction("only one turn")])
    client.next_action([])
    with pytest.raises(IndexError):
        client.next_action([])


def test_fixture_replay_client_raises_if_file_missing(tmp_path):
    with pytest.raises(FileNotFoundError):
        FixtureReplayToolClient(tmp_path / "missing.json", scenario_id="anything")


def test_fixture_replay_client_raises_for_unknown_scenario(tmp_path):
    fixtures_path = tmp_path / "fixtures.json"
    fixtures_path.write_text(json.dumps({"known-scenario": []}), encoding="utf-8")

    with pytest.raises(KeyError):
        FixtureReplayToolClient(fixtures_path, scenario_id="unknown-scenario")


def test_fixture_replay_client_replays_turns_in_order(tmp_path):
    fixtures_path = tmp_path / "fixtures.json"
    fixtures_path.write_text(
        json.dumps(
            {
                "weather-scenario": [
                    {"type": "tool_call", "tool_name": "get_weather", "arguments": {"city": "Berlin"}},
                    {"type": "final_response", "text": "It's cloudy in Berlin."},
                ]
            }
        ),
        encoding="utf-8",
    )

    client = FixtureReplayToolClient(fixtures_path, scenario_id="weather-scenario")
    first = client.next_action([])
    second = client.next_action([])

    assert first == ToolCallAction("get_weather", {"city": "Berlin"})
    assert second == FinalResponseAction("It's cloudy in Berlin.")


def test_fixture_replay_client_raises_when_turns_exhausted(tmp_path):
    fixtures_path = tmp_path / "fixtures.json"
    fixtures_path.write_text(
        json.dumps({"short-scenario": [{"type": "final_response", "text": "done"}]}), encoding="utf-8"
    )

    client = FixtureReplayToolClient(fixtures_path, scenario_id="short-scenario")
    client.next_action([])
    with pytest.raises(IndexError):
        client.next_action([])


class _StubInnerClient:
    def __init__(self, actions):
        self._actions = list(actions)

    def next_action(self, messages):
        return self._actions.pop(0)


def test_recording_client_persists_each_turn_to_disk(tmp_path):
    fixtures_path = tmp_path / "recorded.json"
    inner = _StubInnerClient(
        [ToolCallAction("get_weather", {"city": "Berlin"}), FinalResponseAction("It's cloudy in Berlin.")]
    )
    recorder = RecordingPlannerClient(inner, fixtures_path, scenario_id="weather-scenario")

    recorder.next_action([])
    recorder.next_action([])

    saved = json.loads(fixtures_path.read_text(encoding="utf-8"))
    assert saved == {
        "weather-scenario": [
            {"type": "tool_call", "tool_name": "get_weather", "arguments": {"city": "Berlin"}},
            {"type": "final_response", "text": "It's cloudy in Berlin."},
        ]
    }


def test_recording_client_appends_to_existing_fixtures_file(tmp_path):
    fixtures_path = tmp_path / "recorded.json"
    fixtures_path.write_text(json.dumps({"other-scenario": [{"type": "final_response", "text": "x"}]}), encoding="utf-8")

    inner = _StubInnerClient([FinalResponseAction("new scenario response")])
    recorder = RecordingPlannerClient(inner, fixtures_path, scenario_id="new-scenario")
    recorder.next_action([])

    saved = json.loads(fixtures_path.read_text(encoding="utf-8"))
    assert "other-scenario" in saved
    assert saved["new-scenario"] == [{"type": "final_response", "text": "new scenario response"}]
