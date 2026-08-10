# Architecture

```mermaid
flowchart TD
    U[User message] --> AG[Agent.run]
    AG --> PL[Planner client: next_action]

    PL -->|ToolCallAction| TS[tool_selected step recorded]
    PL -->|FinalResponseAction| FIN[final_response: outcome = success or recovered]

    TS --> PERM{requires_permission and not granted?}
    PERM -->|yes| PD[PermissionDeniedError: hard stop, outcome = permission_denied]
    PERM -->|no| IG{intent_guard: does tool match classified intent?}

    IG -->|no| WT[WrongToolSelectedError: fed back to planner, retry]
    IG -->|yes| VAL{jsonschema validates arguments?}

    VAL -->|no| IA[InvalidArgumentsError: fed back to planner, retry]
    VAL -->|yes| EXEC[tool handler executes]

    EXEC -->|raises ToolExecutionError| TE[fed back to planner, retry]
    EXEC -->|returns result| TR[tool_result step recorded]
    TR --> PL

    WT --> PL
    IA --> PL
    TE --> PL

    PL -.exhausts max_turns.-> FAIL[outcome = failed]
```

## Design decisions

### Two classes of failure: retryable vs. hard stop

`ToolNotFoundError`, `WrongToolSelectedError`, and `InvalidArgumentsError`
are retryable. The error is fed back into the conversation as an
observation and the planner gets another turn to course correct. This
mirrors how a competent human operator would react to a bad tool call:
try again with better information, not give up immediately.

`PermissionDeniedError` is a hard stop. Retrying the same request will not
grant a permission that was never available in this session, so the agent
terminates immediately with an explanatory final response instead of
burning turns on a request that cannot succeed.

### The intent guard is a pre-execution safety check, not a planner

`intent_guard.py` is a small keyword classifier used purely as a second
opinion before a tool call is allowed to execute. It does not replace the
planner's own reasoning. Its job is narrow: catch an obviously mismatched
tool selection (a calculator call for a weather question) before any
handler runs, especially important for tools with side effects.
An "unknown" classification always passes the guard, since the guard
should only block clear mismatches, not genuinely ambiguous requests.

### Argument validation uses real JSON Schema, not ad hoc checks

Every tool declares its arguments as a JSON Schema (`additionalProperties:
false`, `required`, typed properties). The `jsonschema` library validates
real (or scripted) tool-call arguments against that schema before the
handler ever runs. This is the same validation approach used for REST API
request bodies, which is deliberate: the target skill set is JSON schema
validation applied to model output, not a bespoke ad hoc checker.

### Two testing strategies, used together

- **Scripted, deterministic tests** (`ScriptedClient`) construct exact
  edge cases: malformed arguments, a hallucinated tool name, a wrong tool
  pick, a denied permission. These do not depend on any model and are
  fully reproducible.
- **Fixture-replay integration tests** replay genuine recorded decisions
  from a real local `llama3.2:1b` model (`data/fixtures/live_recordings.json`,
  captured via `scripts/record_agent_fixtures.py`). These prove the whole
  pipeline, including the real model's own tool-calling quirks, actually
  works end to end. See `docs/AGENT_FINDINGS.md` for what was found.

CI runs both. Neither requires Ollama to be installed on the CI runner.
