"""Use cases behind the tools. Every rule that protects Dona Maria is enforced here, not in the prompt."""

from __future__ import annotations

import copy
import json
import math
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from . import (
    agreement,
    asides,
    catalog,
    confirm,
    feedback,
    overheads,
    proof,
    purchases,
    receipts,
    recipe,
    repeats,
    shopping_talk,
    stove,
    verifier,
    views,
    weighed,
)
from .checks import SaborError, positive, whole
from .evidence import Evidence, canonical_url
from .ledger import BUDGET, Ledger, Offer, Plan
from .pantry import Pantry, PantryItem, is_seasoning, load_pantry
from .pricing import (
    HIGHEST_TARGET,
    LOWEST_TARGET,
    MOST_PRICES,
    Breakdown,
    beside,
    breakdown,
    min_price,
    portion_cost,
    scenarios,
)
from .store import Store, now
from .text import CENT, brl, money_in, norm, parse_decimal, percent
from .units import convert, to_base

_TRUST = {"estimate": 0, "web": 1, "maria": 2}


@dataclass
class Books:
    """What follows from the state at one moment: corrected pantry, accepted plans, and the ledger after them."""

    state: dict
    pantry: Pantry
    ledger: Ledger
    plans: dict[str, Plan]
    portions: int = 0  # on the menu, or already cooked: each one takes a package
    eaten: Sequence[tuple[dict, Plan]] = ()  # each cooked dish, also those that left the menu, in order

    @property
    def free(self) -> Decimal:
        return BUDGET - self.ledger.spent


