"""Stock lots, purchases and dish cost. Replaying the accepted dishes always gives the current stock and budget."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

from .pantry import Pantry
from .text import CENT

ZERO = Decimal(0)
BUDGET = Decimal("80.00")
SMALLEST_WEIGHED = Decimal(50)  # nobody weighs 10 g of cheese for her, so a price per kilo buys at least this much


@dataclass(frozen=True)
class Need:
    key: str
    name: str
    quantity: Decimal | None
    unit: str
    problem: str = ""
    to_taste: bool = False
    estimated: bool = False
    at_home: bool = False  # a seasoning that she has and the spreadsheet does not list
    short: Decimal = ZERO  # what the package she bought for it weighs less than planned: the dish makes do without it
    own: Decimal = (
        ZERO  # what a cooked dish used and nobody knew that she had: not bought, and not taken from what she bought later
    )


@dataclass(frozen=True)
class Offer:
    name: str
    pack: Decimal
    unit: str
    price: Decimal
    source: str
    by_weight: bool = False  # ``price`` is for ``pack``, and she may buy less than that: "100 reais o quilo"
    smallest: Decimal = ZERO  # sizes on the shelf, when she told them
    largest: Decimal = ZERO
    separate: bool = False  # two packages of fixed sizes, and nothing between them

    def purchase(self, missing: Decimal) -> tuple[int, Decimal, Decimal]:
        """Packages, quantity and total to pay for at least ``missing``."""
        if not self.by_weight:
            packs = int((missing / self.pack).to_integral_value(ROUND_CEILING))
            return packs, packs * self.pack, packs * self.price
        most = int((missing / self.largest).to_integral_value(ROUND_CEILING)) if self.largest else 1
        packs, quantity = most, max(missing, most * (self.smallest or SMALLEST_WEIGHED))
        if self.separate:
            quantity, packs = min(self._mix(missing, large) for large in range(most + 1))
        return packs, quantity, (quantity / self.pack * self.price).quantize(CENT, ROUND_HALF_UP)

    def _mix(self, missing: Decimal, large: int) -> tuple[Decimal, int]:
        """Quantity and packages with this many of the large size, and the rest in small ones."""
        rest = max(ZERO, missing - large * self.largest)
        small = int((rest / self.smallest).to_integral_value(ROUND_CEILING))
        return large * self.largest + small * self.smallest, large + small


@dataclass(frozen=True)
class Problem:
    kind: str
    name: str


@dataclass
class Lot:
    quantity: Decimal
    unit: str
    unit_cost: Decimal


@dataclass
class Line:
    need: Need
    from_stock: Decimal = ZERO
    to_buy: Decimal = ZERO
    packs: int = 0
    bought: Decimal = ZERO  # what comes home in those packages
    offer: Offer | None = None  # the price that was used, when something is bought
    purchase_total: Decimal = ZERO
    cost: Decimal = ZERO


@dataclass
class Plan:
    lines: list[Line] = field(default_factory=list)
    problems: list[Problem] = field(default_factory=list)

    @property
    def cost(self) -> Decimal:
        return sum((line.cost for line in self.lines), ZERO)

    @property
    def purchase_total(self) -> Decimal:
        return sum((line.purchase_total for line in self.lines), ZERO)


class Ledger:
    def __init__(self, pantry: Pantry, offers: dict[str, Offer]) -> None:
        self._offers = offers
        self._lots = {key: [Lot(item.stock, item.unit, item.unit_cost)] for key, item in pantry.items.items()}
        self.spent = ZERO

    def available(self, key: str) -> Decimal:
        return sum((lot.quantity for lot in self._lots.get(key, [])), ZERO)

    def plan(self, needs: list[Need]) -> Plan:
        """What a dish takes from the pantry, what it buys and what it costs. Changes nothing."""
        return copy.deepcopy(self).commit(needs)

    def bought(self, key: str, quantity: Decimal, total: Decimal, offer: Offer) -> None:
        """What she already brought home: paid once, at that price, whatever is quoted later."""
        self._lots.setdefault(key, []).append(Lot(quantity, offer.unit, offer.price / offer.pack))
        self.spent += total

    def commit(self, needs: list[Need], paid: dict[str, Offer] | None = None) -> Plan:
        """``paid`` holds the prices of a dish already cooked."""
        plan, current = Plan(), self._offers
        self._offers = current | (paid or {})
        for need in needs:
            plan.lines.append(self._take(need, plan))
        self._offers = current
        self.spent += plan.purchase_total
        return plan

    def count(self, key: str, quantity: Decimal) -> None:
        """She counted what is left. Less than expected comes off the oldest lot; more has the cost of the pantry."""
        lots, extra = self._lots.get(key), quantity - self.available(key)
        if not lots:  # never bought and not in the spreadsheet
            return
        if extra >= 0:
            lots[0].quantity += extra
            return
        for lot in lots:
            lost = min(lot.quantity, -extra)
            lot.quantity -= lost
            extra += lost

    def _take(self, need: Need, plan: Plan) -> Line:
        line, problems = Line(need), plan.problems
        if need.at_home:
            return line
        if need.problem:
            problems.append(Problem(need.problem, need.name))
            return line
        lots = self._lots.setdefault(need.key, [])
        if need.to_taste and need.quantity is None:
            if not any(lot.quantity for lot in lots) and not need.own:
                self._buy(need, line, Decimal(1), plan)
                line.to_buy = line.cost = ZERO
            return line
        offer, own = self._offers.get(need.key), min(need.own, need.quantity)
        usual = lots[0].unit_cost if lots else offer.price / offer.pack if offer else ZERO
        missing, line.cost = need.quantity - own, own * usual  # not bought, and it costs the dish the same
        for lot in lots:
            if lot.unit != need.unit:
                problems.append(Problem("unit", need.name))
                return line
            used = min(lot.quantity, missing)
            lot.quantity -= used
            missing -= used
            line.from_stock += used
            line.cost += used * lot.unit_cost
        if missing > 0 and lots and missing <= need.short:  # paid in full, so it costs the dish the same
            line.cost += missing * lots[0].unit_cost  # ``count`` took it off the oldest lot
        elif missing > 0:
            self._buy(need, line, missing, plan)
        return line

    def _buy(self, need: Need, line: Line, missing: Decimal, plan: Plan) -> None:
        line.to_buy, problems = missing, plan.problems
        offer = self._offers.get(need.key)
        if offer is None:
            problems.append(Problem("price_missing", need.name))
            return
        if need.quantity is not None and offer.unit != need.unit:
            problems.append(Problem("unit", need.name))
            return
        if offer.source == "estimate":
            problems.append(Problem("price_estimated", need.name))
        line.offer = offer
        # By weight, an item listed twice in the dish is one larger purchase, and not a second smallest package.
        first = next((x for x in plan.lines if offer.by_weight and x.need.key == need.key and x.bought), line)
        before = first.bought
        if first is not line:
            first.to_buy, line.to_buy = first.to_buy + missing, ZERO
        first.packs, first.bought, first.purchase_total = offer.purchase(before + missing)
        unit_cost = offer.price / offer.pack
        line.cost += missing * unit_cost
        self._lots[need.key].append(Lot(first.bought - before - missing, offer.unit, unit_cost))
