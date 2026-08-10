# Findings from a real agent run

This is not a staged demo. `scripts/record_agent_fixtures.py` was run
against a genuinely running local `llama3.2:1b` model via Ollama's native
tool-calling API, once per scenario, with no retries or cherry-picking of
runs. Full raw output is in `data/fixtures/live_recordings.json`.

## Finding 1: the model produced genuinely malformed tool-call arguments

Asked "How do I reset my password?", the model correctly decided to call
`search_knowledge_base`, but instead of passing a flat `{"query": "reset
password"}` object, it nested the tool's own function schema inside the
arguments field:

```json
{
  "type": "function",
  "function": "search_knowledge_base",
  "parameters": { "query": "reset password" }
}
```

This is not something the test suite constructed. It is the model
confusing the shape of a tool *definition* with the shape of a tool
*call*, a real and reportedly common small-model tool-calling failure
mode. Because every tool schema declares `additionalProperties: false`
and a `required` list, `jsonschema` validation caught this immediately
and the malformed call never reached the `search_knowledge_base` handler.
`tests/test_fixture_replay_agent.py::test_recorded_knowledge_base_call_had_genuinely_malformed_arguments`
asserts on this exact recorded behavior.

## Finding 2: after a failed tool call, the model gave up rather than retrying, and fabricated a source

Once the malformed call was rejected, the agent fed the validation error
back to the model as an observation and gave it another turn to retry.
Instead of retrying `search_knowledge_base` with corrected arguments, the
1B-parameter model abandoned the tool entirely and answered from its own
(unverified) knowledge, including a link to a support site that does not
exist:

> "Go to the [Support Knowledge Base](https://support.knights.com/kb)
> website..."

`support.knights.com` was never referenced anywhere in the prompt, the
tool definitions, or the knowledge base. The model invented it. This is a
concrete, reproducible example of exactly the failure mode an AI test
engineer needs to catch: a plausible-sounding, confidently written answer
that quietly substitutes a fabricated source for a tool call that would
have returned a real, verified answer. A harness that only checks "did
the agent respond" would have marked this run as a pass. This harness
records it as `recovered` (the run completed without crashing) but the
trace shows exactly where it diverged from the real answer, which is the
point of tracking `error` and `tool_result` steps separately in every
trace.

## Finding 3: the weather and calculator happy paths were clean

For comparison, the other two recorded scenarios worked cleanly on the
first attempt: `get_weather` was called with correctly-shaped arguments
(`{"city": "Berlin"}`) and produced a correct final answer, and
`calculator` was called with a valid expression (`"12 * (3 + 4)"`, an
unusual but mathematically correct way to compute "12 times 7") and also
produced a correct final answer. Not every tool-calling interaction with
a small local model fails. The point of building the harness is telling
the difference automatically, case by case, rather than assuming success
or failure from the model's general reputation.

## Takeaway

All three recorded scenarios completed without crashing the agent, which
is necessary but not sufficient. Only by inspecting the trace step by
step does the real story appear: two clean tool-use successes, and one
run where a malformed tool call was correctly blocked but the recovery
path masked a hallucinated source. That distinction, "it finished" versus
"it finished correctly", is exactly what `outcome` and the per-step trace
are designed to surface.
