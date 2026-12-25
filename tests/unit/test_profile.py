"""The files of the profile: what Hermes reads before the plugin says anything."""

from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).parents[2]
CONFIG = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
MANIFEST = yaml.safe_load((ROOT / "distribution.yaml").read_text(encoding="utf-8"))
SKILLS = sorted((ROOT / "skills").glob("*/SKILL.md"))
INDEX_LIMIT = 60  # skills.index_desc_limit of Hermes: the model sees only this much until it opens the skill


def test_every_owned_file_exists():
    assert [p for p in MANIFEST["distribution_owned"] if not (ROOT / p).exists()] == []


def test_the_forty_skills_of_hermes_stay_out():
    assert ".no-bundled-skills" in MANIFEST["distribution_owned"]


def test_an_older_hermes_is_refused():
    assert MANIFEST["hermes_requires"] == ">=1.0.4"


@pytest.mark.parametrize("path", SKILLS, ids=lambda p: p.parent.name)
def test_the_index_shows_the_whole_description_and_when_to_use_it(path):
    front = yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])
    assert front["name"] == path.parent.name
    assert len(front["description"]) <= INDEX_LIMIT and front["description"].startswith("Use ")


def test_nobody_writes_to_her_memory_unattended():
    assert CONFIG["memory"] == {"memory_enabled": True, "user_profile_enabled": True, "nudge_interval": 0}
    assert CONFIG["skills"]["write_approval"] is True


def test_channels_show_neither_tools_nor_memory_notices():
    display = CONFIG["display"]
    assert display["memory_notifications"] == "off"
    channels = set(CONFIG["platform_toolsets"]) - {"cli"}
    assert {c: display["platforms"][c]["tool_progress"] for c in channels} == dict.fromkeys(channels, "off")


def test_the_terminal_does_not_show_the_model_thinking_in_english():
    assert CONFIG["display"]["show_reasoning"] is False


def test_a_busy_computer_gets_time_to_load_the_plugin():
    """Past this deadline Hermes opens the conversation without the plugin, so without any of the rules in code."""
    assert CONFIG["plugins"]["load_timeout_seconds"] == 120


def skill(name: str) -> str:
    return " ".join((ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8").split())


def test_a_rough_price_is_confirmed_right_away():
    """She said "uns R$ 8,00", the agent told her to come back with the label, and she never saw a price for the dish."""
    assert "Se o preço é aproximado, seu ou dela" in skill("consultoria-cardapio")
    assert "Não espere ela ir ao mercado para ver a etiqueta" in skill("consultoria-cardapio")


def test_the_same_product_is_linked_to_the_pantry_in_the_first_registration():
    """The texts sent the model to a second call for it, and each registration takes some 15 seconds."""
    assert "preencha `pantry_item` já no primeiro registro. Se é só parecido, deixe vazio" in skill("pesquisa-receitas")


def test_no_link_without_an_opened_page_and_no_note_to_self():
    assert "Se não abriu, explique sem link. Nunca escreva na mensagem um lembrete seu" in skill("pesquisa-receitas")
    assert "Receita ou dica da internet tem link de uma página que você abriu" in (ROOT / "SOUL.md").read_text(encoding="utf-8")


def test_without_the_plugin_the_agent_stops_instead_of_talking_without_the_rules():
    """SOUL.md is the only text of the profile that is there when the plugin did not load. A recorded conversation went on for 13 messages."""
    soul = " ".join((ROOT / "SOUL.md").read_text(encoding="utf-8").split())
    assert "sem esse bloco **e** você não tem a ferramenta `dish_check`, suas contas estão fora do ar" in soul
    assert "Não entreviste, não sugira prato, compra nem preço, e não guarde nada" in soul
