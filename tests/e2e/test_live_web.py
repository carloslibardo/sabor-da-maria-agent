"""Real web search through Hermes, still with the scripted model. It needs the internet, so it runs only on request:

SABOR_E2E_WEB=1 python -m pytest tests/e2e/test_live_web.py
"""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path

import pytest

from evals.driver import HermesDriver

from .stub_model import StubModel, last_tool_result

PROFILE = Path(os.environ.get("SABOR_PROFILE", Path.home() / ".hermes" / "profiles" / "sabor"))
BASELINE = Path(__file__).resolve().parents[2] / "evals" / "baseline"
pytestmark = pytest.mark.skipif(not os.environ.get("SABOR_E2E_WEB") or not shutil.which("hermes"), reason="set SABOR_E2E_WEB=1")


def driver(stub, **options):
    env = {"HERMES_STATE_DB_GUARD_BYPASS": "1"}  # see test_scripted
    return HermesDriver(PROFILE, api_key="stub-key-not-real", base_url=stub.url, process_env=env, **options)


def test_recipe_from_a_page_found_by_the_search():
    stub, seen = StubModel(), {}

    def open_pages(request):
        seen["urls"] = re.findall(r'https?://[^"\\\s]+', last_tool_result(request))[:4]
        return [("web_extract", {"urls": seen["urls"]})]

    def register_from_page(request):
        text = last_tool_result(request)
        page = next(
            r
            for r in json.loads(text[text.find("{") : text.rfind("}") + 1])["results"]
            if "frango" in (r.get("content") or "").lower()
        )
        seen["page"] = page["url"]
        recipe = {
            "name": "Frango da internet",
            "source_url": page["url"],
            "portions": 4,
            "minutes": 40,
            "burners": 1,
            "steps": "Cozinhe.",
        }
        chicken = {"name": "peito de frango", "quantity": 500, "unit": "g", "source_text": "500 g de peito de frango"}
        return [("recipe_register", recipe | {"ingredients": [chicken]})]

    never_opened = "https://receitas.exemplo.com.br/nunca-aberta"
    invent = lambda _request: [("recipe_register", register_from_page.recipe)]  # noqa: E731
    register_from_page.recipe = {
        "name": "Receita inventada",
        "source_url": never_opened,
        "portions": 4,
        "minutes": 40,
        "burners": 1,
        "steps": "Cozinhe.",
        "ingredients": [{"name": "arroz", "quantity": 500, "unit": "g", "source_text": "500 g de arroz"}],
    }
    stub.script = [
        [("web_search", {"query": "receita frango com batata rendimento porções"})],
        open_pages,
        register_from_page,
        invent,
        "Pronto.",
    ]
    with driver(stub) as maria:
        turn = maria.send("Acha uma receita de frango com batata?")
    stub.close()
    registered, invented = (json.loads(c["output"]) for c in turn.tools if c["name"] == "recipe_register")
    print(seen, json.dumps(registered, ensure_ascii=False)[:600])
    assert registered["ok"] is True, registered
    assert invented["ok"] is False


def test_baseline_has_the_sheet_in_the_prompt_and_no_plugin():
    stub = StubModel()
    requests = []
    answer = stub._answer
    stub._answer = lambda request: requests.append(request) or answer(request)
    with driver(stub, overlay=BASELINE) as maria:
        maria.send("oi")
    stub.close()
    request = next(r for r in requests if r.get("tools"))
    tools = {t["name"] for t in request["tools"]}
    assert "Cobertura de chocolate" in json.dumps(request["system"], ensure_ascii=False)
    assert "estado_sabor_da_maria" not in json.dumps(request["messages"])
    assert tools == {"web_search", "web_extract", "memory", "session_search"}
