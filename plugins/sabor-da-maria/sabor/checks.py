"""Refusals that explain the way out, and the validation of numbers that come from the model."""

from __future__ import annotations

from decimal import Decimal

from .text import parse_decimal


class SaborError(Exception):
    """A request the rules refuse, with the way out."""

    def __init__(self, problem: str, fix: str, **details: object) -> None:
        super().__init__(problem)
        self.payload = {"ok": False, "erro": problem, "como_resolver": fix, **details}


def positive(value: object, what: str, zero: bool = False) -> Decimal:
    try:
        number = parse_decimal(value)
    except ValueError:
        number = Decimal(-1)
    if number < 0 or (number == 0 and not zero):
        raise SaborError(f"{what}: “{value}” não serve", "envie um número maior que zero")
    return number


def whole(value: object, what: str, zero: bool = False) -> int:
    number = positive(value, what, zero)
    if number != number.to_integral_value():
        raise SaborError(f"{what}: “{value}” precisa ser um número inteiro", "arredonde para baixo")
    return int(number)
