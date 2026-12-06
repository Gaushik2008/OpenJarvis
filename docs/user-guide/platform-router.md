# Platform router

Give Jarvis a task and it works out which connected platform should take it, with pros, cons and warnings, before anything runs.

| Platform id | What it is | Jarvis can launch it? |
|---|---|---|
| `openjarvis` | Native local agents and tools | Yes, in-process |
| `claude_code_fcc` | Claude Code through Free Claude Code (`fcc-claude`) | Yes, headless (`-p`), flags unverified |
| `freebuff` | Freebuff agents | Via `@codebuff/sdk` + `CODEBUFF_API_KEY` only; the CLI has no headless mode |
| `desktop_assistant` | DO.IT voice companion | No. Hand-off text only (it has no inbound API yet) |

## Tools
- `platform_router(task)` - read-only. Returns task analysis, a ranked table, pros/cons, setup status.
- `platform_dispatch(platform, task, cwd, execute=False)` - shows the launch plan; with `execute=true` runs it. Requires confirmation. Commands are argv lists, never a shell string, with a minimal environment.

Ask in chat: "Jarvis, which platform should do: refactor the auth module and add tests?"

## How scoring works
1. `analyze_task` matches keywords to needs: coding, refactor, desktop, voice, research, long_running, quick_chat, tool_use, plus `private` when the task mentions secrets, keys, confidential data, etc.
2. Each profile in `platforms/profiles.py` has 0-1 capability weights. Fit = weighted match, 0-100.
3. Penalties: x0.6 if weak (<=0.2) at a needed capability; x0.5 if the task looks sensitive and the platform is hosted; x0.7 if the platform isn't detected (`fcc-claude` on PATH plus `127.0.0.1:8082`; `freebuff` on PATH).

The weights are judgment calls, not benchmarks. Override them:

```json
{"freebuff": {"caps": {"private": 0.4}}}
```
Save as a file and set `OPENJARVIS_PLATFORM_OVERRIDES=/path/to/file.json`.

## Known gaps
- `fcc-claude -p` and the Freebuff SDK runner (`platforms/freebuff_runner/index.mjs`) have not been run against the real tools.
- DO.IT would need a small local inbound endpoint before Jarvis can drive it.
- Task analysis is keyword-based. An LLM classifier could replace `analyze_task` later.