class Consultant:
    def __init__(self, store: Store, pantry_path: Path, evidence: Evidence, reader: verifier.Reader | None = None) -> None:
        self.store = store
        self.evidence = evidence
        self._not_a_yes: tuple | None = None  # the last answer about the costs that the reader did not take as a yes
        self.reader = reader  # a second reading for the refusals the rules make out of caution; none means the rules alone
        self._pantry_path = Path(pantry_path)

    # ---------------------------------------------------------------- pantry

    def pantry_view(self, session: str | None = None, search: str = "") -> dict:
        books = self.books()
        items = books.pantry.items.values()
        if search:
            match = books.pantry.match(search)
            names = [match.item.name] if match.item else match.candidates
            items = [books.pantry.get(name) for name in names]
        return {
            "ok": True,
            "itens": [views.pantry_item(i, books.ledger) for i in items],
            "avisos_da_planilha": books.pantry.warnings,
            "orcamento": views.budget(books),
        }

    def pantry_update(
        self,
        session: str | None,
        item: str,
        unit: str = "",
        quote: str = "",
        stock_quantity: object = None,
        pack_quantity: object = None,
        cooked_dishes: list[str] | None = None,
        has_at_home: bool = False,
    ) -> dict:
        heard = self._require_quote(session, quote)
        books = self.books()
        found = books.pantry.match(item).item
        if not found:
            key = recipe.item_key(item, books.pantry)
            if stock_quantity is not None and books.state["pantry_updates"].get(key, {}).get("at_home"):
                return self._seasoning_gone(heard, key, item, stock_quantity)
            if stock_quantity is not None and key in books.state["offers"]:
                return self._leftover(heard, books, key, item, stock_quantity, unit, cooked_dishes or [])
            return self._seasoning_at_home(heard, item, has_at_home, books.pantry)
        if (stock_quantity is None) == (pack_quantity is None):
            raise SaborError(
                "informe o estoque ou o tamanho da embalagem, um de cada vez", "envie stock_quantity ou pack_quantity"
            )
        update = dict(books.state["pantry_updates"].get(found.key, {}))
        cooked = [self._accepted_dish(books, d, "só um prato aceito pode já ter sido feito")[0] for d in cooked_dishes or []]
        if pack_quantity is not None:
            update |= self._pack(heard, found, pack_quantity, unit, update)
        else:
            update["stock"] = self._counted(heard, found, stock_quantity, unit)
            update.pop("in_packs", None)
        with self.store.change("pantry_update", {"item": found.key, **update, "quote": quote, "cooked": cooked}) as state:
            for key in cooked:
                self._cook(state, key)
            if stock_quantity is None:
                before, guessed = self.books(state), False
                state["pantry_updates"][found.key] = {**update, "quote": quote, "at": now()}
                self._left_the_list(state, before, heard)
            else:
                guessed = self._count(state, heard, found.key, found.name, Decimal(update["stock"]), update)
        books = self.books()
        result = {"ok": True, "item": views.pantry_item(books.pantry.items[found.key], books.ledger)}
        if stock_quantity is not None:
            result |= views.counted(Decimal(update["stock"]), books.pantry.items[found.key], books.ledger)
        if guessed:
            result["conferir"] = (
                f"contei a compra de {found.name} como já feita. Se ela não disse que comprou, pergunte se já comprou, e guarde a resposta "
                "com purchase_done: se ela ainda não comprou, o dinheiro volta"
            )
        return {**result, **self._doubts_to_ask(books, found.key), "alertas": self.alerts(books)}

    def _count(self, state: dict, heard: proof.Heard, key: str, name: str, stock: Decimal, update: dict) -> bool:
        """Save what is in her kitchen now. True when a purchase was counted as made without her saying so.

        A higher count must not erase a purchase of an accepted dish, nor hide one that no dish asked for.
        """
        before = purchases.on_the_list(self.books(state).plans.values(), state["offers"])
        told = shopping_talk.said(heard, name, self._names(state)) == shopping_talk.BOUGHT
        complete = told and self._shopped(state, heard, key, stock, before.get(key))
        known = state["pantry_updates"].get(key, {})
        update |= {"stock": str(stock), "after_cooked": _last_cooked(state)}
        update["before"] = _earlier_counts(known, update["after_cooked"])
        state["pantry_updates"][key] = {**update, "quote": heard.quote, "at": now(), "from": purchases.source(heard)}
        purchases.counted(state, key)
        if told:
            if complete:
                self._makes_do(state, key)
            return False
        if proof.did_not_buy(heard):  # found at home: a purchase that nobody confirmed was not one
            purchases.forget(state, purchases.guessed(purchases.open_rows(state, key)))
            return False
        after = purchases.on_the_list(self.books(state).plans.values(), state["offers"])
        kept = [r for r in purchases.off_the_list(before, after) if r["item"] == key]
        for one in kept:
            purchases.add(state, {**one, "told": False})
        state["pantry_updates"][key]["stock"] = str(stock)
        purchases.counted(state, key)
        return bool(kept)

    def _shopped(self, state: dict, heard: proof.Heard, key: str, stock: Decimal, planned: dict | None) -> bool:
        """She bought it, and the count says how much. True when everything on the list came home."""
        purchases.confirm(purchases.open_rows(state, key), heard)
        cooked = {k: d for k, d in state["dishes"].items() if "cooked" in d}
        rise = stock - self.books({**state, "dishes": cooked}).ledger.available(key)
        if rise <= 0:
            return False
        offer = state["offers"].get(key)
        if not offer:
            item = self._pantry(state).items[key]
            unpriced = {"name": item.name, "item": key, "unit": item.unit, "pack": str(rise), "packs": 1, "quantity": str(rise)}
            purchases.doubt(state, [{**unpriced, "total": "", "at": now()}])
            return False
        purchases.settled(state, key)
        pack, wanted = Decimal(offer["pack"]), Decimal(planned["quantity"]) if planned else Decimal(0)
        if offer.get("by_weight"):
            whole_list = bool(planned) and rise >= wanted * (1 - purchases.LIGHT)
            extra = rise - wanted if whole_list and rise > wanted * (1 + purchases.LIGHT) else Decimal(0)
            quantity = wanted if whole_list else rise
            total = Decimal(planned["total"]) if whole_list else quantity / pack * Decimal(offer["price"])
            new = purchases.row(key, offer, planned["packs"] if whole_list else 1, quantity, total.quantize(CENT))
            more = [purchases.weighed(key, offer, extra)] if extra else []
        else:
            packs = purchases.packages(rise, pack)
            most = min(packs, planned["packs"]) if planned else packs
            whole_list = bool(planned) and most == planned["packs"]
            new = purchases.of_offer(key, offer, most)
            more = [purchases.of_offer(key, offer, packs - most)] if packs > most else []
        purchases.add(state, {**new, "told": True, "from": purchases.source(heard)})
        purchases.doubt(state, [{**one, "extra": True} for one in more])
        return whole_list

    def _makes_do(self, state: dict, key: str) -> None:
        """Everything on the list was bought. What a light package still leaves missing does not ask for another one."""
        paid = sum((Decimal(r["quantity"]) for r in purchases.open_rows(state, key)), Decimal(0))
        for dish, plan in self.books(state).plans.items():
            missing = sum((x.to_buy for x in plan.lines if x.need.key == key), Decimal(0))
            if 0 < missing <= paid * purchases.LIGHT and "cooked" not in state["dishes"][dish]:
                state["dishes"][dish].setdefault("short", {})[key] = str(missing)

    @staticmethod
    def _names(state: dict) -> set[str]:
        """Everything she may be talking about when she says that she bought something."""
        dishes = {i["name"] for d in state["dishes"].values() for i in d["ingredients"]}
        return dishes | {o["name"] for o in state["offers"].values()}

    @staticmethod
    def _to_buy(books: Books) -> dict[str, dict]:
        return purchases.on_the_list(books.plans.values(), books.state["offers"])

    def _doubts_to_ask(self, books: Books, key: str = "") -> dict:
        if ask := agreement.still_open(books.state, key):
            return {"pergunte": ask}
        in_doubt = purchases.doubts(books.state, key)
        return {"pergunte": purchases.question(books.state, self._to_buy(books), key)} if in_doubt else {}

    def _pack(self, heard: proof.Heard, found: PantryItem, quantity: object, unit: str, before: dict) -> dict:
        if found.unit != "un" and not before.get("pack"):
            raise SaborError(f"a planilha já diz o tamanho de {found.name}", "use stock_quantity para corrigir quanto sobrou")
        told = positive(quantity, "tamanho da embalagem")
        size = to_base(told, unit)
        if not size or size[1] == "un":
            raise SaborError(f"não entendi a unidade “{unit}”", "use g, kg, ml ou L")
        self._accept_proof(proof.said_quantity(heard, told, unit))
        update = {"pack": str(size[0].quantity), "unit": size[1]}
        if before.get("stock") is not None and (before.get("in_packs") or not before.get("pack")):
            # A count that was made in packages follows the new size, and so do the ones before it.
            old = Decimal(before["pack"]) if before.get("in_packs") else Decimal(1)
            counts = [[after, str(Decimal(stock) / old * size[0].quantity)] for after, stock in before.get("before", [])]
            update |= {"stock": str(Decimal(before["stock"]) / old * size[0].quantity), "in_packs": True, "before": counts}
        return update

    def _counted(self, heard: proof.Heard, found: PantryItem, quantity: object, unit: str) -> str:
        told = positive(quantity, "estoque", zero=True)
        amount = convert(told, unit, found.unit, found.key)
        if not amount:
            raise SaborError(f"não sei converter “{unit}” para {found.unit}", "use a mesma medida da planilha")
        self._accept_proof(proof.said_quantity(heard, told, unit))
        return str(amount.quantity)

    def _seasoning_gone(self, heard: proof.Heard, key: str, name: str, quantity: object) -> dict:
        """She had it at home and ran out: from now on it is bought and priced like anything else."""
        if positive(quantity, "estoque", zero=True):
            raise SaborError(f"{name} está marcado como “ela tem em casa”", "se acabou, envie stock_quantity 0")
        self._accept_proof(proof.said_quantity(heard, Decimal(0), ""))
        with self.store.change("pantry_update", {"item": key, "at_home": False, "quote": heard.quote}) as state:
            del state["pantry_updates"][key]
            if purchases.of_item(state, key):  # the one she had bought is over
                state["pantry_updates"][key] = {
                    "stock": "0",
                    "after_cooked": _last_cooked(state),
                    "quote": heard.quote,
                    "at": now(),
                }
        return {"ok": True, "item": name, "situacao": "acabou; volta para as compras e o custo"}

    def _leftover(
        self, heard: proof.Heard, books: Books, key: str, name: str, quantity: object, unit: str, cooked_dishes: list[str]
    ) -> dict:
        """What is left of something bought for a cooked dish, which the spreadsheet does not list."""
        cooked = [self._accepted_dish(books, d, "só um prato aceito pode já ter sido feito")[0] for d in cooked_dishes]
        runs = [d for k, d in books.state["dishes"].items() if "cooked" in d or k in cooked]
        runs += books.state.get("spent", [])
        shopped = shopping_talk.said(heard, name, self._names(books.state)) == shopping_talk.BOUGHT
        at_home = shopped or bool(purchases.of_item(books.state, key))
        if not at_home and not any(key == i["key"] for d in runs for i in d["ingredients"]):
            raise SaborError(
                f"nenhum prato feito usou {name}", "se ela já cozinhou, envie cooked_dishes; se ela comprou, use purchase_done"
            )
        told = positive(quantity, "estoque", zero=True)
        amount = convert(told, unit, books.state["offers"][key]["unit"], key)
        if not amount:
            raise SaborError(f"não sei converter “{unit}”", "use a mesma medida da compra")
        self._accept_proof(proof.said_quantity(heard, told, unit))
        with self.store.change("pantry_update", {"item": key, "stock": str(amount.quantity), "quote": heard.quote}) as state:
            for dish in cooked:
                self._cook(state, dish)
            self._count(state, heard, key, books.state["offers"][key]["name"], amount.quantity, {})
        books = self.books()
        left = views.qty(books.ledger.available(key), books.state["offers"][key]["unit"])
        item = {"item": name, "sobra": left}
        return {"ok": True, "item": item, **self._doubts_to_ask(books, key), "alertas": self.alerts(books)}

    def _seasoning_at_home(self, heard: proof.Heard, name: str, has_it: bool, pantry: Pantry) -> dict:
        """Pepper and herbs are rarely in a spreadsheet. If she says she has them, they are neither bought nor priced."""
        if not has_it or not is_seasoning(name):
            raise SaborError(
                f"“{name}” não está na despensa", "use o nome que aparece em pantry_view; has_at_home serve só para temperos"
            )
        key = recipe.item_key(name, pantry)
        subject = catalog.subject(key, name)
        self._accept_proof(proof.confirms(heard, subject, "yes"), lambda r: verifier.confirmation(heard, subject, r.problem))
        with self.store.change("pantry_update", {"item": key, "at_home": True, "quote": heard.quote}) as state:
            before = self.books(state)
            state["pantry_updates"][key] = {"at_home": True, "quote": heard.quote, "at": now()}
            self._left_the_list(state, before, heard)
        answer = {"ok": True, "item": name, "situacao": "ela tem em casa; fica fora das compras e do custo"}
        return answer | self._doubts_to_ask(self.books(), key)

    def _left_the_list(self, state: dict, before: Books, heard: proof.Heard) -> None:
        """Something that was to be bought is not any more. Only this message, when it is plain, says whether the money was spent.

        Anything else becomes a question to her: what she said before may be about a purchase that is already in the account.
        """
        lists = (purchases.on_the_list(books.plans.values(), state["offers"]) for books in (before, self.books(state)))
        for one in purchases.off_the_list(*lists):
            others = self._names(state)
            verdict, packs = shopping_talk.plainly(heard, one["name"], others), shopping_talk.packages(heard, one["name"], others)
            known = purchases.told(purchases.open_rows(state, one["item"]))
            if verdict == shopping_talk.BOUGHT and not known and packs in (None, one["packs"]):
                purchases.add(state, {**one, "told": True, "from": purchases.source(heard)})
            elif verdict != shopping_talk.NOT_BOUGHT:
                purchases.doubt(state, [one])

    # --------------------------------------------------------------- recipes

    def recipe_register(
        self,
        session: str | None,
        name: str,
        portions: int,
        minutes: int,
        burners: int,
        ingredients: list[dict],
        steps: str,
        equipment: list[str] | None = None,
        techniques: list[str] | None = None,
        source_url: str = "",
        own_recipe_quote: str = "",
        batches: int = 1,
        dish_id: str = "",
        portions_quote: str = "",
    ) -> dict:
        page_text, source = self._source(session, source_url, own_recipe_quote)
        if not ingredients or not steps.strip():
            raise SaborError("a receita precisa de ingredientes e modo de preparo", "copie os dois da receita")
        key = _dish_key(dish_id or name)
        state = self.store.read()
        before = state["dishes"].get(key, {})
        status = before.get("status")
        if status == "accepted":
            raise SaborError("este prato já foi aceito", "se ela quiser mudar a receita, use dish_decide com withdraw antes")
        if status == "rejected":
            raise SaborError("ela recusou este prato", "se ela mudou de ideia, use dish_decide com reopen e as palavras dela")
        pantry = self._pantry(state)
        her_own = source["type"] == "maria"
        source_text = self.evidence.everything(session) if her_own else page_text
        if her_own and (missing := recipe.not_told([i["name"] for i in ingredients], source_text)):
            raise SaborError(
                f"ela não falou de {', '.join(missing)}",
                "pergunte os ingredientes e as quantidades da receita dela, sem completar",
            )
        portions, minutes = whole(portions, "porções"), whole(minutes, "tempo de preparo")
        hers = self.evidence.find(session, own_recipe_quote).message if her_own else ""
        dish = {
            "name": name.strip(),
            "portions": portions,
            "minutes": minutes,
            "burners": whole(burners, "bocas usadas", zero=True),
            "batches": whole(batches, "levas"),
            "source": source,
            "yield_problem": self._yield_problem(session, portions, portions_quote, page_text, her_own),
            "ingredients": [
                recipe.ingredient(i, pantry, source_text, her_own, self._she_changed(session, i), self._she_buys(session, i))
                for i in ingredients
            ],
            "requirements": catalog.declared(
                equipment or [], techniques or [], f"{steps}\n{recipe.preparation(page_text, hers)}"
            ),
            "workarounds": {},
            "status": "candidate",
            "at": now(),
        }
        dish["workarounds"] = _still_valid(before, dish)
        if learned := _still_learned(before, dish):
            dish["feedback"] = learned
        if before and _same_source(before, dish) and (cooking := overheads.still_fits(before, dish)):
            dish["cooking"] = cooking
        # A yes she gave before this says nothing about the dish as it is now.
        same = before and "decision" not in before and _same_dish(before, dish)
        if same and self.evidence.since(session, before.get("registered_in")) is not None:
            dish["registered_in"] = before["registered_in"]
        else:  # her own recipe is new to nobody: "leva 1 kg de arroz. Pode colocar esse, aceito" is a yes to it
            first = her_own and not before
            dish["registered_in"] = self.evidence.newest(session, included=first) | {"opening": first}
        with self.store.change("recipe_register", {"dish": key, "source": source}) as state:
            state["dishes"][key] = dish
        result = {**self.dish_check(session, key), "ingredientes_registrados": [views.registered(i) for i in dish["ingredients"]]}
        check = [] if her_own else [f"a página também pede “{line}”" for line in recipe.left_out(page_text, ingredients)[:5]]
        if (step := recipe.longest_step(page_text, hers)) > minutes:
            where = "a receita dela" if her_own else "a página"
            check.append(f"{where} tem uma etapa de {step} minutos, e aqui o preparo inteiro está com {minutes}")
        if check:
            result["conferir"] = check
        return result

    def _she_changed(self, session: str | None, raw: dict) -> bool:
        if not raw.get("change_quote"):
            return False
        heard = self._require_quote(session, raw["change_quote"])
        self._accept_proof(proof.changes(heard, raw["name"]))
        if not recipe.amount_told(raw, heard.message, heard.asked, raw.get("source_text", "")):
            raise SaborError(
                f"ela não disse esta quantidade de {raw['name']}", "use a quantidade que ela falou, ou pergunte de novo"
            )
        return True

    def _she_buys(self, session: str | None, raw: dict) -> bool:
        """She has a kind of this at home and chose to buy it anyway. Only her words settle that."""
        if not raw.get("buy_quote"):
            return False
        self._accept_proof(proof.buys(self._require_quote(session, raw["buy_quote"])))
        return True

    def _yield_problem(self, session: str | None, portions: int, quote: str, page_text: str, her_own: bool) -> str:
        """Portions divide every cost, so they come from the page or from her."""
        if quote:
            self._accept_proof(proof.said_number(self._require_quote(session, quote), portions))
            return ""
        if her_own:
            told = portions in proof.numbers(self.evidence.everything(session))
            return "" if told else "ela não disse quantas porções rende"
        return recipe.yield_difference(page_text, portions)

    def _source(self, session: str | None, url: str, quote: str) -> tuple[str, dict]:
        if bool(url) == bool(quote):
            raise SaborError(
                "diga de onde veio a receita", "envie source_url de uma página aberta, ou own_recipe_quote se a receita é dela"
            )
        if quote:
            self._require_quote(session, quote)
            return "", {"type": "maria", "quote": quote}
        return self._page(url)["text"], {"type": "web", "url": url.strip()}

    def _page(self, url: str) -> dict:
        page = self.store.page(canonical_url(url) or "")
        if not page:
            raise SaborError(
                "esta página não foi aberta", "abra o link com web_extract e registre a receita com o que está escrito lá"
            )
        return page

    def dish_check(self, session: str | None, dish_id: str) -> dict:
        books = self.books()
        key, dish = _find(books.state, dish_id)
        packaging = self._packaging_for(books, key)
        return views.check(key, dish, self._plan(books, key), books, self.blockers(books, key), _servings(dish), packaging)

    # ---------------------------------------------------------------- kitchen

    def kitchen_confirm(self, session: str | None, facts: list[dict] | None = None, workaround: dict | None = None) -> dict:
        if not facts and not workaround:
            raise SaborError("nada para guardar", "envie facts ou workaround")
        state = self.store.read()
        saved, reading = {}, None
        try:
            for reading in facts or []:
                key, fact = self._fact(session, state, reading)
                saved[key] = fact
            reading = None
            self._limit_short_answers(state["kitchen"], saved)
            reading = workaround
            detour = self._workaround(session, state, workaround) if workaround else None
        except SaborError as refused:
            if len(facts or []) + bool(workaround) > 1:  # the agent went on as if the others had been saved
                refused.payload["como_resolver"] += "; nada desta chamada foi guardado"
                if reading is not workaround and (name := str((reading or {}).get("fact") or "")):
                    refused.payload["fato_recusado"] = name
                    refused.payload["como_resolver"] += f": envie os outros de novo, sem “{name}”"
            raise
        with self.store.change("kitchen_confirm", {"facts": saved, "workaround": detour}) as state:
            state["kitchen"].update(saved)
            if detour:
                state["dishes"][detour[0]]["workarounds"][detour[1]] = detour[2]
        books = self.books()
        return {
            "ok": True,
            "cozinha": views.kitchen(books.state),
            "falta_por_prato": self._open_questions(books),
            "pergunte_agora": self._next_questions(books),
            "alertas": self.alerts(books),
        }

    def _fact(self, session: str | None, state: dict, fact: dict) -> tuple[str, dict]:
        heard = self._require_quote(session, fact["quote"], alone=True)
        key, label = self._fact_key(state, fact["fact"])
        value, status = fact.get("value"), fact["status"]
        if key in catalog.WITH_VALUE and status == "yes":
            if value is None:
                raise SaborError(f"falta o número em “{fact['fact']}”", "envie value: número de bocas, ou minutos por sessão")
            value = whole(value, fact["fact"])
        subject = catalog.subject(key, label)
        number = value if subject.has_number else None
        if key == "bocas" and status == "yes":
            proved = self._burners(state, heard, subject, value)
        else:
            proved = proof.confirms(heard, subject, status, value)
        short = self._accept_proof(proved, lambda r: verifier.confirmation(heard, subject, r.problem, number))
        before = state["kitchen"].get(key)
        changed = before and (before["status"], before.get("value")) != (status, value)
        if changed and self.evidence.position(session, before["quote"]) > heard.index:
            raise SaborError(
                f"a resposta “{before['quote']}” é mais recente que “{fact['quote']}”",
                "vale a última palavra dela; pergunte de novo",
            )
        if status == "yes" and before:
            self._require_newer(session, key, before, changed, heard)
        answer = f"{heard.session}:{heard.index}" if short else ""
        saved = {"label": label, "status": status, "value": value, "quote": fact["quote"], "answer": answer}
        saved["heard"] = {"session": heard.session, "index": heard.index, "message": heard.message}
        return key, {**saved, "sequence": self._menu_she_knew(state, heard), "at": now()}

    def _burners(self, state: dict, heard: proof.Heard, subject: catalog.Subject, value: int) -> proof.Refusal | bool:
        quote, message = stove.without_together(heard.quote), stove.without_together(heard.message)
        plain = replace(heard, quote=quote, message=message) if quote and quote in message else heard
        proved = proof.confirms(plain, subject, "yes", value)
        firm = isinstance(proved, proof.Refusal) and not proved.soft
        if not firm and stove.not_together(heard.message, value):
            fix = "pergunte quantas acendem juntas e guarde esse número"
            proved = proof.Refusal(f"ela não disse que acende as {value} bocas juntas", fix)
        uses = None if heard.later else stove.only_uses(heard.message)
        if uses is None or (not isinstance(proved, proof.Refusal) and value > uses):
            return proved
        # Once in a conversation, whatever words the question comes in. After that, the number she gives stands.
        asked, here = state.get("stove_asked") or {}, {"session": heard.session, "index": heard.index}
        if asked.get("session") == heard.session and asked != here:
            return proved
        if asked != here:
            with self.store.change("stove_asked", here) as saved:
                saved["stove_asked"] = here
        fix = f"pergunte “{stove.QUESTION}” e guarde o número que ela responder"
        return proof.Refusal("ela disse quantas bocas usa, e não quantas pode usar", fix)

    def _require_newer(self, session: str | None, key: str, before: dict, changed: bool, heard: proof.Heard) -> None:
        """Old words neither renew an answer that expired nor undo one that she gave in another conversation."""
        mark = before.get("heard")
        expired = _days_old(key, before) > catalog.FRESH_DAYS and self.evidence.already_said(heard, mark)
        elsewhere = changed and heard.later and self.evidence.position(session, before["quote"]) < 0
        elsewhere = elsewhere and (not mark or mark["session"] != heard.session)
        if expired or elsewhere:
            raise SaborError(f"“{heard.quote}” é uma resposta antiga", "pergunte de novo e guarde o que ela responder agora")

    def _menu_she_knew(self, state: dict, heard: proof.Heard) -> int:
        """Her words count for the dishes accepted before them, so an old "o gás dá conta" does not cover a bigger menu."""
        newer = [
            d["sequence"]
            for d in state["dishes"].values()
            if d["status"] == "accepted" and self.evidence.already_said(heard, d.get("accepted_in"))
        ]
        return min([state["sequence"], *(s - 1 for s in newer)])

    @staticmethod
    def _limit_short_answers(known: dict, saved: dict) -> None:
        """A single "sim" answers the question or two that came before it, not the whole interview."""
        for answer in {f["answer"] for f in saved.values()} - {""}:
            facts = {k for k, f in {**known, **saved}.items() if f.get("answer") == answer}
            if len(facts) > proof.SHORT_ANSWERS:
                raise SaborError("uma resposta curta confirma no máximo dois fatos", "pergunte os outros na próxima mensagem")

    def _workaround(self, session: str | None, state: dict, raw: dict) -> tuple[str, str, dict]:
        heard = self._require_quote(session, raw["quote"])
        dish_key, dish = _find(state, raw["dish_id"])
        need, label = self._fact_key(state, raw["fact"])
        if need not in dish["requirements"] and need not in catalog.OPERATIONAL:
            raise SaborError(f"“{label}” não é exigência deste prato", "veja os requisitos em dish_check")
        self._accept_proof(proof.works_for_her(heard, catalog.subject(need, label), raw["note"]))
        return dish_key, need, {"note": raw["note"], "quote": raw["quote"], "at": now()}

    @staticmethod
    def _fact_key(state: dict, name: str) -> tuple[str, str]:
        wanted = norm(name)
        for dish in state["dishes"].values():
            for key, item in dish["requirements"].items():
                if wanted in (norm(key), norm(item["label"])):
                    return key, item["label"]
        item = catalog.resolve(name)
        if not catalog.is_known(item.key):
            raise SaborError(f"não conheço o fato “{name}”", "use o nome que aparece nos requisitos de dish_check")
        return item.key, item.label

    # --------------------------------------------------------------- purchases

    def purchase_quote(self, session: str | None, items: list[dict]) -> dict:
        state = self.store.read()
        pantry = self._pantry(state)
        offers = dict(self._offer(session, state, pantry, item) for item in items)
        with self.store.change("purchase_quote", offers) as state:
            _keep_what_was_paid(state, offers)
            state["offers"].update(offers)
        used = {i["key"] for d in state["dishes"].values() for i in d["ingredients"]}
        books = self.books()
        plans = self._plans_to_buy(books)
        over = [
            views.over_budget(dish["name"], plan, books, packaging)
            for dish, plan, accepted in plans
            if not accepted and _is_too_much(plan, books, packaging := self._packs_for(books, dish))
        ]
        return {
            "ok": True,
            "precos_guardados": [
                views.offer(o) | ({"compra": bought} if o.get("by_weight") and (bought := views.purchases_of(k, plans)) else {})
                for k, o in offers.items()
            ],
            "nao_usados_em_nenhum_prato": [o["name"] for k, o in offers.items() if k not in used],
            "falta_por_prato": self._open_questions(books),
            "pergunte_agora": self._next_questions(books),
            **({"passa_do_orcamento": over} if over else {}),
            "orcamento": views.budget(books),
            "alertas": self.alerts(books),
        }

    def _plans_to_buy(self, books: Books) -> list[tuple[dict, Plan, bool]]:
        """Dishes whose purchases may be shown. While a question about the kitchen is open, what to buy waits, and a cooked dish buys nothing."""
        shown = []
        for key, dish in books.state["dishes"].items():
            if "cooked" in dish:
                continue
            accepted = key in books.plans
            if accepted or (dish["status"] == "candidate" and not views.kitchen_is_open(self.blockers(books, key))):
                shown.append((dish, self._plan(books, key), accepted))
        return shown

    @staticmethod
    def _packs_for(books: Books, dish: dict) -> Decimal:
        """What the portions of one more dish add to the packaging still to buy."""
        costs = books.state["kitchen_costs"]
        return overheads.to_pay(costs, books.portions + _servings(dish)) - overheads.to_pay(costs, books.portions)

    def _packaging_for(self, books: Books, key: str) -> Decimal:
        """The packaging of an accepted dish is already in the ledger."""
        return Decimal(0) if key in books.plans else self._packs_for(books, books.state["dishes"][key])

    def prices_asked_again(self, reply: str) -> list[dict]:
        """Prices that she already gave and this reply asks for once more."""
        if "?" not in reply:
            return []
        state = self.store.read()
        hers = {o["name"]: o for o in state["offers"].values() if o["source"] == "maria"}
        names = {i["name"] for d in state["dishes"].values() for i in d["ingredients"]} | {
            o["name"] for o in state["offers"].values()
        }
        return [{"item": name, "preco": views.offer(hers[name])["preco"]} for name in repeats.asked_again(reply, hers, names)]

    def _offer(self, session: str | None, state: dict, pantry: Pantry, item: dict) -> tuple[str, dict]:
        name, source = item["ingredient"], item["source"]
        key = recipe.item_key(name, pantry)
        self._keep_the_better_price(state, key, source)
        price = positive(item["price"], f"preço de {name}")
        size = to_base(positive(item["pack_quantity"], f"embalagem de {name}"), item["pack_unit"])
        if not size:
            raise SaborError(f"não entendi a embalagem de {name}", "use g, kg, ml, L ou un")
        others = {i["name"] for d in state["dishes"].values() for i in d["ingredients"] if i["key"] != key}
        others |= {o["name"] for k, o in state["offers"].items() if k != key}
        heard = None
        if source == "maria":
            heard = item.get("by_weight") and self._where_she_said_the_price(
                session, item, price, (size[0].quantity, size[1]), others
            )
            heard = heard or self._require_quote(session, item.get("quote", ""))
        weighed_yes = heard and item.get("by_weight") and weighed.agreed(heard, price, size[0].quantity, size[1], name, others)
        if heard and not weighed_yes:
            self._accept_proof(proof.said_price(heard, price))
        page = self._page(item.get("url", ""))["text"] if source == "web" else ""
        if source == "web" and price not in money_in(page):
            raise SaborError(
                f"o preço {brl(price)} de {name} não aparece na página", "confira a página, ou pergunte o preço para ela"
            )
        by_weight = self._by_weight(session, item, price, (size[0].quantity, size[1]), heard, page, others)
        origin = {k: item[k] for k in ("quote", "url") if item.get(k)}
        return key, {
            "name": name,
            "pack": str(size[0].quantity),
            "unit": size[1],
            "price": str(price),
            "source": source,
            **by_weight,
            **origin,
            "at": now(),
        }

    def _where_she_said_the_price(
        self, session: str | None, item: dict, price: Decimal, size: tuple[Decimal, str], others: set[str]
    ) -> proof.Heard | None:
        """The price and "I can buy less" take two questions, so a short answer to the first, such as "isso", is no longer the latest."""
        talk = self.evidence.exchanges(session)
        for heard in self.evidence.find_all(session, item.get("quote", "")):
            if not weighed.said_per(heard, price, *size, talk[heard.index + 1 :], item["ingredient"], others):
                return heard
        return None

    def _by_weight(
        self,
        session: str | None,
        item: dict,
        price: Decimal,
        size: tuple[Decimal, str],
        heard: proof.Heard | None,
        page: str,
        others: set[str],
    ) -> dict:
        """What the offer keeps when the price is for a kilo or a litre and she can buy less than that."""
        name = item["ingredient"]
        sizes = [positive(s, f"tamanho do pacote de {name}") for s in item.get("pack_sizes") or []]
        if not item.get("by_weight"):
            if sizes:
                raise SaborError("pack_sizes só vale com by_weight", "para um pacote fechado, envie só pack_quantity e pack_unit")
            return {}
        if size[1] not in ("g", "ml"):
            raise SaborError(f"o preço de {name} não é por peso ou volume", "guarde sem by_weight")
        if len(sizes) > 2:
            raise SaborError("envie só o menor e o maior pacote", "pack_sizes tem um ou dois números")
        talk, at = [("", page)], 0
        if heard:
            talk, at = self.evidence.exchanges(session), heard.index
            self._accept_proof(weighed.said_per(heard, price, *size, talk[at + 1 :], name, others))
            self._accept_proof(weighed.said_how_sold(talk, at, *size, sizes, name, others, price))
            reading = verifier.by_weight(talk, at, name, price, size, sizes, weighed.about(talk, name))
            self._reader_agrees(reading, weighed.way_out(talk, at, *size, name))
        elif page:
            self._accept_proof(weighed.shown_by_weight(page, price, *size, sizes, name, others))
        kept = {"smallest": str(min(sizes)), "largest": str(max(sizes))} if sizes else {}
        return {
            "by_weight": True,
            **kept,
            **({"separate": True} if weighed.separate(talk, at, sizes, size[1], name, others) else {}),
        }

    @staticmethod
    def _keep_the_better_price(state: dict, key: str, source: str) -> None:
        """A guess never replaces a known price, and only she changes the price of something already in an accepted dish."""
        known = state["offers"].get(key)
        if not known or source == "maria":
            return
        pinned = any(d["status"] == "accepted" and key in {i["key"] for i in d["ingredients"]} for d in state["dishes"].values())
        if pinned or _TRUST[source] < _TRUST[known["source"]]:
            shown = views.offer(known)
            raise SaborError(
                f"já tenho o preço de {shown['item']}: {shown['preco']} ({shown['origem']})",
                "só ela pode mudar este preço; use source maria com as palavras dela",
            )

    def purchase_done(self, session: str | None, bought: bool, quote: str, items: list[dict] | None = None) -> dict:
        """She came back from the shop, or says that she did not buy. Only her words move the money."""
        heard, wanted = self._require_quote(session, quote), shopping_talk.BOUGHT if bought else shopping_talk.NOT_BOUGHT
        heard = replace(heard, message=asides.without(heard.message))
        books = self.books()
        planned = self._to_buy(books)
        packaging = ", ".join(p["item"] for p in overheads.shopping(books.state["kitchen_costs"], books.portions))
        raw = {recipe.item_key(i["ingredient"], books.pantry): i for i in items or []}
        returned, unsaved = set(), []
        if len(raw) < len(items or []):
            raise SaborError("o mesmo item veio duas vezes", "envie cada item uma vez, com o total que ela disse")
        others = self._names(books.state) | {i["ingredient"] for i in raw.values()}
        if raw:
            names = {k: books.state["offers"].get(k, {}).get("name") or i["ingredient"] for k, i in raw.items()}
            self._not_packaging(books.state, names, bought)
            sales = {
                k: receipts.Sale(
                    k, n, books.state["offers"].get(k, {}), planned.get(k), raw[k], heard, others, self._accept_proof
                )
                for k, n in names.items()
            }
            names, returned, unsaved = self._clear_ones(books.state, sales, wanted)
            packaging = ""
        else:
            on_offer = {k: o["name"] for k, o in books.state["offers"].items()}
            answers = {k: n for k, n in on_offer.items() if agreement.asked(heard, n, others)}
            names = answers or self._still_open(books.state, planned, heard, bought)
            if not names and packaging:
                raise SaborError(f"na lista só falta embalagem: {packaging}", _packaging_status(bought))
            if not names:
                raise SaborError("não há nada em aberto na lista de compras", "envie em items o que ela comprou ou não comprou")
            clear = answers or {k: n for k, n in names.items() if self._verdict(heard, n, others, wanted) == wanted}
            if bought and not answers:
                clear = {k: n for k, n in clear.items() if shopping_talk.listed(heard, n, others)} or clear
            if not clear:
                self._she_says(heard, names, others, wanted)
            names = clear or names
        saved = []
        try:
            with self.store.change("purchase_done", {"bought": bought, "items": raw or list(names), "quote": quote}) as state:
                purchases.adopt(state)
                for refused in unsaved:
                    receipts.keep_question(state, refused)
                for key, name in names.items():
                    as_it_was = copy.deepcopy(state)
                    try:
                        self._save_purchase(
                            state, heard, key, name, raw.get(key, {}), planned.get(key), others, bought, key in returned
                        )
                        saved.append(name)
                    except SaborError as refused:  # the others are clear, and are not lost with this one
                        state.clear()
                        state.update(as_it_was)
                        receipts.keep_question(state, refused)
                        unsaved.append(refused)
                if not saved:
                    raise unsaved[0]
        except SaborError as refused:
            self._keep_questions(unsaved)
            if others_too := [r.payload for r in unsaved if r is not refused]:
                refused.payload["nao_guardei"] = others_too
            raise
        before, books = books, self.books()
        return {
            "ok": True,
            **_left_the_account(before.state, books.state),
            "ela_comprou" if bought else "ela_nao_comprou": saved,
            **({"nao_guardei": [r.payload for r in unsaved]} if unsaved else {}),
            "orcamento": views.budget(books),
            "falta_comprar": views.shopping(books),
            **({"embalagem": f"{packaging}: ainda está na lista; {_packaging_status(bought)}"} if packaging else {}),
            **self._doubts_to_ask(books),
            "alertas": self.alerts(books),
        }

    def _clear_ones(self, state: dict, sales: dict[str, receipts.Sale], wanted: str) -> tuple[dict, set, list[SaborError]]:
        """What her words settle, the items that she speaks of giving back, and a refusal for each one that is not clear.

        An answer is about the question that she read, also when the model sends it with other items.
        """
        names, one = {k: s.name for k, s in sales.items()}, next(iter(sales.values()))
        heard, others = one.heard, one.others
        answers = {k for k, n in names.items() if agreement.asked(heard, n, others)}
        fits = {k for k, n in names.items() if self._verdict(heard, n, others, wanted) == wanted}
        returned = {k for k, s in sales.items() if k not in answers | fits and receipts.returned(state, s)}
        try:
            self._she_says(heard, {k: n for k, n in names.items() if k not in answers | returned}, others, wanted)
        except SaborError as refused:
            replied = {k for k in fits if shopping_talk.answers(heard, names[k], [o for o in others if o != names[k]])}
            if wanted == shopping_talk.BOUGHT:
                replied |= {k for k, s in sales.items() if receipts.counted_and_priced(s)}
            clear = {k: n for k, n in names.items() if k in answers | returned | replied}
            left = [s for k, s in sales.items() if k not in clear]
            unsaved = []
            for sale in left:
                waits = receipts.still_open(state, sale.item, sale.name)
                if not waits and clear and receipts.only_sent_along(sale):
                    continue
                unsaved.append(
                    waits or receipts.not_understood(state, sale, wanted == shopping_talk.BOUGHT, bool(clear)) or refused
                )
            if not clear:
                self._keep_questions(unsaved)
                raise unsaved[0] from None
            return clear, returned, [r for i, r in enumerate(unsaved) if r not in unsaved[:i]]
        return names, returned, []

    def _keep_questions(self, unsaved: list[SaborError]) -> None:
        """Nothing was saved, and what she still has to answer is asked again until she does."""
        if any(isinstance(r, receipts.Unanswered) for r in unsaved):
            with self.store.change("purchase_question", [r.payload for r in unsaved]) as state:
                purchases.adopt(state)
                for refused in unsaved:
                    receipts.keep_question(state, refused)

    @staticmethod
    def _still_open(state: dict, planned: dict[str, dict], heard: proof.Heard, bought: bool) -> dict[str, str]:
        """What "comprei tudo" and "não comprei nada" are about: the list and what is in doubt, and not what she had already told.

        A loose "não" does not reach a purchase that the account has: she may have made it on another day.
        """
        others = Consultant._names(state)
        mine = [r for r in state.get(purchases.PAID, []) if not r.get("cooked")]
        guesses, doubts = purchases.guessed(mine), purchases.doubts(state)
        if not bought:
            guesses = [r for r in guesses if shopping_talk.speaks_of(heard, r["name"], others)]
            if shopping_talk.about_today(heard):
                doubts = [r for r in doubts if shopping_talk.speaks_of(heard, r["name"], others)]
        still_open = [*planned.values(), *doubts, *guesses]
        if not still_open and (bought or shopping_talk.corrects(heard)):
            still_open = mine
        return {r["item"]: r["name"] for r in still_open}

    @staticmethod
    def _not_packaging(state: dict, names: dict[str, str], bought: bool) -> None:
        for key, name in names.items():
            if key not in state["offers"] and key in state["kitchen_costs"].get(overheads.PACKAGING, {}):
                raise SaborError(f"{name} é embalagem", _packaging_status(bought))

    def _she_says(self, heard: proof.Heard, names: dict[str, str], others: set[str], wanted: str) -> None:
        verdicts = {name: self._verdict(heard, name, others, wanted) for name in names.values()}
        unclear = [name for name, verdict in verdicts.items() if verdict != wanted]
        if not unclear:
            return
        yes, listed = wanted == shopping_talk.BOUGHT, ", ".join(unclear)
        refusal = proof.Refusal(
            f"ela não disse que {'já comprou' if yes else 'não comprou'} {listed}",
            f"pergunte “Você já comprou {listed}?” e copie a resposta dela",
            soft=not any(verdicts[name] for name in unclear) and shopping_talk.talks_of_buying(heard),
        )
        self._accept_proof(refusal, lambda r: verifier.purchase(heard, unclear, yes, r.problem))

    @staticmethod
    def _verdict(heard: proof.Heard, name: str, others: set[str], wanted: str) -> str:
        """ "Não, comprei só 1" is a yes about the first package and a no about another one, so both readings of the model are right."""
        if total := agreement.agreed(heard, name, others):
            return shopping_talk.BOUGHT if total.packs else shopping_talk.NOT_BOUGHT
        verdict = shopping_talk.said(heard, name, others)
        counts = shopping_talk.stayed(heard) is not None or shopping_talk.stayed_weight(heard)
        if (
            wanted == shopping_talk.BOUGHT
            and counts
            and shopping_talk.answers(heard, name, [o for o in others if norm(o) != norm(name)])
        ):
            return wanted  # "Devolvi 1, fiquei com 2"
        if (
            wanted == shopping_talk.NOT_BOUGHT
            and shopping_talk.asked_for_more(heard, name, others)
            and shopping_talk.nothing_more(heard)
        ):
            return wanted
        if wanted == shopping_talk.BOUGHT and shopping_talk.only_some(heard, name, others):
            return wanted  # "Você já comprou 3?" "Não, só um"
        return wanted if verdict and shopping_talk.only_those(heard, name, others) else verdict

    def _save_purchase(
        self,
        state: dict,
        heard: proof.Heard,
        key: str,
        name: str,
        raw: dict,
        planned: dict | None,
        others: set[str],
        bought: bool,
        returned: bool,
    ) -> None:
        offer = state["offers"].get(key)
        if bought and not offer:
            raise SaborError(f"não sei o preço de {name}", "guarde o preço que ela pagou com purchase_quote e chame de novo")
        sale = receipts.Sale(key, name, offer or {}, planned, raw, heard, others, self._accept_proof)
        if returned and offer:
            raise receipts.what_stayed(state, sale)
        if not bought:
            receipts.take_back(state, sale)
            self._was_at_home(state, key)
            return
        got = receipts.save(state, sale)
        self._was_at_home(state, key)
        if planned and got >= Decimal(planned["quantity"]) * (1 - purchases.LIGHT):
            self._makes_do(state, key)

    def _was_at_home(self, state: dict, item: str) -> None:
        """A cooked dish has nothing left to buy. What its own purchases do not explain was in her kitchen."""
        rows = [r for r in state.get(purchases.PAID, []) if r["item"] != item or r.get("cooked")]
        while missing := [
            (run, line)
            for run, plan in self.books({**state, purchases.PAID: rows}).eaten
            for line in plan.lines
            if line.need.key == item and line.packs
        ]:
            run, line = missing[0]  # one at a time: what one dish leaves in a package serves the next
            _had(run, item, line.to_buy or Decimal(1))

    def _cook(self, state: dict, key: str) -> None:
        """From here on, the stock she counts is already without what this dish used, and what was on its list is paid."""
        dish = state["dishes"][key]
        if "cooked" in dish:
            return
        dish["cooked"] = _last_cooked(state) + 1
        plan = self.books(state).plans[key]
        for line in plan.lines:
            if line.need.short and line.need.quantity is not None:  # it was cooked with less, so the next package is not for it
                _had(dish, line.need.key, line.need.quantity - line.need.own - line.from_stock - line.to_buy)
        for one in purchases.on_the_list([plan], state["offers"]).values():
            purchases.add(state, {**one, "told": False})
        purchases.used_in(state, {i["key"] for i in dish["ingredients"]})

    # --------------------------------------------------------------- decisions

    def dish_decide(self, session: str | None, dish_id: str, decision: str, quote: str, reason: str = "") -> dict:
        state = self.store.read()
        key, dish = _find(state, dish_id)
        allowed = {"accept": "candidate", "withdraw": "accepted", "reject": "candidate", "reopen": "rejected"}
        if dish["status"] != allowed[decision]:
            raise SaborError(f"o prato está como “{views.STATUS[dish['status']]}”", "veja a situação em menu_summary")
        heard = self._require_quote(session, quote, latest=decision == "accept")
        if decision == "accept":
            others = [d["name"] for k, d in state["dishes"].items() if k != key]
            self._accept_proof(
                proof.accepts(heard, dish["name"], others),
                lambda r: verifier.acceptance(heard, dish["name"], r.problem, self._since_her_yes(heard, dish, others)),
            )
            books = self.books(state)
            self._require_sound_accounts(books)
            blockers = self.blockers(books, key)
            if blockers:
                raise SaborError(
                    f"{dish['name']} ainda não pode ser aceito, então nada de comprar",
                    "resolva as pendências com ela, uma ou duas por vez",
                    pendencias=views.pending(blockers),
                )
        target = {"accept": "accepted", "withdraw": "candidate", "reject": "rejected", "reopen": "candidate"}[decision]
        with self.store.change("dish_decide", {"dish": key, "decision": decision, "quote": quote, "reason": reason}) as state:
            dish, before = state["dishes"][key], self.books(state)
            dish["status"] = target
            dish["decision"] = {"quote": quote, "reason": reason, "at": now()}
            if decision == "accept":
                state["sequence"] += 1
                dish["sequence"] = state["sequence"]
                dish["accepted_in"] = {"session": heard.session, "index": heard.index, "message": heard.message}
                self._answers_doubts(state, before, key)
            if decision == "withdraw":
                held = self._leaves_the_menu(state, before, key, heard)
        books = self.books()
        result = {
            "ok": True,
            "prato": dish["name"],
            "situacao": views.STATUS[target],
            "orcamento": views.budget(books),
            "alertas": self.alerts(books),
        }
        if decision == "accept":
            result |= {
                "compras": views.shopping(books),
                "proximo_passo": "siga para price_scenarios. A lista de compras vai no resumo, depois do preço, ou antes se ela pedir",
            }
        return result | (self._left_open(books, held) if decision == "withdraw" else {})

    def _leaves_the_menu(self, state: dict, before: Books, key: str, heard: proof.Heard) -> bool:
        """What was cooked stays eaten, and what was bought stays paid, for this dish and for the ones that shared the list with it.

        True when packaging that she may have bought is still on the list.
        """
        dish = state["dishes"][key]
        dish.pop("price", None)
        if "cooked" in dish:
            fields = ("ingredients", "batches", "cooked", "sequence", "paid", "short", "own")
            run = {k: dish[k] for k in fields if k in dish}
            state.setdefault("spent", []).append({**run, "servings": _servings(dish)})
        for field in ("cooked", "paid", "short", "own"):
            dish.pop(field, None)
        self._left_the_list(state, before, heard)
        return overheads.hold(state["kitchen_costs"], before.portions, self.books(state).portions)

    def _left_open(self, books: Books, held: bool) -> dict:
        """What to ask her after a dish leaves the menu."""
        packaging = ", ".join(p["item"] for p in overheads.shopping(books.state["kitchen_costs"], books.portions)) if held else ""
        ask = f"{packaging}: ainda está na lista. Pergunte se ela já comprou; {_packaging_status(True)}, e {_packaging_status(False)}"
        return self._doubts_to_ask(books) | ({"embalagem": ask} if packaging else {})

    def _answers_doubts(self, state: dict, before: Books, key: str) -> None:
        open_ones = purchases.doubts(state)
        for one in purchases.covered(open_ones, self._plan(before, key).lines):
            state[purchases.DOUBT].remove(one)

    def _since_her_yes(self, heard: proof.Heard, dish: dict, others: list[str]) -> list[tuple[str, str]]:
        """The talk since what looks like her yes to this dish, when a price was still missing and the dish could not be accepted.

        That yes accepts nothing. It only lets the reader understand "então eu compro mais uma bandeja e fica tudo certo".
        """
        talk = self.evidence.exchanges(heard.session)
        registered = self.evidence.since(heard.session, dish.get("registered_in"))
        if registered is None:
            return []
        opening = registered if dish["registered_in"].get("opening") else -1
        foods = [i["name"] for i in dish["ingredients"]]
        undone = self.evidence.position(heard.session, dish.get("decision", {}).get("quote", ""))
        for at in range(heard.index - 1, max(undone, registered - 1, heard.index - 1 - verifier.EARLIER_YES), -1):
            asked, said = talk[at]
            if overheads.is_ours(asked):
                continue  # that yes was for the costs of the kitchen
            then = [replace(heard, index=at, quote=part, message=said, asked=asked) for part in re.split(r"[.!?\n]+", said)]
            if any(proof.took_it(part, dish["name"], others, foods, at == opening) for part in then):
                return talk[at : heard.index + 1]
        return []

    def dish_feedback(
        self, session: str | None, dish_id: str, quote: str, portions: object = None, minutes: object = None, note: str = ""
    ) -> dict:
        heard = self._require_quote(session, quote)
        books = self.books()
        key, dish = self._accepted_dish(books, dish_id, "só dá para aprender com um prato aceito")
        before = self._portion(books, key)
        feedback = dict(dish.get("feedback", {}))
        told = {k: whole(v, k) for k, v in (("portions", portions), ("minutes", minutes)) if v is not None}
        others = [d["name"] for k, d in books.state["dishes"].items() if k != key]
        if "portions" in told:
            self._accept_proof(proof.yielded(heard, told["portions"], dish["name"], others, dish["batches"]))
        if "minutes" in told:
            self._accept_proof(proof.took(heard, told["minutes"], dish["name"], others))
        feedback |= told
        if "portions" in told:
            feedback["batches"] = dish["batches"]
        feedback |= {"quote": quote, "at": now()} | ({"note": note} if note else {})
        with self.store.change("dish_feedback", {"dish": key, **feedback}) as state:
            state["dishes"][key]["feedback"] = feedback
            self._cook(state, key)
            overheads.hold(state["kitchen_costs"], books.portions, self.books(state).portions)
        books = self.books()
        after = self._portion(books, key)
        return {
            "ok": True,
            "prato": dish["name"],
            "custo_por_porcao": {"antes": brl(before), "agora": brl(after)},
            "preco_minimo": {"antes": brl(min_price(before)), "agora": brl(min_price(after))},
            "alertas": self.alerts(books),
        }

    def agent_feedback(self, session: str | None, quote: str, remove: list[str] | None = None) -> dict:
        """How she wants to be treated, in her words. It reaches every conversation, and no rule reads it."""
        heard = self._require_quote(session, quote)
        feedback.require_hers(heard.message, quote)
        with self.store.change("agent_feedback", {"quote": quote, "remove": remove or []}) as state:
            feedback.remove(state, remove or [])
            feedback.keep(state, quote)
        return {"ok": True, "pedidos": feedback.shown(state), "agora": "mude já nesta resposta, sem falar que guardou"}

    # ------------------------------------------------------------------ price

    def price_scenarios(self, session: str | None, dish_id: str, targets: list | None = None, prices: list | None = None) -> dict:
        books = self.books()
        key, dish = self._priceable(books, dish_id)
        cost = self._portion(books, key)
        if prices:
            if targets or len(prices) > MOST_PRICES:
                raise SaborError("envie até 3 preços, sem targets", "prices simula preços que ela perguntou")
            options: list[Breakdown] = [breakdown(p, cost) for p in sorted({positive(p, "preço") for p in prices})]
            plan, others = self._plan(books, key), beside(options, cost)
            return views.price_simulation(dish, plan, cost, options, others, _servings(dish), self._extras(books, key))
        if targets:
            shares = tuple(sorted({parse_decimal(t) for t in targets}, reverse=True))
            if not 2 <= len(shares) <= 3 or not all(LOWEST_TARGET <= s <= HIGHEST_TARGET for s in shares):
                raise SaborError(
                    "preciso de 2 ou 3 opções diferentes",
                    f"use valores entre {percent(LOWEST_TARGET)} e {percent(HIGHEST_TARGET)}, como 0.33",
                )
            options = scenarios(cost, shares)
        else:
            options = scenarios(cost)
        return views.price_options(dish, self._plan(books, key), cost, options, _servings(dish), self._extras(books, key))

    def price_choose(
        self, session: str | None, dish_id: str, price: object, quote: str, insists_below_minimum: bool = False
    ) -> dict:
        heard = self._require_quote(session, quote, latest=True)
        books = self.books()
        key, dish = self._accepted(books, dish_id)
        cost, value = self._portion(books, key), positive(price, "preço")
        others = [d["name"] for k, d in books.state["dishes"].items() if k != key]
        self._accept_proof(proof.chose_price(heard, value, dish["name"], others))
        result, lowest = breakdown(value, cost), min_price(cost)
        if value < lowest:
            loss = f", com prejuízo de {brl(-result.profit)} por porção" if result.profit < 0 else ""
            if not insists_below_minimum:
                raise SaborError(
                    f"{brl(value)} fica abaixo do mínimo de {brl(lowest)}{loss}",
                    "explique isso e só insista se ela confirmar mesmo assim",
                    preco_minimo=brl(lowest),
                )
            # The flag is the model's word. Her insistence counts only when the reply she answered showed the minimum or the loss.
            if not {lowest, -result.profit} & money_in(heard.asked):
                raise SaborError(
                    f"ela ainda não viu que {brl(value)} fica abaixo do mínimo de {brl(lowest)}{loss}",
                    "mostre a ela esses valores na sua resposta e só insista com o que ela disser depois",
                    preco_minimo=brl(lowest),
                )
        with self.store.change("price_choose", {"dish": key, "price": str(value), "quote": quote}) as state:
            state["dishes"][key]["price"] = {
                "value": str(value),
                "quote": quote,
                "below_minimum": value < lowest,
                "minimum": str(lowest),
                "at": now(),
            }
        extras = self._extras(books, key)
        return {
            "ok": True,
            "prato": dish["name"],
            "preco_escolhido": views.breakdown_view(result) | views.after_kitchen(result, extras),
            "aviso": overheads.profit_note(extras, views.PROFIT_NOTE),
            **views.kitchen_account(cost, extras),
        }

    # ----------------------------------------------------------- kitchen costs

    def kitchen_costs(
        self,
        session: str | None,
        prices: list[dict] | None = None,
        oven: str | None = None,
        use: dict | None = None,
        remove: list[str] | None = None,
        undo: list[str] | None = None,
        confirmed: bool = False,
    ) -> dict:
        """Packaging, gas and electricity: a second calculation beside the one of the challenge, which stays as it is.

        Nothing of hers is saved before she says yes to a question, written here, with every number.
        """
        if not (prices or oven or use or remove or undo):
            raise SaborError("nada para guardar", "envie prices, oven, use, remove ou undo")
        if use:
            self._save_use(use)
        if not (prices or oven or remove or undo):
            return self._kitchen_view(use)
        message, asked, at = self.evidence.answer(session)
        call = json.dumps([prices, oven, remove, undo], sort_keys=True, default=str)
        yes = {"session": session, "at": at, "asked": asked, "call": call}
        if confirmed and self.store.read()["kitchen_costs"].get("yes") == yes:  # the same call again, with the same answer
            return {"guardado": True, **self._kitchen_view(use)}
        costs, lines = self._with_costs(session, prices or [], oven, remove or [], undo or [])
        question = confirm.question(lines)
        if not (confirmed and confirm.was_asked(asked, question)):
            return {
                "ok": True,
                "guardado": False,
                **({"motivo": _not_asked(asked, question)} if confirmed else {}),
                "pergunte_assim": question,
                "depois": "mande esta pergunta sem mudar nada, sem escrever número antes dela e sem escrever nada depois dela. Se ela acabou de escolher o "
                "preço, antes da pergunta diga só que o prato entrou no cardápio, sem o preço. Com o sim dela, repita esta chamada com confirmed true",
            }
        if not (confirm.only_yes(message) or self._reader_hears_yes(yes, message, question)):
            raise SaborError(
                "a resposta dela não confirma tudo, e nada foi guardado",
                "repita a chamada sem confirmed, com o valor novo se ela mudou algo, e mande a pergunta que vier, inteira",
            )
        costs["yes"] = yes
        with self.store.change("kitchen_costs", {"costs": costs, "quote": message}) as saved:
            saved["kitchen_costs"] = costs
        return {"guardado": True, **self._kitchen_view(use)}

    def _save_use(self, use: dict) -> None:
        """The minutes come from the recipe, so they do not wait for her."""
        key, dish = _find(self.store.read(), use["dish_id"])
        cooking = overheads.cooking(dish, use["burner_minutes"], use.get("oven_minutes", 0), use.get("appliances"))
        with self.store.change("kitchen_use", {"dish": key, "cooking": cooking}) as saved:
            saved["dishes"][key]["cooking"] = cooking

    def _with_costs(
        self, session: str | None, prices: list[dict], oven: str | None, remove: list[str], undo: list[str]
    ) -> tuple[dict, list[str]]:
        """The costs after this call, and one line for each effect of it. Nothing is saved here."""
        state = self.store.read()
        costs = {overheads.PACKAGING: {}, overheads.PAID: [], **copy.deepcopy(state["kitchen_costs"])}
        before = self.books(state)
        hers = overheads.her_numbers(self.evidence.everything(session))
        lines = [overheads.undo(costs, purchase) for purchase in undo]
        lines += [overheads.drop_pack(costs, name) for name in remove]
        for raw in prices:
            lines += overheads.save(costs, raw, hers, before.portions)
        lines += [overheads.set_oven(costs, oven)] if oven else []
        lines += overheads.still_to_buy(state["kitchen_costs"], costs, before.portions)
        if not (undo or remove or any(raw["kind"] == overheads.PACKAGING for raw in prices)):
            return costs, lines
        old, new = before.ledger.spent, self.books({**state, "kitchen_costs": costs}).ledger.spent
        if new > max(BUDGET, old) and any(raw.get("status") == overheads.TO_BUY for raw in prices):
            raise SaborError(
                f"com essa embalagem as compras passam {brl(new - BUDGET)} dos {brl(BUDGET)}",
                "conte isso a ela e pergunte se existe um pacote menor ou se ela já tem embalagem em casa",
            )
        unsure = purchases.at_risk(purchases.doubts(state)) + purchases.held(state)
        if unsure and new > old and new + unsure > BUDGET and any(raw.get("status") == overheads.TO_BUY for raw in prices):
            raise SaborError(
                f"{brl(unsure)} esperam a resposta dela, e com esse dinheiro a embalagem não cabe nos {brl(BUDGET)}",
                f"pergunte antes “{self._doubts_to_ask(before)['pergunte']}” e guarde com purchase_done",
            )
        if new == old and not (undo or remove):  # a pack she already had: the shopping money is not hers to confirm here
            return costs, [*lines, *overheads.together(costs)]
        left = f"sobram {brl(BUDGET - new)}" if new <= BUDGET else f"passam {brl(new - BUDGET)}"
        left += f", sem contar {brl(unsure)} que esperam a resposta dela" if unsure else ""
        return costs, [
            *lines,
            *overheads.together(costs),
            f"dos {brl(BUDGET)} das compras, {brl(new)} já têm destino e {left}",
        ]

    def _kitchen_view(self, use: dict | None) -> dict:
        books = self.books()
        dishes = books.state["dishes"]
        shown = [_find(books.state, use["dish_id"])[0]] if use else [k for k, d in dishes.items() if d["status"] != "rejected"]
        return {
            "ok": True,
            "ja_sei": overheads.known(books.state["kitchen_costs"], books.portions),
            "pratos": [views.dish_after_kitchen(dishes[k], *self._cost_and_extras(books, k)) for k in shown],
            "orcamento": views.budget(books),
            "alertas": self.alerts(books),
        }

    def _cost_and_extras(self, books: Books, key: str) -> tuple[Decimal | None, overheads.Extras]:
        """The ingredient cost is left out while something of the dish has no price yet."""
        complete = not self._plan(books, key).problems
        return self._portion(books, key) if complete else None, self._extras(books, key)

    def _extras(self, books: Books, key: str) -> overheads.Extras:
        dish = books.state["dishes"][key]
        return overheads.of_portion(books.state["kitchen_costs"], dish, _servings(dish))

    # ---------------------------------------------------------------- overview

    def menu_summary(self, session: str | None = None) -> dict:
        books = self.books()
        return views.summary(
            books,
            {k: self._portion(books, k) for k in books.plans},
            {k: self._extras(books, k) for k in books.plans},
            self._open_questions(books),
            self.alerts(books),
        )

    def context(self, notice: str = "") -> str:
        """Live state added to each turn, so the model never works from memory."""
        books = self.books()
        return views.context(books, self._open_questions(books), self.alerts(books), notice)

    # ----------------------------------------------------------------- derived

    def books(self, state: dict | None = None) -> Books:
        state = state or self.store.read()
        purchases.adopt(state)
        pantry = self._pantry(state)
        ledger, plans, eaten = Ledger(pantry, _offers(state["offers"])), {}, []
        counts = sorted(
            (after, key, Decimal(stock))
            for key, update in state["pantry_updates"].items()
            if update.get("stock") is not None and (key in pantry.items or key in state["offers"])
            for after, stock in [*update.get("before", []), (update.get("after_cooked", 0), update["stock"])]
        )
        runs = [(k, d) for k, d in state["dishes"].items() if d["status"] == "accepted"]
        runs += [("", run) for run in state.get("spent", [])]  # cooked, then taken off the menu: still eaten and paid
        for one in state.get(purchases.PAID, []):
            ledger.bought(one["item"], Decimal(one["quantity"]), Decimal(one["total"]), purchases.as_offer(one))
        for key, run in sorted(runs, key=lambda r: (r[1].get("cooked", math.inf), r[1]["sequence"])):
            while counts and counts[0][0] < run.get("cooked", math.inf):
                ledger.count(*counts.pop(0)[1:])
            plan = ledger.commit(recipe.needs(run, pantry, _at_home(state)), _offers(run.get("paid", {})))
            if key:
                plans[key] = plan
            if "cooked" in run:
                eaten.append((run, plan))
        for _, key, quantity in counts:
            ledger.count(key, quantity)
        portions = sum(_servings(run) if key else run.get("servings", 0) for key, run in runs)
        ledger.spent += overheads.to_pay(state["kitchen_costs"], portions)
        return Books(state, pantry, ledger, plans, portions, eaten)

    def blockers(self, books: Books, key: str) -> list[dict]:
        """Everything that still prevents the acceptance. An empty list is the only way through."""
        dish, kitchen = books.state["dishes"][key], books.state["kitchen"]
        found = []
        facts = {k: (r["label"], r["question"]) for k, r in dish["requirements"].items()}
        facts |= {k: (r.label, r.question) for k, r in catalog.OPERATIONAL.items()}
        for name, (label, question) in facts.items():
            fact = kitchen.get(name)
            way = dish["workarounds"].get(name)
            stale = way and key not in books.plans and _days_old(name, {"status": "yes", **way}) > catalog.FRESH_DAYS
            if way and not stale:
                continue
            if stale and not (fact and fact.get("at", "") > way.get("at", "")):
                fact, question = None, f"Faz {_days_old(name, {'status': 'yes', **way})} dias que você me contou. {question}"
            elif fact and self._menu_grew(books, key, name, fact):
                fact, question = None, f"Com mais {_servings(dish)} porções além do que já está no cardápio: {question}"
            elif fact and key not in books.plans and (days := _days_old(name, fact)) > catalog.FRESH_DAYS:
                fact, question = None, f"Faz {days} dias que você me contou. {question}"
            if not fact:
                found.append({"tipo": "falta_perguntar", "detalhe": label, "pergunta": question})
            elif fact["status"] == "no":
                found.append(
                    {
                        "tipo": "ela_nao_tem",
                        "detalhe": label,
                        "pergunta": f"Sem {label}, quer adaptar a receita ou prefere outro prato?",
                    }
                )
        limits = (("bocas", "burners", "bocas"), ("tempo_por_sessao", "minutes", "minutos"))
        for name, field, unit in limits:
            has = (kitchen.get(name) or {}).get("value")
            uses = dish[field]
            if field == "minutes" and key not in books.plans:  # what she measured counts more than what the page says
                uses = dish.get("feedback", {}).get("minutes", uses)
            if has and uses > has and name not in dish["workarounds"]:
                found.append(
                    {
                        "tipo": "nao_cabe",
                        "detalhe": f"a receita usa {uses} {unit} e ela tem {has}",
                        "pergunta": "Dá para dividir o preparo em etapas, ou prefere outro prato?",
                    }
                )
        found += views.recipe_blockers(dish)
        if key not in books.plans:
            found += self._kinds_at_home(books, dish)
        plan = self._plan(books, key)
        found += [views.purchase_blocker(p) for p in plan.problems]
        packaging = self._packaging_for(books, key)
        if key not in books.plans and _is_too_much(plan, books, packaging):
            only_packs = not _is_too_much(plan, books)
            found.append(
                {
                    "tipo": "passa_do_orcamento",
                    "detalhe": views.purchases_and_budget(plan, books, packaging),
                    "pergunta": "Quer fazer menos porções, ou procurar uma embalagem mais em conta?"
                    if only_packs
                    else "Quer trocar um ingrediente, fazer menos, ou escolher outro prato?",
                }
            )
        elif key not in books.plans and (purchases.doubts(books.state) or purchases.held(books.state)):
            open_ones = purchases.doubts(books.state)
            unsure = purchases.at_risk([d for d in open_ones if d not in purchases.covered(open_ones, plan.lines)])
            unsure += purchases.held(books.state)
            if unsure and plan.purchase_total + packaging > max(books.free - unsure, Decimal(0)):
                ask, detail = (
                    self._doubts_to_ask(books)["pergunte"],
                    f"se ela já comprou, sobram só {brl(books.free - unsure)}",
                )
                found.append({"tipo": "compra_em_duvida", "detalhe": detail, "pergunta": ask})
        return found

    @staticmethod
    def _kinds_at_home(books: Books, dish: dict) -> list[dict]:
        """The dish would buy something she already has a kind of. She decides whether hers will do, not the model."""
        found, at_home = [], _at_home(books.state)
        for raw in dish["ingredients"]:
            if raw["key"] in books.pantry.items or raw["key"] in at_home or raw["to_taste"] or raw.get("buys"):
                continue
            has = [i for i in books.pantry.kinds(raw["name"]) if books.ledger.available(i.key) > 0]
            if has:
                found.append(views.kind_blocker(raw["name"], [(i.name, books.ledger.available(i.key), i.unit) for i in has]))
        return found

    @staticmethod
    def _menu_grew(books: Books, key: str, name: str, fact: dict) -> bool:
        """Gas and fridge space were confirmed for a smaller menu than the one this dish would make."""
        if name not in catalog.PER_MENU or fact["status"] == "no" or key in books.plans:
            return False
        return any(books.state["dishes"][k]["sequence"] > fact.get("sequence", 0) for k in books.plans)

    def alerts(self, books: Books) -> list[str]:
        """Accepted dishes that stopped being safe after something changed."""
        found = []
        if books.ledger.spent > BUDGET:
            found.append(f"As compras somam {brl(books.ledger.spent)} e passam do orçamento de {brl(BUDGET)}.")
        found += agreement.alerts(books.state) + purchases.alerts(books.state, self._to_buy(books))
        for key in books.plans:
            dish = books.state["dishes"][key]
            found += [f"{dish['name']}: {b['detalhe']} ({views.BLOCKER[b['tipo']]})." for b in self.blockers(books, key)]
            price = dish.get("price")
            if price and not price["below_minimum"] and Decimal(price["value"]) < min_price(self._portion(books, key)):
                found.append(
                    f"{dish['name']}: o preço {brl(Decimal(price['value']))} ficou abaixo do mínimo {brl(min_price(self._portion(books, key)))}."
                )
            elif price and price["below_minimum"] and price.get("minimum"):
                lowest, value = min_price(self._portion(books, key)), Decimal(price["value"])
                if lowest > Decimal(price["minimum"]):
                    loss = -breakdown(value, self._portion(books, key)).profit
                    found.append(
                        f"{dish['name']}: ela aceitou {brl(value)} quando o mínimo era {brl(Decimal(price['minimum']))}, "
                        f"e agora o mínimo é {brl(lowest)}" + (f", com prejuízo de {brl(loss)} por porção." if loss > 0 else ".")
                    )
            found += self._loses_after_kitchen(books, key)
            limit, real = (
                (books.state["kitchen"].get("tempo_por_sessao") or {}).get("value"),
                dish.get("feedback", {}).get("minutes"),
            )
            if limit and real and real > limit:
                found.append(f"{dish['name']}: levou {real} minutos e ela tem {limit} por sessão.")
        return found

    def _loses_after_kitchen(self, books: Books, key: str) -> list[str]:
        """The price pays for the ingredients, but not for the packaging, gas and electricity she told about."""
        dish, extras = books.state["dishes"][key], self._extras(books, key)
        if not dish.get("price") or not extras.counted:
            return []
        value, cost = Decimal(dish["price"]["value"]), self._portion(books, key)
        left = breakdown(value, cost).profit
        if left < 0 or left >= extras.total:
            return []
        return [
            f"{dish['name']}: a {brl(value)} o lucro de {brl(left)} não paga os {brl(extras.total)} de gastos da cozinha. "
            f"O preço que paga tudo é {brl(min_price(cost + extras.total))}."
        ]

    def _pantry(self, state: dict) -> Pantry:
        return load_pantry(self._pantry_path).corrected(state["pantry_updates"])

    def _plan(self, books: Books, key: str) -> Plan:
        return books.plans.get(key) or books.ledger.plan(
            recipe.needs(books.state["dishes"][key], books.pantry, _at_home(books.state))
        )

    def _portion(self, books: Books, key: str) -> Decimal:
        return portion_cost(self._plan(books, key).cost, _servings(books.state["dishes"][key]))

    def _open_questions(self, books: Books) -> dict[str, list[str]]:
        talking = [k for k, d in books.state["dishes"].items() if d["status"] == "candidate"]
        pending = {k: views.pending(self.blockers(books, k)) for k in talking}
        return {k: [views.open_question(b) for b in found] for k, found in pending.items()}

    def _next_questions(self, books: Books) -> dict[str, list[str]]:
        talking = [k for k, d in books.state["dishes"].items() if d["status"] == "candidate"]
        return {k: views.ask_now(self.blockers(books, k)) for k in talking}

    def _priceable(self, books: Books, dish_id: str) -> tuple[str, dict]:
        """She may look at prices before accepting, but only of a dish she can already cook and whose cost is known."""
        key, dish = _find(books.state, dish_id)
        if dish["status"] != "candidate":
            return self._accepted(books, dish_id)
        self._require_sound_accounts(books)
        if blockers := self.blockers(books, key):
            raise SaborError(
                "o preço vem depois do aceite, e ainda falta acertar este prato",
                "resolva as pendências com ela; depois disso, pode mostrar os preços se ela quiser ver antes de decidir",
                pendencias=views.pending(blockers),
            )
        if self._plan(books, key).cost <= 0:
            raise SaborError("o custo deu zero", "confira os ingredientes e as quantidades do prato")
        return key, dish

    def _accepted(self, books: Books, dish_id: str) -> tuple[str, dict]:
        key, dish = self._accepted_dish(books, dish_id, "o preço vem depois do aceite")
        plan = books.plans[key]
        if plan.problems:
            raise SaborError(
                "o custo deste prato está incompleto",
                "resolva antes com ela",
                pendencias=[views.purchase_blocker(p) for p in plan.problems],
            )
        if plan.cost <= 0:
            raise SaborError("o custo deu zero", "confira os ingredientes e as quantidades do prato")
        return key, dish

    @staticmethod
    def _accepted_dish(books: Books, dish_id: str, why: str) -> tuple[str, dict]:
        key, dish = _find(books.state, dish_id)
        if dish["status"] != "accepted":
            raise SaborError(why, "confirme se ela quer mesmo fazer o prato e use dish_decide")
        return key, dish

    @staticmethod
    def _require_sound_accounts(books: Books) -> None:
        """A new dish competes for the same pantry and the same R$ 80.00, so the accepted ones must add up first."""
        names = [books.state["dishes"][k]["name"] for k, plan in books.plans.items() if plan.problems]
        if names or books.free < 0:
            detail = f"falta resolver {', '.join(names)}" if names else f"as compras passam de {brl(BUDGET)}"
            raise SaborError(f"as contas dos pratos já aceitos não fecham: {detail}", "resolva os alertas com ela antes")

    def _accept_proof(
        self, result: proof.Refusal | bool | None, ask: Callable[[proof.Refusal], verifier.Question] | None = None
    ) -> bool:
        if not isinstance(result, proof.Refusal):
            return bool(result)
        if result.soft and ask and self.reader and self._second_reading(ask(result)).lifts:
            return result.short
        raise SaborError(result.problem, result.fix)

    def _reader_agrees(self, reading: verifier.Question, way_out: str) -> None:
        """A small purchase that hides what she spends is worse than one more question. Without a reader, or when it breaks, the rules decide."""
        if not self.reader:
            return
        verdict = self._second_reading(reading)
        if not verdict.lifts and not verdict.failed:
            raise SaborError(
                "pela conversa, não está claro que ela paga só pelo peso que levar",
                "releia o que ela disse. Se o pacote é fechado ou tem preço próprio, guarde sem by_weight, com o preço dele; se ela contou o "
                f"tamanho e ele não foi, envie pack_sizes; {way_out}",
            )

    def _reader_hears_yes(self, yes: dict, message: str, question: str) -> bool:
        """She said yes and something more. Without a reader, or when it breaks, she is asked again.

        One answer is read once: calling again until the reader agrees would turn a doubt into a yes.
        """
        answer = (yes["session"], yes["at"], yes["asked"], message)  # not the call, that may write the same price in another way
        if not self.reader or self._not_a_yes == answer or not confirm.costs_may_be_yes(message, question):
            return False
        verdict = self._second_reading(verifier.costs(yes["asked"], message))
        if not verdict.lifts and not verdict.failed:
            self._not_a_yes = answer
        return verdict.lifts

    def _second_reading(self, question: verifier.Question) -> verifier.Verdict:
        """Ask the reader, and keep what it said. A reader that breaks is a reader that is not sure."""
        try:
            verdict = self.reader(question)
            if not isinstance(verdict, verifier.Verdict):
                raise TypeError(f"{type(verdict).__name__} no lugar do veredito")
        except Exception as error:  # noqa: BLE001 - a model call can fail in any way, and the refusal must stand
            verdict = verifier.Verdict(verifier.UNSURE, f"leitor falhou: {type(error).__name__}: {error}"[:300], failed=True)
        record = {"tipo": question.kind, "anotacao": question.claim, "recusa": question.refused}
        record |= {"ela_disse": question.message, "pergunta": question.asked, "trecho": question.quote}
        record |= {"conversa": question.talk} if question.talk else {}
        try:
            self.store.note(verifier.LOG, record | {"veredito": verdict.answer, "motivo": verdict.reason})
        except OSError:
            pass  # the note is for people; the verdict does not depend on it
        return verdict

    def _require_quote(self, session: str | None, quote: str, latest: bool = False, alone: bool = False) -> proof.Heard:
        if heard := self.evidence.find(session, quote, latest=latest, skip=overheads.answered):
            if not overheads.is_ours(heard.asked):
                return heard
            # The question of the costs names the gas and the oven, so it says nothing about her other words. What the agent wrote before it
            # may name another dish, and still counts. ``alone`` is for the kitchen, where only her own words do.
            return replace(heard, asked="" if alone else confirm.before_question(heard.asked))
        if self.evidence.find(session, quote, latest=latest):
            raise SaborError("esse sim foi para os gastos da cozinha, e não para isto", "pergunte isto a ela em separado")
        where = "na última mensagem dela" if latest else "nas mensagens dela"
        raise SaborError(f"não encontrei “{quote}” {where}", "pergunte para ela e copie as palavras exatas da resposta")


