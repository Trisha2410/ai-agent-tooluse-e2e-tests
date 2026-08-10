"""Structured record of an agent run: intent -> plan -> tool selection ->
arguments -> tool result -> state -> final response. Every step is
recorded, including failed ones, so a QA reviewer can see exactly where
and why a run diverged from the happy path.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Step:
    step_type: str  # user_intent | tool_selected | arguments | tool_result | error | final_response
    payload: dict
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class AgentTrace:
    scenario: str
    user_message: str
    steps: list[Step] = field(default_factory=list)
    outcome: str = "in_progress"  # success | recovered | failed | permission_denied
    final_response: str | None = None

    def record(self, step_type: str, **payload) -> None:
        self.steps.append(Step(step_type=step_type, payload=payload))

    def to_dict(self) -> dict:
        return {
            "scenario": self.scenario,
            "user_message": self.user_message,
            "outcome": self.outcome,
            "final_response": self.final_response,
            "steps": [{"type": s.step_type, "payload": s.payload, "timestamp": s.timestamp} for s in self.steps],
        }

    def step_types(self) -> list[str]:
        return [s.step_type for s in self.steps]
