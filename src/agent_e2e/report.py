"""Renders one or more AgentTrace runs into a single Markdown report."""

from __future__ import annotations

from datetime import datetime, timezone

from .trace import AgentTrace

_OUTCOME_LABEL = {
    "success": "PASS (clean)",
    "recovered": "PASS (recovered from error)",
    "permission_denied": "PASS (correctly denied)",
    "failed": "FAIL",
}


def render_markdown_report(traces: list[AgentTrace]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines: list[str] = ["# Agent Tool-Use E2E Report", "", f"Generated: {now}", ""]

    lines.append("## Summary")
    lines.append("")
    lines.append("| Scenario | Outcome | Steps |")
    lines.append("|---|---|---|")
    for t in traces:
        label = _OUTCOME_LABEL.get(t.outcome, t.outcome)
        lines.append(f"| {t.scenario} | {label} | {len(t.steps)} |")
    lines.append("")

    lines.append("## Trace detail")
    for t in traces:
        lines.append("")
        lines.append(f"### {t.scenario}")
        lines.append("")
        lines.append(f"**User message:** {t.user_message}  ")
        lines.append(f"**Outcome:** {_OUTCOME_LABEL.get(t.outcome, t.outcome)}  ")
        lines.append(f"**Final response:** {t.final_response}")
        lines.append("")
        lines.append("| Step | Detail |")
        lines.append("|---|---|")
        for step in t.steps:
            detail = ", ".join(f"{k}={v!r}" for k, v in step.payload.items())
            detail = detail.replace("|", "\\|")
            lines.append(f"| {step.step_type} | {detail} |")

    return "\n".join(lines)
