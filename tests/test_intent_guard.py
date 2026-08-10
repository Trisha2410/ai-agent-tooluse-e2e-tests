from agent_e2e.intent_guard import classify_intent, intent_matches_tool


def test_classifies_weather_intent():
    assert classify_intent("What's the weather in Berlin?") == "weather"


def test_classifies_math_intent():
    assert classify_intent("Please calculate 12 plus 30") == "math"


def test_classifies_support_intent():
    assert classify_intent("How do I reset my password?") == "support_faq"


def test_unknown_intent_for_ambiguous_message():
    assert classify_intent("Tell me something interesting.") == "unknown"


def test_intent_matches_tool_for_matching_case():
    matches, classified = intent_matches_tool("What's the weather in Madrid?", ["weather"])
    assert matches
    assert classified == "weather"


def test_intent_does_not_match_tool_for_mismatched_case():
    matches, classified = intent_matches_tool("What's the weather in Madrid?", ["math"])
    assert not matches
    assert classified == "weather"


def test_unknown_intent_always_matches_to_avoid_blocking_ambiguous_requests():
    matches, classified = intent_matches_tool("Tell me something interesting.", ["math"])
    assert matches
    assert classified == "unknown"
