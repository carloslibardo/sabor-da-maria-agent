from decimal import Decimal

import pytest

from sabor.units import Converted, convert, parse_pack


@pytest.mark.parametrize(
    "label, expected",
    [
        ("kg", (Decimal(1000), "g")),
        ("L", (Decimal(1000), "ml")),
        ("balde 2kg", (Decimal(2000), "g")),
        ("un 500g", (Decimal(500), "g")),
        ("un 500ml", (Decimal(500), "ml")),
        ("lata 395 g", (Decimal(395), "g")),
        ("un", (Decimal(1), "un")),
        ("dúzia", (Decimal(12), "un")),
    ],
)
def test_parse_pack(label, expected):
    assert parse_pack(label) == expected


def test_parse_pack_rejects_unknown_unit():
    assert parse_pack("punhado") is None


@pytest.mark.parametrize(
    "quantity, unit, base, key, expected, estimated",
    [
        ("1.5", "kg", "g", "peito de frango", "1500", False),
        ("500", "gramas", "g", "batata", "500", False),
        ("3", "", "un", "ovos", "3", False),
        ("3", "unidades", "un", "ovos", "3", False),
        ("2", "xícaras (chá)", "g", "farinha de trigo", "240", True),
        ("1", "colher de sopa", "ml", "oleo de soja", "15", True),
        ("2", "colheres (sopa)", "ml", "oleo de soja", "30", True),
        ("4", "dentes", "g", "alho", "20", True),
        ("1", "un", "g", "cebola", "150", True),
        ("92", "g", "ml", "oleo de soja", "100", True),
    ],
)
def test_convert(quantity, unit, base, key, expected, estimated):
    assert convert(Decimal(quantity), unit, base, key) == Converted(Decimal(expected), estimated)


def test_convert_refuses_to_guess():
    assert convert(Decimal(1), "un", "g", "cobertura de chocolate") is None
    assert convert(Decimal(1), "xícara", "g", "couve") is None
    assert convert(Decimal(1), "punhado", "g", "sal") is None
    assert convert(Decimal(200), "g", "un", "ovos") is None
