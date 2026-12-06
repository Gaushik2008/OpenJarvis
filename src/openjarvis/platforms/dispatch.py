# ruff: noqa: E501
"""Turn a recommendation into a concrete launch plan, and optionally run it.

Nothing runs unless the caller passes ``execute=True``. Commands are argv lists
(never a shell string) and the task text is passed as a single argument.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

_MAX_OUTPUT = 100_000
_ENV_KEYS = ("PATH", "HOME", "USER", "LANG", "TERM", "SystemRoot", "USERPROFILE", "APPDATA", "LOCALAPPDATA")

_RUNNER = Path(__file__).resolve().parent / "freebuff_runner" / "index.mjs"


@dataclass
class LaunchPlan:
    platform_id: str
    mode: str                       # in_process | headless | sdk | handoff
    argv: Optional[List[str]] = None
    env_extra: Dict[str, str] = field(default_factory=dict)
    stdin: Optional[str] = None
    instructions: str = ""
    verified: bool = True           # False = flags assumed, not confirmed against the real tool


@dataclass
class RunResult:
    ok: bool
    output: str
    note: str = ""


def build_plan(platform_id: str, task: str, cwd: Optional[str] = None) -> LaunchPlan:
    cwd = cwd or os.getcwd()
    if platform_id == "openjarvis":
        return LaunchPlan(
            platform_id, "in_process",
            instructions="Handle this inside OpenJarvis with the native agent and tools (no external launch needed).",
        )
    if platform_id == "claude_code_fcc":
        return LaunchPlan(
            platform_id, "headless",
            argv=["fcc-claude", "-p", task],
            instructions=(
                "Runs Claude Code headless through FCC in the project directory. "
                "Assumes fcc-claude forwards `-p` to Claude Code; if it does not, run `fcc-claude` "
                "interactively and paste the task."
            ),
            verified=False,
        )
    if platform_id == "freebuff":
        return LaunchPlan(
            platform_id, "sdk",
            argv=["node", str(_RUNNER)],
            stdin=json.dumps({"prompt": task, "cwd": cwd}),
            env_extra={k: os.environ[k] for k in ("CODEBUFF_API_KEY",) if k in os.environ},
            instructions=(
                "The Freebuff CLI has no headless mode, so this uses @codebuff/sdk. Needs `npm i @codebuff/sdk` "
                "next to the runner and CODEBUFF_API_KEY set. Otherwise open `freebuff` in the project and paste the task."
            ),
            verified=False,
        )
    if platform_id == "desktop_assistant":
        return LaunchPlan(
            platform_id, "handoff",
            instructions=(
                "DO.IT has no inbound API yet, so Jarvis cannot run this for you. Say or type it to DO.IT: "
                f"\"{task}\" (typed box: Ctrl+Alt+T)."
            ),
        )
    return LaunchPlan(platform_id, "handoff", instructions="Unknown platform; run it manually.")


def _clean_env(extra: Dict[str, str]) -> Dict[str, str]:
    env = {k: os.environ[k] for k in _ENV_KEYS if k in os.environ}
    env.update(extra)
    return env


def run_plan(plan: LaunchPlan, cwd: Optional[str] = None, timeout: int = 600) -> RunResult:
    if plan.argv is None:
        return RunResult(False, "", plan.instructions)
    if shutil.which(plan.argv[0]) is None:
        return RunResult(False, "", f"`{plan.argv[0]}` not found on PATH. {plan.instructions}")
    try:
        proc = subprocess.run(  # noqa: S603 - argv list, no shell
            plan.argv,
            input=plan.stdin,
            capture_output=True,
            text=True,
            cwd=cwd or os.getcwd(),
            env=_clean_env(plan.env_extra),
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return RunResult(False, "", f"Timed out after {timeout}s.")
    except OSError as exc:
        return RunResult(False, "", f"Could not start: {exc}")
    out = (proc.stdout or "")[:_MAX_OUTPUT]
    if proc.returncode != 0:
        return RunResult(False, out, ((proc.stderr or "")[:2000]) or f"Exit code {proc.returncode}")
    return RunResult(True, out)
