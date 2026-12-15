from decimal import Decimal

import pytest

from sabor.pantry import Pantry, load_pantry

from .helpers import PRICE_HEADER, REAL_SHEET, STOCK_HEADER, write_xlsx


@pytest.fixture(scope="module")
def pantry() -> Pantry:
    return load_pantry(REAL_SHEET)


@pytest.mark.parametrize(
    "name, unit, stock, unit_cost",
    [
        ("Arroz branco tipo 1", "g", "5000", "0.00498"),
        ("Peito de frango", "g", "2000", "0.014"),
        ("Ovos", "un", "30", "0.8"),
        ("Alcaparras", "g", "2000", "0.041"),
        ("Leite ninho em pó", "g", "400", "0.03795"),
        ("Azeite de oliva extra virgem", "ml", "500", "0.06198"),
        ("Leite integral", "ml", "2000", "0.005"),
    ],
)
def test_unit_cost_from_both_tabs(pantry, name, unit, stock, unit_cost):
    item = pantry.get(name)
    assert (item.unit, item.stock, item.unit_cost) == (unit, Decimal(stock), Decimal(unit_cost))


def test_float_noise_in_the_sheet_is_rounded_to_cents(pantry):
    assert pantry.get("Cobertura de chocolate").paid == Decimal("79.90")


def test_unknown_pack_size_is_the_only_warning_in_the_real_sheet(pantry):
    assert len(pantry.items) == 37
    assert [i.name for i in pantry.items.values() if i.pack_unknown] == ["Cobertura de chocolate"]
    assert len(pantry.warnings) == 1 and "Cobertura de chocolate" in pantry.warnings[0]


@pytest.mark.parametrize(
    "asked, found",
    [
        ("ovo", "Ovos"),
        ("ovos batidos", "Ovos"),
        ("cebola média picada", "Cebola"),
        ("dentes de alho amassados", "Alho"),
        ("manteiga sem sal", "Manteiga"),
        ("muçarela ralada", "Queijo mussarela"),
        ("fubá", "Polenta (fubá)"),
        ("carne moída", "Carne moída (patinho)"),
        ("batatas em cubos", "Batata"),
        ("leite em pó", "Leite ninho em pó"),
        ("cheiro-verde a gosto", "Salsinha (cheiro-verde)"),
    ],
)
def test_matches_everyday_names(pantry, asked, found):
    assert pantry.match(asked).item.name == found


@pytest.mark.parametrize("asked", ["leite condensado", "batata palha", "farinha de rosca", "caldo de galinha"])
def test_similar_names_are_only_candidates(pantry, asked):
    match = pantry.match(asked)
    assert match.item is None and match.candidates


def test_unrelated_name_has_no_candidates(pantry):
    match = pantry.match("creme de leite fresco")
    assert match.item is None
    assert pantry.match("requeijão").candidates == []


def _sheet(tmp_path, stock, prices):
    return write_xlsx(tmp_path / "d.xlsx", {"Despensa": [STOCK_HEADER, *stock], "Precos": [PRICE_HEADER, *prices]})


def test_reports_inconsistencies(tmp_path):
    path = _sheet(
        tmp_path,
        [["Arroz", 5, "kg"], ["Feijão", 1, "kg"], ["Feijão", 2, "kg"], ["Óleo", 1, "L"], ["Sal", 3, "kg"], ["Açúcar", "x", "kg"]],
        [["Feijão", 3, "kg", 27], ["Óleo", 1, "kg", 9], ["Sal", 1, "kg", 2], ["Açúcar", 1, "kg", 4], ["Milho", 1, "kg", 5]],
    )
    pantry = load_pantry(path)
    text = " | ".join(pantry.warnings)
    for fragment in (
        "Arroz: sem preço",
        "Feijão: aparece mais de uma vez",
        "Óleo: unidades diferentes",
        "Sal: estoque maior",
        "Açúcar: quantidade inválida",
        "Milho: está em Precos mas não na Despensa",
    ):
        assert fragment in text
    assert set(pantry.items) == {"feijao", "sal"}


def test_partial_use_keeps_the_purchase_unit_cost(tmp_path):
    pantry = load_pantry(_sheet(tmp_path, [["Arroz", 2, "kg"]], [["Arroz", 5, "kg", 25]]))
    assert pantry.get("Arroz").stock == 2000
    assert pantry.get("Arroz").unit_cost == Decimal("0.005")


def test_corrections(pantry):
    fixed = pantry.corrected({"cobertura de chocolate": {"pack": "1000", "unit": "g"}, "leite integral": {"stock": "0"}})
    item = fixed.get("Cobertura de chocolate")
    assert (item.unit, item.stock, item.unit_cost, item.pack_unknown) == ("g", Decimal(1000), Decimal("0.0799"), False)
    assert fixed.get("Leite integral").stock == 0
    assert pantry.get("Leite integral").stock == 2000
