import pytest

from agent_e2e.errors import ToolExecutionError
from agent_e2e.tools import TOOL_REGISTRY, as_ollama_tool_defs


def test_get_weather_returns_known_city():
    result = TOOL_REGISTRY["get_weather"].handler({"city": "Berlin"})
    assert result["city"] == "berlin"
    assert "condition" in result and "temp_c" in result


def test_get_weather_raises_for_unknown_city():
    with pytest.raises(ToolExecutionError):
        TOOL_REGISTRY["get_weather"].handler({"city": "Atlantis"})


def test_calculator_evaluates_valid_expression():
    result = TOOL_REGISTRY["calculator"].handler({"expression": "12 * (3 + 4)"})
    assert result["result"] == 84


def test_calculator_rejects_unsafe_expression():
    with pytest.raises(ToolExecutionError):
        TOOL_REGISTRY["calculator"].handler({"expression": "__import__('os').system('echo hi')"})


def test_calculator_rejects_division_by_zero():
    with pytest.raises(ToolExecutionError):
        TOOL_REGISTRY["calculator"].handler({"expression": "1/0"})


def test_search_knowledge_base_finds_relevant_entry():
    result = TOOL_REGISTRY["search_knowledge_base"].handler({"query": "how do I reset my password"})
    assert len(result["matches"]) == 1
    assert "Reset Password" in result["matches"][0]["answer"]


def test_search_knowledge_base_returns_empty_for_no_match():
    result = TOOL_REGISTRY["search_knowledge_base"].handler({"query": "what is the meaning of life"})
    assert result["matches"] == []


def test_send_notification_requires_permission_flag_in_registry():
    assert TOOL_REGISTRY["send_notification"].requires_permission is True
    assert TOOL_REGISTRY["get_weather"].requires_permission is False


def test_as_ollama_tool_defs_produces_valid_function_shape():
    defs = as_ollama_tool_defs()
    assert len(defs) == len(TOOL_REGISTRY)
    for d in defs:
        assert d["type"] == "function"
        assert "name" in d["function"]
        assert "parameters" in d["function"]
