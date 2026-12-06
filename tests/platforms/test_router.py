# ruff: noqa: E501
from __future__ import annotations

import json

from openjarvis.platforms import analyze_task, build_plan, recommend, run_plan
from openjarvis.platforms.profiles import load_profiles

ALL_UP = {
    "openjarvis": lambda: True,
    "claude_code_fcc": lambda: True,
    "freebuff": lambda: True,
    "desktop_assistant": lambda: None,
}


def best(task, probes=ALL_UP):
    return recommend(task, probes=probes).best.profile.id


def test_refactor_goes_to_coding_agent():
    assert best("refactor the auth module across the repo and fix the failing tests") == "claude_code_fcc"


def test_voice_desktop_goes_to_doit():
    assert best("open YouTube and play some music") == "desktop_assistant"


def test_research_goes_to_native():
    assert best("research and compare note-taking apps, summarise the pros and cons") == "openjarvis"


def test_sensitive_code_avoids_hosted_platforms():
    rec = recommend("fix the bug in our confidential billing code with the api key in it", probes=ALL_UP)
    ids = [s.profile.id for s in rec.ranked]
    assert ids.index("openjarvis") < ids.index("freebuff")
    assert rec.analysis.sensitive


def test_unavailable_platform_is_demoted_and_flagged():
    probes = dict(ALL_UP, claude_code_fcc=lambda: False)
    rec = recommend("implement a new endpoint and write tests", probes=probes)
    fcc = next(s for s in rec.ranked if s.profile.id == "claude_code_fcc")
    assert fcc.available is False
    assert any("not detected" in w for w in fcc.warnings)


def test_render_has_pros_cons_and_recommendation():
    text = recommend("implement a parser", probes=ALL_UP).render()
    assert "**Pros**" in text and "**Cons**" in text and "**Recommendation:**" in text


def test_empty_match_defaults_to_quick_chat():
    assert "quick_chat" in analyze_task("hmm").needs


def test_probe_exception_is_unknown_not_crash():
    def boom():
        raise RuntimeError("x")
    rec = recommend("fix a bug", probes=dict(ALL_UP, freebuff=boom))
    assert next(s for s in rec.ranked if s.profile.id == "freebuff").available is None


def test_overrides_file(tmp_path):
    f = tmp_path / "o.json"
    f.write_text(json.dumps({"freebuff": {"caps": {"private": 0.9, "bogus": 1}}, "nope": {}}))
    p = load_profiles(f)
    assert p["freebuff"].caps["private"] == 0.9 and "bogus" not in p["freebuff"].caps


def test_dispatch_plans_never_use_shell_and_handoff_has_no_argv():
    assert build_plan("desktop_assistant", "open gmail").argv is None
    plan = build_plan("claude_code_fcc", "x; rm -rf /")
    assert plan.argv == ["fcc-claude", "-p", "x; rm -rf /"] and not plan.verified


def test_run_plan_missing_binary_is_reported():
    plan = build_plan("claude_code_fcc", "hi")
    plan.argv[0] = "definitely-not-a-real-binary-xyz"
    res = run_plan(plan)
    assert not res.ok and "not found" in res.note


def test_tools_registered_and_read_only_router_runs():
    import importlib

    from openjarvis.core.registry import ToolRegistry
    from openjarvis.tools import platform_router as mod

    importlib.reload(mod)  # conftest clears registries between tests
    tool = ToolRegistry.get("platform_router")()
    res = tool.execute(task="fix a bug in my python script")
    assert res.success and "Ranking" in res.content
    dispatch = ToolRegistry.get("platform_dispatch")()
    plan_only = dispatch.execute(platform="desktop_assistant", task="open gmail")
    assert plan_only.success and "handoff" in plan_only.content
    assert dispatch.spec.requires_confirmation is True
