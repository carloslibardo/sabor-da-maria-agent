"""She tells the truth in many ways, the agent asks what the tools tell it to ask, and the account ends equal to what she really paid."""

import random
import re
from decimal import Decimal

import pytest

from sabor import purchases
from sabor.consultant import SaborError
from sabor.text import brl

from .test_purchases import CHICKEN, price
from .test_purchases_open_question import packs

YES = ["sim", "isso", "certo", "isso mesmo", "sim, comprei", "sim senhora", "tá certo", "sim, {n} pacotes", "isso, {total} reais"]
VAGUE = ["acho que sim", "não", "peraí, deixa eu ver", "sim, vou fazer amanhã"]
EACH = 20


class Maria:
    """What she really has, and how she says it. ``k`` came now for ``paid``; ``n`` and ``total`` are everything."""

    def __init__(self, r: random.Random):
        self.r, self.n, self.total, self.k, self.paid, self.told = r, 0, 0, 0, 0, {}

    def buys(self) -> tuple[str, bool, dict]:
        self.k = self.r.randint(1, 3)
        self.paid = self.k * EACH + self.r.choice([0, 0, 0, -2, 3])
        first, usual = not self.n, self.paid == self.k * EACH
        self.n, self.total = self.n + self.k, self.total + self.paid
        words = ["comprei {k} pacotes de frango", "peguei {k} pacotes de frango hoje", "comprei {k} frangos"][: 3 if usual else 2]
        if not first:
            words = [
                "comprei mais {k} pacotes de frango",
                "peguei mais {k} pacotes de frango",
                "agora comprei {k} pacotes de frango",
            ]
        said = self.r.choice(words) + ("" if usual else self.r.choice([" por {paid} reais", ", paguei {paid} reais"]))
        return self.fill(said), True, self.fields(packs=self.k, paid=None if usual else self.paid)

    def gives_back(self) -> tuple[str, bool, dict]:
        one = self.n > 1 and self.r.random() < 0.6
        left = self.n - 1 if one else 0
        self.total, self.n = round(self.total * left / self.n), left
        return ("devolvi um frango" if one else self.r.choice(["devolvi o frango", "devolvi todos os frangos"])), False, {}

    def answers(self, asked: str) -> tuple[str, bool, dict]:
        if asked.endswith("certo?"):
            if self.agrees(asked):
                return self.fill(self.r.choice(YES)), bool(self.n), {}
            if self.r.random() < 0.3:
                return self.r.choice(VAGUE), True, {}
            if not self.n:
                return "não, não fiquei com nenhum", False, {}
            words = ["não, no total são {n} e paguei {total} reais", "não, são {n} pacotes no total, por {total} reais"]
            return self.fill(self.r.choice(words)), True, self.fields(packs=self.n, paid=self.total)
        if "quantas" in asked.lower() and "além do que" not in asked.lower():
            if not self.n:
                return "nenhum", False, {}
            words = ["{n}, paguei {total} reais", "{n} pacotes, {total} reais", "no total {n}, por {total} reais"]
            return self.fill(self.r.choice(words)), True, self.fields(packs=self.n, paid=self.total)
        if "quantas" in asked.lower():
            return self.fill("{k}, por {paid} reais"), True, self.fields(packs=self.k, paid=self.paid)
        raise AssertionError(asked)

    def agrees(self, asked: str) -> bool:
        if not self.n:
            return "nenhuma" in asked
        return re.search(rf"\b{self.n} embalage", asked) is not None and brl(Decimal(self.total)) in asked

    def fields(self, **said) -> dict:
        """The model forgets a number now and then."""
        self.told = {k: v for k, v in said.items() if v is not None}
        return {k: v for k, v in self.told.items() if self.r.random() > 0.1}

    def fill(self, words: str) -> str:
        words = words.format(k=self.k, n=self.n, paid=self.paid, total=self.total)
        return re.sub(r"\b1 (pacote|frango)s", r"1 \1", words)


def turn(table, maria, words, yes, fields) -> str:
    """One message of hers. Returns what the tool tells the agent to ask."""
    table.says(words)
    for sent in (fields, maria.told):
        try:
            result = table.agent.purchase_done("s1", yes, words, [{"ingredient": CHICKEN, **sent}])
            return result.get("pergunte", "")
        except SaborError as refused:
            fix = refused.payload["como_resolver"]
            if "“" in fix and not (fix.startswith("envie") and sent != maria.told):
                return fix.split("“")[1].split("”")[0]
            assert "envie" in fix and sent != maria.told, refused.payload  # the model left a number out, and sends it now
    raise AssertionError(words)


@pytest.mark.parametrize("seed", range(40))
def test_the_account_ends_with_what_she_paid(table, seed):
    r = random.Random(seed)
    maria, talk = Maria(r), []
    table.kitchen_is_ready()
    price(table, CHICKEN, EACH)
    table.escondidinho(ingredients=[{"name": CHICKEN, "quantity": 2 + r.randint(1, 3), "unit": "kg"}])
    if r.random() < 0.5:
        table.accepts()
    for _ in range(r.randint(2, 4)):
        said = maria.gives_back() if maria.n and r.random() < 0.3 else maria.buys()
        for _ in range(9):
            asked = turn(table, maria, *said)
            talk.append((said, asked, [(p, t) for p, t in rows(table)]))
            if not asked and not saved_right(table, maria):
                asked = next(iter(re.findall(r"“([^”]*)”", " ".join(table.agent.menu_summary()["alertas"]))), "")
            if not asked:
                break
            table.asks(asked)
            said = maria.answers(asked)
        assert saved_right(table, maria), (maria.n, maria.total, talk)
        table.asks("Anotado.")


def rows(table):
    return [(r["packs"], r["total"]) for r in table.store.read().get("purchases", [])]


def saved_right(table, maria) -> bool:
    paid = sum((Decimal(t) for _, t in rows(table)), Decimal(0))
    return (packs(table), paid) == (maria.n, maria.total) and not purchases.waiting(table.store.read())