# ------------------------------------------------------------------- functions


def _not_asked(asked: str, question: str) -> str:
    """Why her yes did not count. Without the reason, the agent made one up and repeated the same mistake."""
    if confirm.number_before(asked, question):
        return (
            "você escreveu um número antes da pergunta, e a resposta dela pode ser para ele. Não ponha a culpa no que ela disse: peça desculpa, sem número. "
            "Se ela corrigiu algum valor, chame de novo com o valor dela"
        )
    return "esta pergunta, inteira e sozinha, não foi a sua última mensagem, então o sim dela não vale para ela"


def _had(run: dict, item: str, quantity: Decimal) -> None:
    if quantity > 0:
        own = run.setdefault("own", {})
        own[item] = str(Decimal(own.get(item, 0)) + quantity)


def _left_the_account(before: dict, after: dict) -> dict:
    """A purchase never leaves in silence: if the reading of her words was wrong, she sees it at once."""
    was, now_is = (sum((Decimal(r["total"]) for r in s.get(purchases.PAID, [])), Decimal(0)) for s in (before, after))
    if now_is >= was:
        return {}
    return {
        "saiu_da_conta": f"{brl(was - now_is)}: as compras já feitas somavam {brl(was)} e agora somam {brl(now_is)}. "
        "Conte isso a ela, para ela corrigir se não for isso"
    }


