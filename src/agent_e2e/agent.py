"""Agent orchestration loop.

State machine per turn: user_intent -> tool_selected -> (intent_check ->
arguments_validated -> tool_result) | error -> ... -> final_response.

Design decision on recoverability:

- ``ToolNotFoundError``, ``WrongToolSelectedError``, and
  ``InvalidArgumentsError`` are *retryable*: the error is fed back to the
  planner as an observation and the loop continues, up to ``max_turns``.
  A capable planner can course-correct (pick a different tool, fix its
  arguments).
- ``PermissionDeniedError`` is a *hard stop*: retrying won't grant the
  permission, so the agent terminates immediately with an explanatory
  final response instead of burning turns.
"""

from __future__ import annotations

import json

from .errors import (
    AgentToolError,
    InvalidArgumentsError,
    PermissionDeniedError,
    ToolExecutionError,
    ToolNotFoundError,
    WrongToolSelectedError,
)
from .intent_guard import intent_matches_tool
from .model_clients import FinalResponseAction, PlannerClient, ToolCallAction
from .tools import TOOL_REGISTRY, ToolSpec
from .trace import AgentTrace
from .validation import validate_arguments

SYSTEM_PROMPT = (
    "You are an assistant with access to tools for weather lookup, arithmetic, "
    "and searching a support knowledge base. Use a tool when it directly helps "
    "answer the user's request; otherwise respond directly. Only call one tool "
    "at a time and wait for its result before deciding what to do next."
)


class Agent:
    def __init__(
        self,
        client: PlannerClient,
        tool_registry: dict[str, ToolSpec] | None = None,
        granted_permissions: set[str] | None = None,
        max_turns: int = 4,
        use_intent_guard: bool = True,
    ):
        self.client = client
        self.tool_registry = tool_registry if tool_registry is not None else TOOL_REGISTRY
        self.granted_permissions = granted_permissions or set()
        self.max_turns = max_turns
        self.use_intent_guard = use_intent_guard

    def run(self, user_message: str, scenario: str = "unnamed") -> AgentTrace:
        trace = AgentTrace(scenario=scenario, user_message=user_message)
        trace.record("user_intent", message=user_message)

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ]
        had_error = False

        for _turn in range(self.max_turns):
            action = self.client.next_action(messages)

            if isinstance(action, FinalResponseAction):
                trace.final_response = action.text
                trace.outcome = "recovered" if had_error else "success"
                trace.record("final_response", text=action.text)
                return trace

            assert isinstance(action, ToolCallAction)
            trace.record("tool_selected", tool_name=action.tool_name, arguments=action.arguments)
            messages.append(
                {"role": "assistant", "content": "", "tool_name": action.tool_name, "arguments": action.arguments}
            )

            try:
                result = self._execute_tool(action, user_message, trace)
            except PermissionDeniedError as exc:
                trace.record("error", error_type=type(exc).__name__, message=str(exc))
                trace.outcome = "permission_denied"
                trace.final_response = f"I can't do that: {exc}"
                trace.record("final_response", text=trace.final_response)
                return trace
            except AgentToolError as exc:
                had_error = True
                trace.record("error", error_type=type(exc).__name__, message=str(exc))
                messages.append({"role": "tool", "content": f"ERROR: {exc}"})
                continue

            trace.record("tool_result", tool_name=action.tool_name, result=result)
            messages.append({"role": "tool", "content": json.dumps(result)})

        trace.outcome = "failed"
        trace.final_response = "I wasn't able to complete this request after multiple attempts."
        trace.record("final_response", text=trace.final_response)
        return trace

    def _execute_tool(self, action: ToolCallAction, user_message: str, trace: AgentTrace) -> dict:
        spec = self.tool_registry.get(action.tool_name)
        if spec is None:
            raise ToolNotFoundError(action.tool_name)

        if spec.requires_permission and spec.name not in self.granted_permissions:
            raise PermissionDeniedError(spec.name)

        if self.use_intent_guard:
            matches, classified = intent_matches_tool(user_message, spec.intents)
            trace.record(
                "intent_check", tool_name=spec.name, classified_intent=classified,
                tool_intents=spec.intents, matches=matches,
            )
            if not matches:
                raise WrongToolSelectedError(spec.name, spec.intents, classified)

        arg_errors = validate_arguments(spec.json_schema, action.arguments)
        if arg_errors:
            raise InvalidArgumentsError(spec.name, arg_errors)

        trace.record("arguments_validated", tool_name=spec.name, arguments=action.arguments)

        try:
            return spec.handler(action.arguments)
        except ToolExecutionError:
            raise
        except Exception as exc:  # tool implementation bug: surface it as an execution error, don't crash the agent
            raise ToolExecutionError(spec.name, str(exc)) from exc
