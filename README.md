# AI Agent Tool-Use End-to-End Testing

An end-to-end testing harness for an AI agent that plans and calls tools:
intent, then planning, then tool selection, then argument validation, then
tool execution, then state, then final response. It covers the failure
modes that matter for agentic systems: wrong tool selected, malformed
arguments, permission denied, tool unavailable, and recovery after each.

> Part of a "Selected AI Quality Engineering Projects" portfolio built to
> demonstrate hands-on AI/LLM quality engineering practice. This is
> portfolio work, not claimed professional experience. See
> [Positioning](#positioning) below.

## Why this exists

Testing an agent is harder than testing a single LLM call, because a
single user request can trigger a whole chain of decisions: which tool to
use, what arguments to pass, what to do if the tool fails, and what to
tell the user at the end. A test suite that only checks "did the agent
answer" will pass runs that quietly went wrong along the way. This project
tests every step of that chain independently and records a full trace of
each run, so a QA reviewer can see exactly where a run diverged from the
happy path, not just whether it eventually produced an answer.

## It found something real

`scripts/record_agent_fixtures.py` was run against a genuinely running
local `llama3.2:1b` model. In one of the three recorded scenarios, the
model produced a real malformed tool call (it nested the tool's own
schema inside its arguments instead of passing a flat query object), the
harness's JSON Schema validation correctly blocked it before execution,
and the model's recovery attempt then fabricated a support URL that does
not exist rather than retrying the tool. Full write-up in
[`docs/AGENT_FINDINGS.md`](docs/AGENT_FINDINGS.md). This is not staged;
it is what the model actually did.

## Architecture

See [`docs/architecture.md`](docs/architecture.md) for the full flow
diagram and the reasoning behind two design decisions: why permission
denial is a hard stop while other tool errors are retryable, and why
argument validation uses real JSON Schema rather than ad hoc checks.

## The five scenarios, and how they are tested

| Scenario | What is tested | How |
|---|---|---|
| Happy path | intent to final response for each of the three ordinary tools | scripted and real recorded runs |
| Wrong tool selected | a tool whose declared intent does not match the request is blocked before execution | `intent_guard.py`, scripted tests |
| Malformed arguments | tool-call arguments that fail JSON Schema validation never reach the handler | `jsonschema` validation, scripted tests plus one genuine recorded case |
| Permission denied | a permission-gated tool is refused outright, no retry | `PermissionDeniedError`, hard stop |
| Tool unavailable | a hallucinated tool name does not crash the agent | `ToolNotFoundError`, scripted tests |
| Recovery | after any retryable error, the agent can still reach a valid final response | full state-machine tests across all four error types |

## Quickstart

Requires Python 3.10+. [Ollama](https://ollama.com) is only needed for
live runs and re-recording fixtures. CI and the default test suite use
recorded fixtures and need no external service.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux

pip install -e ".[dev]"

# Run the full test suite (uses recorded fixtures, no Ollama required)
pytest -v --cov=agent_e2e

# Generate the combined scenario report
python scripts/run_agent_demo.py

# Re-record fixtures from a live model (requires `ollama serve` + the model pulled)
python scripts/record_agent_fixtures.py --model llama3.2:1b
```

## Project structure

```
ai-agent-tooluse-e2e-tests/
├── src/agent_e2e/
│   ├── tools.py           # 3 ordinary tools + 1 permission-gated tool, JSON Schemas
│   ├── intent_guard.py    # pre-execution wrong-tool guardrail
│   ├── validation.py      # jsonschema-based argument validation
│   ├── model_clients.py   # OllamaToolClient, FixtureReplayToolClient, ScriptedClient
│   ├── agent.py            # the orchestration loop and error-handling policy
│   ├── errors.py           # error taxonomy: not found, invalid args, permission, wrong tool
│   ├── trace.py             # per-step state recording
│   └── report.py            # Markdown report rendering
├── data/fixtures/live_recordings.json   # real recorded llama3.2:1b tool calls
├── scripts/record_agent_fixtures.py
├── scripts/run_agent_demo.py
├── tests/                    # 51 pytest cases, 94% coverage
├── reports/                  # sample committed report + gitignored generated/
├── docs/AGENT_FINDINGS.md     # what the real recorded run actually found
└── .github/workflows/ci.yml
```

## CI

`.github/workflows/ci.yml` installs dependencies and runs the full pytest
suite (fixture-replay and scripted tests only, no external services
needed) on every push, uploading the generated report as a build
artifact.

## Positioning

This project is part of a hands-on portfolio built to demonstrate AI/LLM
quality-engineering practice while returning to the workforce. It is
labelled "Selected AI Quality Engineering Projects" rather than claimed as
professional work experience.
