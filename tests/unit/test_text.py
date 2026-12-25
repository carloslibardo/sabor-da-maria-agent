from decimal import Decimal

import pytest

from sabor.text import brl, contains, money_in, norm, numbers_in, parse_decimal, qty


def test_norm_strips_accents_case_and_punctuation():
    assert norm("  Açafrão em pó (Cúrcuma)! ") == "acafrao em po curcuma"


def test_contains_matches_whole_words_only():
    assert contains("Eu não tenho forno, não", "nao tenho forno")
    assert not contains("comprei um forninho", "forno")
    assert not contains("qualquer coisa", "")


@pytest.mark.parametrize(
    "text, expected",
    [
        ("custa R$ 12,90 hoje", {"12.90"}),
        ("R$1.234,56", {"1234.56"}),
        ("R$ 24.9", {"24.90"}),
        ("R$ 1.500", {"1500.00"}),
        ("paguei 15 reais e depois 7,50 reais", {"15.00", "7.50"}),
        ("de R$ 19,90 a R$ 25", {"19.90", "25.00"}),
        ("tenho 4 bocas e 90 minutos", set()),
        ("sobram R$ 65,00 e 10 centavos", {"65.10"}),
        ("sobram R$ 65 e 10 centavos", {"65.10"}),
        ("sobram 65 reais e 10 centavos", {"65.10"}),
        ("são R$ 1.234,00 e 5 centavos", {"1234.05"}),
        ("R$ 65,20 e 10 centavos de troco", {"65.20"}),
        ("R$ 65,00 e 10 colheres", {"65.00"}),
        ("R$ 5,00 e 50 centavos é a tampa", {"5.00"}),
        ("R$ 14,00 e 50 centavos pela sacola", {"14.00"}),
        ("R$ 4,00 e 50 centavos a tampa", {"4.00"}),
        ("R$ 5,00 e 13 centavos por porção", {"5.13"}),
        ("R$ 5,00 e 13 centavos a porção", {"5.13"}),
        ("R$ 5,00 e 13 centavos de lucro", {"5.13"}),
        ("R$ 65,00 e R$ 10,00", {"65.00", "10.00"}),
    ],
)
def test_money_in(text, expected):
    assert money_in(text) == {Decimal(v) for v in expected}


def test_brl():
    assert brl(Decimal("1234.5")) == "R$ 1.234,50"
    assert brl(Decimal("-0.5")) == "-R$ 0,50"
    assert brl(Decimal("5.125")) == "R$ 5,13"


@pytest.mark.parametrize(
    "text, expected",
    [
        ("2 xícaras", ["2"]),
        ("1 e 1/2 xícara", ["1.5"]),
        ("½ cebola", ["0.5"]),
        ("1½ kg", ["1.5"]),
        ("1/4 de xícara", ["0.25"]),
        ("1,5 kg ou 1.500 g", ["1.5", "1500"]),
        ("sal a gosto", []),
    ],
)
def test_numbers_in(text, expected):
    assert numbers_in(text) == [Decimal(v) for v in expected]


def test_parse_decimal_accepts_both_notations():
    assert parse_decimal("24,90") == Decimal("24.90")
    assert parse_decimal(24.9) == Decimal("24.9")
    assert parse_decimal("1.234,50") == Decimal("1234.50")
    with pytest.raises(ValueError):
        parse_decimal("abc")
    with pytest.raises(ValueError):
        parse_decimal("NaN")


def test_qty_uses_kitchen_friendly_units():
    assert qty(Decimal("1500"), "g") == "1,5 kg"
    assert qty(Decimal("300"), "g") == "300 g"
    assert qty(Decimal("2.5"), "g") == "2,5 g"
    assert qty(Decimal("1000"), "ml") == "1 L"
    assert qty(Decimal("3"), "un") == "3 un"
