import pytest

from sabor.catalog import OPERATIONAL, declared, detect, resolve


@pytest.mark.parametrize(
    "steps, keys",
    [
        ("Leve ao forno preaquecido a 200 graus por 30 minutos", {"forno"}),
        ("Asse até dourar e deixe gratinar", {"forno"}),
        ("Cozinhe na panela de pressão por 25 minutos depois de pegar pressão", {"panela_de_pressao"}),
        ("Bata tudo no liquidificador", {"liquidificador"}),
        ("Coloque na airfryer a 180 graus", {"air_fryer"}),
        ("Prepare o molho branco e reserve", {"molho_bechamel"}),
        ("Passe na farinha de rosca e frite por imersão", {"empanar", "fritura_imersao"}),
        ("Sele a carne e sirva ao ponto", {"ponto_da_carne"}),
        ("Abra a massa fresca com o rolo", {"massa_fresca"}),
        ("Sove a massa e deixe crescer", {"massa_de_pao"}),
        ("Bata as claras em neve na batedeira", {"claras_em_neve", "batedeira"}),
        ("Leve ao congelador até firmar", {"freezer"}),
        ("Refogue a cebola e junte o arroz", set()),
        ("Sirva com queijo passado no ralador e assinale o ponto do sal", set()),
    ],
)
def test_detect(steps, keys):
    assert {r.key for r in detect(steps)} == keys


def test_declared_names_reach_the_same_requirement():
    assert resolve("Forno pré-aquecido", "equipment").key == "forno"
    assert resolve("molho bechamel", "technique").key == "molho_bechamel"


def test_unlisted_requirement_is_kept_with_a_generic_question():
    item = resolve("Maçarico", "equipment")
    assert item.key == "macarico" and "maçarico" in item.question.lower()


def test_basic_tools_are_not_questions():
    assert declared(["panela média", "faca", "fogão", "Forno"], [], "").keys() == {"forno"}


def test_declared_and_detected_are_joined():
    found = declared(["liquidificador"], [], "leve ao forno")
    assert {k: v["origin"] for k, v in found.items()} == {"liquidificador": "declared", "forno": "detected"}


def test_five_operational_facts():
    assert list(OPERATIONAL) == ["bocas", "gas", "energia", "espaco_geladeira", "tempo_por_sessao"]
