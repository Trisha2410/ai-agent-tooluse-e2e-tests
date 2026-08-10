"""Structured error taxonomy for agent tool-use failures.

Each maps to one of the required E2E failure categories: wrong tool,
malformed arguments, permission denied, tool unavailable.
"""

from __future__ import annotations


class AgentToolError(Exception):
    """Base class for all recoverable tool-use failures."""


class ToolNotFoundError(AgentToolError):
    """The model requested a tool name that isn't in the registry."""

    def __init__(self, tool_name: str):
        self.tool_name = tool_name
        super().__init__(f"Tool '{tool_name}' is not available.")


class InvalidArgumentsError(AgentToolError):
    """The model's tool call arguments failed JSON schema validation."""

    def __init__(self, tool_name: str, validation_errors: list[str]):
        self.tool_name = tool_name
        self.validation_errors = validation_errors
        super().__init__(
            f"Arguments for tool '{tool_name}' failed validation: {'; '.join(validation_errors)}"
        )


class PermissionDeniedError(AgentToolError):
    """The model requested a tool that requires a permission not granted this session."""

    def __init__(self, tool_name: str):
        self.tool_name = tool_name
        super().__init__(f"Tool '{tool_name}' requires a permission that was not granted.")


class WrongToolSelectedError(AgentToolError):
    """The selected tool's declared intent category doesn't match the classified user intent."""

    def __init__(self, tool_name: str, expected_intents: list[str], actual_intent: str):
        self.tool_name = tool_name
        self.expected_intents = expected_intents
        self.actual_intent = actual_intent
        super().__init__(
            f"Tool '{tool_name}' handles {expected_intents} but classified intent was '{actual_intent}'."
        )


class ToolExecutionError(AgentToolError):
    """The tool ran but failed internally (e.g. unknown city, bad expression)."""

    def __init__(self, tool_name: str, reason: str):
        self.tool_name = tool_name
        self.reason = reason
        super().__init__(f"Tool '{tool_name}' failed during execution: {reason}")