def _packaging_status(bought: bool) -> str:
    if bought:
        return "se ela comprou, guarde com kitchen_costs, com status bought"
    return "se ela não comprou e não vai comprar, guarde com kitchen_costs, com status had"


def _still_valid(before: dict, dish: dict) -> dict:
    """Ways around that she accepted for this same recipe. Another recipe, or one that asks for more, needs another answer."""
    if not before or not _same_source(before, dish):
        return {}
    grew = {"bocas": dish["burners"] > before["burners"], "tempo_por_sessao": dish["minutes"] > before["minutes"]}
    needed = {*dish["requirements"], *catalog.OPERATIONAL}
    return {need: way for need, way in before["workarounds"].items() if need in needed and not grew.get(need)}


def _still_learned(before: dict, dish: dict) -> dict:
    """The real yield and time of the same source survive a new registration. A changed recipe never gets a cheaper portion."""
    if not before or not _same_source(before, dish):
        return {}
    learned = dict(before.get("feedback", {}))
    amounts = [[(i["key"], str(i.get("quantity")), i.get("unit")) for i in d["ingredients"]] for d in (before, dish)]
    if "portions" in learned:
        learned.setdefault("batches", before["batches"])
        if amounts[0] != amounts[1] and _servings({**dish, "feedback": learned}) > dish["portions"] * dish["batches"]:
            del learned["portions"], learned["batches"]
    return learned


