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
        ("Monte em camadas. Não vai ao forno.", set()),
        ("Bolo de geladeira, não precisa de forno nem batedeira", {"batedeira"}),
        ("Faça na frigideira, sem usar o forno", set()),
        ("Não abra o forno nos primeiros 20 minutos", {"forno"}),
        ("Não precisa preaquecer o forno", {"forno"}),
        ("Monte sem levar ao forno. Na hora de servir, leve ao forno por 5 minutos", {"forno"}),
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


@pytest.mark.parametrize(
    "steps, keys",
    [
        ("Descongele o frango na geladeira ou no micro-ondas", set()),
        ("Para reaquecer, use o forno ou o micro-ondas", set()),
        ("Use peito de frango desossado", set()),
        ("Frango congelado deve descongelar na geladeira", set()),
        ("Pode congelar por até 3 meses", set()),
        ("Confira com um termômetro se o frango chegou a 74 graus", set()),
        ("Misture com a batedeira ou um fouet", set()),
        ("Derreta o chocolate no micro-ondas", {"micro_ondas"}),
        ("Cozinhe a calda de açúcar até 118 graus no termômetro", {"caramelo", "termometro"}),
        ("Desosse a coxa antes de temperar", {"desossar"}),
        ("Leve ao freezer por 4 horas", {"freezer"}),
        ("Reaqueça o molho. Leve tudo ao forno por 20 minutos", {"forno"}),
        ("Para reaquecer, use o forno. Antes disso, asse por 40 minutos", {"forno"}),
        ("Asse no forno ou na air fryer", {"forno", "air_fryer"}),
        ("Bata no liquidificador ou no mixer", {"liquidificador"}),
    ],
)
def test_a_side_remark_on_the_page_is_not_a_requirement(steps, keys):
    assert {r.key for r in detect(steps)} == keys


def test_everyday_cooking_is_not_a_question():
    tools = ["panela grande com tampa", "chaleira", "marmitas para montar", "papel-alumínio", "concha"]
    skills = ["refogar", "cozinhar e desfiar frango", "purê de batata", "dourar frango na frigideira", "marinar frango"]
    assert declared(tools, skills, "") == {}


def test_a_hard_technique_is_still_a_question():
    skills = [
        "cozinhar na panela de pressão",
        "abrir massa fresca",
        "montar e enrolar rocambole",
        "confitar pato",
        "gratinar no forno",
    ]
    assert declared(["termômetro culinário"], skills, "").keys() == {
        "termometro",
        "panela_de_pressao",
        "massa_fresca",
        "rocambole",
        "confitar_pato",
        "forno",
    }
