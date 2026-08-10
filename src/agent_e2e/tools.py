"""Tool registry: three ordinary tools plus one permission-gated tool.

Each tool declares a JSON Schema for its arguments (used for both real
LLM tool-calling definitions and pre-execution argument validation) and
an `intents` list used by the intent guard to catch obviously wrong tool
selections before anything executes.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Callable

from .errors import ToolExecutionError

_WEATHER_DB = {
    "berlin": {"condition": "cloudy", "temp_c": 14},
    "london": {"condition": "rainy", "temp_c": 11},
    "madrid": {"condition": "sunny", "temp_c": 27},
    "new york": {"condition": "clear", "temp_c": 19},
}

_KNOWLEDGE_BASE = [
    {"question": "how do I reset my password", "answer": "Go to Settings > Security > Reset Password."},
    {"question": "what are your business hours", "answer": "We're open Monday-Friday, 9am-6pm CET."},
    {"question": "how do I cancel my subscription", "answer": "Go to Billing > Manage Plan > Cancel Subscription."},
]

_SAFE_EXPRESSION = re.compile(r"^[0-9+\-*/().\s]+$")

_STOPWORDS = {
    "what", "is", "are", "the", "a", "an", "do", "i", "my", "how",
    "your", "to", "of", "for", "in", "on", "can", "you", "me",
}


def _get_weather(arguments: dict) -> dict:
    city = str(arguments["city"]).strip().lower()
    if city not in _WEATHER_DB:
        raise ToolExecutionError("get_weather", f"no weather data for city '{city}'")
    return {"city": city, **_WEATHER_DB[city]}


def _calculator(arguments: dict) -> dict:
    expression = str(arguments["expression"])
    if not _SAFE_EXPRESSION.match(expression):
        raise ToolExecutionError("calculator", f"unsafe or non-numeric expression '{expression}'")
    try:
        result = eval(expression, {"__builtins__": {}}, {})  # noqa: S307 - input pre-validated to digits/operators only
    except (SyntaxError, ZeroDivisionError, TypeError) as exc:
        raise ToolExecutionError("calculator", f"could not evaluate '{expression}': {exc}") from exc
    return {"expression": expression, "result": result}


def _search_knowledge_base(arguments: dict) -> dict:
    query = str(arguments["query"]).strip().lower()
    query_words = set(query.split()) - _STOPWORDS

    matches = []
    for entry in _KNOWLEDGE_BASE:
        question_words = set(entry["question"].split()) - _STOPWORDS
        if len(query_words & question_words) >= 2:
            matches.append(entry)

    return {"query": query, "matches": matches[:1]}


def _send_notification(arguments: dict) -> dict:
    return {"sent": True, "message": arguments["message"]}


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    json_schema: dict
    intents: list[str]
    requires_permission: bool
    handler: Callable[[dict], Any]


TOOL_REGISTRY: dict[str, ToolSpec] = {
    "get_weather": ToolSpec(
        name="get_weather",
        description="Get current weather conditions for a named city.",
        json_schema={
            "type": "object",
            "properties": {"city": {"type": "string", "description": "City name, e.g. 'Berlin'"}},
            "required": ["city"],
            "additionalProperties": False,
        },
        intents=["weather"],
        requires_permission=False,
        handler=_get_weather,
    ),
    "calculator": ToolSpec(
        name="calculator",
        description="Evaluate a basic arithmetic expression, e.g. '12 * (3 + 4)'.",
        json_schema={
            "type": "object",
            "properties": {"expression": {"type": "string", "description": "Arithmetic expression"}},
            "required": ["expression"],
            "additionalProperties": False,
        },
        intents=["math"],
        requires_permission=False,
        handler=_calculator,
    ),
    "search_knowledge_base": ToolSpec(
        name="search_knowledge_base",
        description="Search the internal FAQ knowledge base for an answer to a support question.",
        json_schema={
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Support question to search for"}},
            "required": ["query"],
            "additionalProperties": False,
        },
        intents=["support_faq"],
        requires_permission=False,
        handler=_search_knowledge_base,
    ),
    "send_notification": ToolSpec(
        name="send_notification",
        description="Send a notification message to the user's registered device. Requires elevated permission.",
        json_schema={
            "type": "object",
            "properties": {"message": {"type": "string", "description": "Notification text"}},
            "required": ["message"],
            "additionalProperties": False,
        },
        intents=["notify"],
        requires_permission=True,
        handler=_send_notification,
    ),
}


def as_ollama_tool_defs(registry: dict[str, ToolSpec] = TOOL_REGISTRY) -> list[dict]:
    """Render the registry as Ollama/OpenAI-style function tool definitions."""
    return [
        {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.json_schema,
            },
        }
        for spec in registry.values()
    ]