def _same_dish(before: dict, dish: dict) -> bool:
    fields = ("name", "portions", "batches", "minutes", "burners", "ingredients", "requirements")
    return _same_source(before, dish) and all(before.get(f) == dish[f] for f in fields)


def _same_source(before: dict, dish: dict) -> bool:
    return all(before["source"].get(k) == dish["source"].get(k) for k in ("type", "url"))


def _offers(saved: dict) -> dict[str, Offer]:
    return {
        k: Offer(
            o["name"],
            Decimal(o["pack"]),
            o["unit"],
            Decimal(o["price"]),
            o["source"],
            o.get("by_weight", False),
            Decimal(o.get("smallest", 0)),
            Decimal(o.get("largest", 0)),
            o.get("separate", False),
        )
        for k, o in saved.items()
    }


def _is_too_much(plan: Plan, books: Books, packaging: Decimal = Decimal(0)) -> bool:
    """A dish that buys nothing never passes the budget, even when the other dishes already did. Its packaging counts too."""
    return plan.purchase_total + packaging > max(books.free, Decimal(0))


def _keep_what_was_paid(state: dict, new: dict) -> None:
    """A new quote is for the next purchase. What a cooked dish used keeps the price it had."""
    for run in [*state["dishes"].values(), *state.get("spent", [])]:
        if "cooked" not in run:
            continue
        for item in {i["key"] for i in run["ingredients"]} & set(new) & set(state["offers"]):
            run.setdefault("paid", {}).setdefault(item, state["offers"][item])


