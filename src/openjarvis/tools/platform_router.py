# ruff: noqa: E501
"""Platform router tools: recommend which connected platform should take a task,
and (with confirmation) launch it."""

from __future__ import annotations

import os
from typing import Any

from openjarvis.core.registry import ToolRegistry
from openjarvis.core.types import ToolResult
from openjarvis.platforms import build_plan, recommend, run_plan
from openjarvis.platforms.profiles import DEFAULT_PROFILES
from openjarvis.tools._stubs import BaseTool, ToolSpec


def _overrides_path() -> str | None:
    return os.environ.get("OPENJARVIS_PLATFORM_OVERRIDES") or None


@ToolRegistry.register("platform_router")
class PlatformRouterTool(BaseTool):
    """Read-only: analyse a task and rank the connected platforms with pros and cons."""

    tool_id = "platform_router"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="platform_router",
            description=(
                "Decide which platform should handle a task: OpenJarvis native agents, "
                "Claude Code via FCC, Freebuff, or the DO.IT desktop assistant. Returns a ranked "
                "comparison with pros, cons, warnings and setup status. Does not run anything."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "task": {"type": "string", "description": "The task to be assigned"},
                },
                "required": ["task"],
            },
            category="orchestration",
        )

    def execute(self, **params: Any) -> ToolResult:
        task = str(params.get("task", "")).strip()
        if not task:
            return ToolResult(tool_name="platform_router", content="No task given.", success=False)
        rec = recommend(task, overrides_path=_overrides_path())
        return ToolResult(
            tool_name="platform_router",
            content=rec.render(),
            metadata={"best": rec.best.profile.id, "scores": {s.profile.id: s.score for s in rec.ranked}},
        )


@ToolRegistry.register("platform_dispatch")
class PlatformDispatchTool(BaseTool):
    """Launch a task on a chosen platform. Always asks for confirmation first."""

    tool_id = "platform_dispatch"

    @property
    def spec(self) -> ToolSpec:
        return ToolSpec(
            name="platform_dispatch",
            description=(
                "Start a task on a specific platform (claude_code_fcc, freebuff) or get hand-off "
                "instructions (desktop_assistant, openjarvis). Runs an external program that can edit files."
            ),
            parameters={
                "type": "object",
                "properties": {
                    "platform": {"type": "string", "enum": list(DEFAULT_PROFILES)},
                    "task": {"type": "string"},
                    "cwd": {"type": "string", "description": "Project directory to work in"},
                    "execute": {"type": "boolean", "description": "False = show the plan only (default)"},
                },
                "required": ["platform", "task"],
            },
            category="orchestration",
            requires_confirmation=True,
            timeout_seconds=620.0,
            required_capabilities=["code:execute"],
        )

    def execute(self, **params: Any) -> ToolResult:
        platform = str(params.get("platform", ""))
        task = str(params.get("task", "")).strip()
        cwd = params.get("cwd") or os.getcwd()
        if platform not in DEFAULT_PROFILES or not task:
            return ToolResult(tool_name="platform_dispatch", content="Need a valid platform and task.", success=False)
        plan = build_plan(platform, task, cwd)
        header = f"Plan for {platform} ({plan.mode}){'' if plan.verified else ' - flags NOT verified'}: {plan.instructions}"
        if not params.get("execute"):
            return ToolResult(tool_name="platform_dispatch", content=header)
        result = run_plan(plan, cwd=str(cwd))
        body = result.output if result.ok else f"{result.note}\n{result.output}".strip()
        return ToolResult(
            tool_name="platform_dispatch",
            content=f"{header}\n\n{body}",
            success=result.ok,
        )
