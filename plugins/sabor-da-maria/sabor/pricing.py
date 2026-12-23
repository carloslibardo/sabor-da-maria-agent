"""Price rules of the challenge: the platform keeps 10%, so she receives 0.90 × price and the profit is that minus the cost."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from .text import CENT

PLATFORM_FEE = Decimal("0.10")
DEFAULT_TARGETS = (Decimal("0.40"), Decimal("0.33"), Decimal("0.28"))
MOST_PRICES = 3  # in one message: more than that is a table
LOWEST_TARGET, HIGHEST_TARGET = Decimal("0.15"), Decimal("0.60")


@dataclass(frozen=True)
class Breakdown:
    price: Decimal
    fee: Decimal
    net: Decimal
    profit: Decimal
    target: Decimal | None = None
    raw: Decimal | None = None


def portion_cost(total: Decimal, portions: int) -> Decimal:
    """Cost per portion, rounded up so that rounding never hides a loss."""
    return (total / portions).quantize(CENT, ROUND_CEILING)


def min_price(cost: Decimal) -> Decimal:
    return (cost / (1 - PLATFORM_FEE)).quantize(CENT, ROUND_CEILING)


def breakdown(price: Decimal, cost: Decimal, target: Decimal | None = None, raw: Decimal | None = None) -> Breakdown:
    fee = (price * PLATFORM_FEE).quantize(CENT, ROUND_HALF_UP)
    return Breakdown(price, fee, price - fee, price - fee - cost, target, raw)


def ending_90(value: Decimal) -> Decimal:
    """Smallest price ending in ",90" that is not below ``value``."""
    ending = Decimal("0.90")
    return max(Decimal(0), (value - ending).to_integral_value(ROUND_CEILING)) + ending


def beside(options: list[Breakdown], cost: Decimal) -> list[Breakdown]:
    """The usual prices nearest to the ones she asked about, up to three in all."""
    hers = [b.price for b in options]
    usual = [b for b in scenarios(cost) if b.price not in hers]
    nearest = sorted(usual, key=lambda b: min(abs(b.price - price) for price in hers))[: MOST_PRICES - len(hers)]
    return sorted(nearest, key=lambda b: b.price)


def scenarios(cost: Decimal, targets: tuple[Decimal, ...] = DEFAULT_TARGETS) -> list[Breakdown]:
    """One price per target share of ingredient cost, from the lowest price to the highest."""
    options: list[Breakdown] = []
    for target in sorted(targets, reverse=True):
        raw = cost / target
        price = ending_90(raw)
        if options and price <= options[-1].price:
            price = options[-1].price + 1
        options.append(breakdown(price, cost, target, raw))
    return options