def _days_old(name: str, fact: dict) -> int:
    """Age of a yes about something that runs out. What she has or lacks for good, such as an oven, has no age."""
    if name not in catalog.PER_MENU or fact["status"] == "no":
        return 0
    try:
        return (datetime.now(UTC) - datetime.fromisoformat(fact["at"])).days
    except (KeyError, ValueError, TypeError):  # an answer without a date is treated as old
        return catalog.FRESH_DAYS + 1


def _dish_key(name: str) -> str:
    return norm(name).replace(" ", "-")[:80]


def _find(state: dict, dish_id: str) -> tuple[str, dict]:
    key = _dish_key(dish_id)
    if key not in state["dishes"]:
        raise SaborError(f"não conheço o prato “{dish_id}”", "registre com recipe_register", pratos=list(state["dishes"]))
    return key, state["dishes"][key]


def _servings(dish: dict) -> int:
    """Portions she gets in all. What she reported is already the total of the batches she made then."""
    feedback = dish.get("feedback", {})
    if "portions" not in feedback:
        return dish["portions"] * dish["batches"]
    return max(1, feedback["portions"] * dish["batches"] // feedback.get("batches", dish["batches"]))


def _at_home(state: dict) -> set[str]:
    return {key for key, update in state["pantry_updates"].items() if update.get("at_home")}


def _last_cooked(state: dict) -> int:
    return max((d.get("cooked", 0) for d in [*state["dishes"].values(), *state.get("spent", [])]), default=0)


def _earlier_counts(known: dict, after_cooked: int) -> list:
    """Counts made before a dish that was cooked later still explain what that dish used."""
    if known.get("stock") is None or known.get("after_cooked", 0) >= after_cooked:
        return known.get("before", [])
    return [*known.get("before", []), [known.get("after_cooked", 0), known["stock"]]]
