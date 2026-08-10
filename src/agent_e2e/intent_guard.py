"""Lightweight pre-execution guardrail: catches a tool selection that is
obviously inconsistent with the user's request before anything runs.

This is a real, if simple, technique used in production agent systems --
a cheap keyword/heuristic classifier that doesn't replace the planning
model but acts as a second opinion before a (possibly side-effecting)
tool call is allowed to execute.
"""

from __future__ import annotations

_INTENT_KEYWORDS = {
    "weather": ["weather", "temperature", "forecast", "rain", "sunny", "cloudy", "degrees"],
    "math": ["calculate", "multiply", "plus", "minus", "divide", "sum", "product", "+", "-", "*", "/"],
    "support_faq": ["password", "reset", "cancel", "subscription", "business hours", "billing", "support"],
    "notify": ["notify", "notification", "alert", "remind me", "send a message"],
}


def classify_intent(user_message: str) -> str:
    normalized = user_message.lower()
    scores = {
        intent: sum(1 for kw in keywords if kw in normalized) for intent, keywords in _INTENT_KEYWORDS.items()
    }
    best_intent, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_intent if best_score > 0 else "unknown"


def intent_matches_tool(user_message: str, tool_intents: list[str]) -> tuple[bool, str]:
    """Returns (matches, classified_intent). An 'unknown' classification
    always matches, since the guard should not block genuinely ambiguous
    requests -- only catch clear mismatches.
    """
    classified = classify_intent(user_message)
    if classified == "unknown":
        return True, classified
    return classified in tool_intents, classified
