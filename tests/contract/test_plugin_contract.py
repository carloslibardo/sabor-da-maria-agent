"""The profile against the real Hermes: plugin loading, toolset, allowlist, hooks and dispatch.

Run with the Python of the Hermes install, from the Hermes checkout, after ``hermes profile install``:

    cd ~/src/hermes-agent && <hermes venv>/bin/python -m pytest <repo>/tests/contract -q

The profile is copied to a temporary HERMES_HOME first, so the run leaves the installed profile untouched.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

pytest.importorskip("hermes_cli.plugins", reason="needs the Python of a Hermes install")

PROFILE = Path(os.environ.get("SABOR_PROFILE", Path.home() / ".hermes" / "profiles" / "sabor"))
TOOLS = {
    "pantry_view",
    "pantry_update",
    "recipe_register",
    "dish_check",
    "kitchen_confirm",
    "purchase_quote",
    "purchase_done",
    "dish_decide",
    "dish_feedback",
    "agent_feedback",
    "price_scenarios",
    "price_choose",
    "kitchen_costs",
    "menu_summary",
}
ALLOWED = {"sabor", "web", "skills", "memory", "session_search"}


@pytest.fixture(scope="module")
def hermes(tmp_path_factory):
    if not (PROFILE / "distribution.yaml").exists():
        pytest.skip(f"profile not installed at {PROFILE}")
    home = tmp_path_factory.mktemp("hermes-home")
    shutil.copytree(PROFILE, home, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.rmtree(home / "sabor-da-maria", ignore_errors=True)
    previous = os.environ.get("HERMES_HOME")
    os.environ["HERMES_HOME"] = str(home)
    from hermes_cli import plugins

    plugins._reset_plugin_managers_for_tests()
    plugins.discover_plugins(force=True)
    from tools.registry import registry

    yield plugins, registry, home
    plugins._reset_plugin_managers_for_tests()
    if previous is None:
        os.environ.pop("HERMES_HOME", None)
    else:
        os.environ["HERMES_HOME"] = previous


def test_plugin_loads_without_errors(hermes):
    plugins, _, _ = hermes
    failed = plugins.failed_plugin_loads_nowait() or []
    assert not [p for p in failed if "sabor" in str(getattr(p, "name", p))]


def test_every_tool_is_in_the_sabor_toolset(hermes):
    _, registry, _ = hermes
    assert {name: registry.get_toolset_for_tool(name) for name in TOOLS} == dict.fromkeys(TOOLS, "sabor")


def test_every_schema_is_accepted_by_hermes(hermes):
    _, registry, _ = hermes
    names = {d.get("function", d).get("name") for d in registry.get_definitions(TOOLS, quiet=True)}
    assert names == TOOLS


def test_no_platform_gets_a_tool_outside_the_allowlist(hermes):
    """The final tool list, as the gateway builds it. Plugin platforms bring their own bundles, with a terminal inside."""
    from hermes_cli.config import load_config_readonly
    from hermes_cli.platforms import get_all_platforms
    from tools.schemas import get_tool_definitions
    from tools.toolsets import _get_platform_tools, resolve_toolset

    config = load_config_readonly()
    allowed = set().union(*(resolve_toolset(name) for name in ALLOWED))
    assert allowed >= TOOLS
    for platform in get_all_platforms():
        definitions = get_tool_definitions(
            enabled_toolsets=sorted(_get_platform_tools(config, platform)),
            disabled_toolsets=config["agent"]["disabled_toolsets"],
            quiet_mode=True,
        )
        names = {d["function"]["name"] for d in definitions}
        assert names <= allowed, platform
        assert platform not in config["platform_toolsets"] or names == allowed, platform


def test_dispatch_hands_the_session_to_the_tool(hermes):
    plugins, registry, _ = hermes
    said = {"facts": [{"fact": "forno", "status": "yes", "quote": "tenho forno sim"}]}
    plugins.invoke_hook(
        "pre_llm_call", session_id="contract-1", user_message="tenho forno sim", conversation_history=[], is_first_turn=True
    )
    assert "não encontrei" in registry.dispatch("kitchen_confirm", said, session_id="another-session")
    saved = json.loads(registry.dispatch("kitchen_confirm", said, session_id="contract-1"))
    assert saved["cozinha"] == ["forno: sim"]


def test_invalid_arguments_are_refused_before_the_tool(hermes):
    _, registry, _ = hermes
    result = registry.dispatch("dish_decide", {"dish": 3}, session_id="contract-1")
    assert "error" in str(result).lower() or "erro" in str(result).lower()


def test_hooks_inject_the_state_and_flag_invented_amounts(hermes):
    plugins, _, _ = hermes
    context = plugins.invoke_hook(
        "pre_llm_call", session_id="contract-2", user_message="oi", conversation_history=[], is_first_turn=True
    )
    assert any("estado_sabor_da_maria" in str(c) for c in context)
    changed = plugins.invoke_hook(
        "transform_llm_output", response_text="Cobre R$ 47,13.", session_id="contract-2", model="m", platform="cli"
    )
    assert any("R$ 47,13" in str(c) and "⚠️" in str(c) for c in changed)


def test_summary_command_is_registered(hermes):
    plugins, _, _ = hermes
    assert plugins.plugin_command_absent_nowait("cardapio") is False


def test_profile_lists_the_four_skills():
    hermes_bin = shutil.which("hermes")
    if not hermes_bin:
        pytest.skip("hermes is not on PATH")
    env = {k: v for k, v in os.environ.items() if k != "HERMES_HOME"}
    run = subprocess.run([hermes_bin, "-p", "sabor", "skills", "list"], capture_output=True, text=True, timeout=120, env=env)
    listed = run.stdout + run.stderr
    for skill in ("consultoria-cardapio", "entrevista-cozinha", "pesquisa-receitas", "precificacao-delivery"):
        assert skill in listed
