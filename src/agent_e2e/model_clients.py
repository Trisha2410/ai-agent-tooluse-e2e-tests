"""Pluggable "planner" client: decides whether to call a tool or respond.

Three implementations:

- ``OllamaToolClient`` talks to a real local Ollama model using its native
  tool-calling API. Real, non-deterministic model output.
- ``FixtureReplayToolClient`` replays a recorded sequence of real model
  decisions from disk, turn by turn. Used in CI.
- ``ScriptedClient`` returns a hand-written sequence of actions regardless
  of input. Used for deterministic edge-case tests (malformed arguments,
  wrong tool, unavailable tool, etc.) where we need full control over
  exactly what the "model" decides, independent of real model variance.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import requests


@dataclass
class ToolCallAction:
    tool_name: str
    arguments: dict


@dataclass
class FinalResponseAction:
    text: str


ModelAction = ToolCallAction | FinalResponseAction


def action_to_dict(action: ModelAction) -> dict:
    if isinstance(action, ToolCallAction):
        return {"type": "tool_call", "tool_name": action.tool_name, "arguments": action.arguments}
    return {"type": "final_response", "text": action.text}


def action_from_dict(data: dict) -> ModelAction:
    if data["type"] == "tool_call":
        return ToolCallAction(tool_name=data["tool_name"], arguments=data["arguments"])
    return FinalResponseAction(text=data["text"])


class PlannerClient(Protocol):
    def next_action(self, messages: list[dict]) -> ModelAction: ...


class OllamaToolClient:
    def __init__(
        self,
        model: str,
        tool_defs: list[dict],
        base_url: str = "http://localhost:11434",
        timeout: float = 120.0,
    ):
        self.model = model
        self.tool_defs = tool_defs
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def next_action(self, messages: list[dict]) -> ModelAction:
        response = requests.post(
            f"{self.base_url}/api/chat",
            json={
                "model": self.model,
                "messages": messages,
                "tools": self.tool_defs,
                "stream": False,
                "options": {"temperature": 0.0},
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        message = response.json()["message"]

        tool_calls = message.get("tool_calls") or []
        if tool_calls:
            call = tool_calls[0]["function"]
            return ToolCallAction(tool_name=call["name"], arguments=dict(call.get("arguments") or {}))
        return FinalResponseAction(text=(message.get("content") or "").strip())


class RecordingPlannerClient:
    """Wraps another client and persists every (scenario, turn) decision."""

    def __init__(self, inner: PlannerClient, fixtures_path: Path, scenario_id: str):
        self.inner = inner
        self.fixtures_path = Path(fixtures_path)
        self.scenario_id = scenario_id
        self._data = (
            json.loads(self.fixtures_path.read_text(encoding="utf-8")) if self.fixtures_path.exists() else {}
        )
        self._data.setdefault(scenario_id, [])

    def next_action(self, messages: list[dict]) -> ModelAction:
        action = self.inner.next_action(messages)
        self._data[self.scenario_id].append(action_to_dict(action))
        self.fixtures_path.parent.mkdir(parents=True, exist_ok=True)
        self.fixtures_path.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
        return action


class FixtureReplayToolClient:
    """Replays a recorded turn-by-turn action sequence for one scenario."""

    def __init__(self, fixtures_path: Path, scenario_id: str):
        self.fixtures_path = Path(fixtures_path)
        if not self.fixtures_path.exists():
            raise FileNotFoundError(f"No fixtures at {self.fixtures_path}")
        data = json.loads(self.fixtures_path.read_text(encoding="utf-8"))
        if scenario_id not in data:
            raise KeyError(f"No recorded scenario {scenario_id!r} in {self.fixtures_path}")
        self._turns = [action_from_dict(d) for d in data[scenario_id]]
        self._index = 0

    def next_action(self, messages: list[dict]) -> ModelAction:
        if self._index >= len(self._turns):
            raise IndexError(f"No more recorded turns for this scenario (asked for turn {self._index + 1})")
        action = self._turns[self._index]
        self._index += 1
        return action


class ScriptedClient:
    """Returns a pre-written sequence of actions, one per call, ignoring
    the actual conversation content. Used for deterministic edge-case
    tests that need an exact, reproducible model decision sequence.
    """

    def __init__(self, script: list[ModelAction]):
        self._script = list(script)
        self._index = 0

    def next_action(self, messages: list[dict]) -> ModelAction:
        if self._index >= len(self._script):
            raise IndexError(f"ScriptedClient exhausted after {self._index} turns")
        action = self._script[self._index]
        self._index += 1
        return action
