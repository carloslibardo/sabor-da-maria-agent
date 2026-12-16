"""Use cases behind the tools. Every rule that protects Dona Maria is enforced here, not in the prompt."""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from . import catalog, proof, views
from .evidence import Evidence, canonical_url
from .ledger import BUDGET, Ledger, Need, Offer, Plan
from .pantry import Pantry, clean_name, load_pantry
from .pricing import HIGHEST_TARGET, LOWEST_TARGET, breakdown, min_price, portion_cost, scenarios
from .store import Store, now
from .text import brl, contains, money_in, norm, numbers_in, parse_decimal, percent
from .units import convert, to_base

_SEASONING = re.compile(
    r"\b(agua|sal|pimenta|cheiro verde|salsinha|salsa|cebolinha|coentro|oregano|louro|manjericao|temperos?|ervas?|noz moscada|cominho"
    r"|colorau|paprica|acafrao|curcuma|canela|alecrim|tomilho)\b"
)
_PREPARATION = re.compile(r"\b(modo de preparo|modo de fazer|como fazer|como preparar|preparo|instrucoes)\b")
_PREPARATION_CHARS = 5000


class SaborError(Exception):
    """A request the rules refuse, with the way out."""

    def __init__(self, problem: str, fix: str, **details: object) -> None:
        super().__init__(problem)
        self.payload = {"ok": False, "erro": problem, "como_resolver": fix, **details}


@dataclass
class Books:
    """What follows from the state at one moment: corrected pantry, accepted plans, and the ledger after them."""

    state: dict
    pantry: Pantry
    ledger: Ledger
    plans: dict[str, Plan]

    @property
    def free(self) -> Decimal:
        return BUDGET - self.ledger.spent


class Consultant:
    def __init__(self, store: Store, pantry_path: Path, evidence: Evidence) -> None:
        self.store = store
        self.evidence = evidence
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
        self, session: str | None, item: str, unit: str, quote: str, stock_quantity: object = None, pack_quantity: object = None
    ) -> dict:
        self._require_quote(session, quote)
        books = self.books()
        found = books.pantry.match(item).item
        if not found:
            raise SaborError(f"“{item}” não está na despensa", "use o nome que aparece em pantry_view")
        if (stock_quantity is None) == (pack_quantity is None):
            raise SaborError(
                "informe o estoque ou o tamanho da embalagem, um de cada vez", "envie stock_quantity ou pack_quantity"
            )
        update = dict(books.state["pantry_updates"].get(found.key, {}))
        if pack_quantity is not None:
            if found.unit != "un":
                raise SaborError(f"a planilha já diz o tamanho de {found.name}", "use stock_quantity para corrigir quanto sobrou")
            size = to_base(_positive(pack_quantity, "tamanho da embalagem"), unit)
            if not size or size[1] == "un":
                raise SaborError(f"não entendi a unidade “{unit}”", "use g, kg, ml ou L")
            update |= {"pack": str(size[0].quantity), "unit": size[1]}
        else:
            amount = convert(_positive(stock_quantity, "estoque", zero=True), unit, found.unit, found.key)
            if not amount:
                raise SaborError(f"não sei converter “{unit}” para {found.unit}", "use a mesma medida da planilha")
            update["stock"] = str(amount.quantity)
        with self.store.change("pantry_update", {"item": found.key, **update, "quote": quote}) as state:
            state["pantry_updates"][found.key] = {**update, "quote": quote, "at": now()}
        books = self.books()
        return {"ok": True, "item": views.pantry_item(books.pantry.items[found.key], books.ledger), "alertas": self.alerts(books)}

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
    ) -> dict:
        page_text, source = self._source(session, source_url, own_recipe_quote)
        if not ingredients or not steps.strip():
            raise SaborError("a receita precisa de ingredientes e modo de preparo", "copie os dois da receita")
        key = norm(dish_id or name).replace(" ", "-")[:40]
        state = self.store.read()
        if state["dishes"].get(key, {}).get("status") == "accepted":
            raise SaborError("este prato já foi aceito", "se ela quiser mudar a receita, use dish_decide com withdraw antes")
        pantry = self._pantry(state)
        preparation = f"{steps}\n{_preparation(page_text)}"
        dish = {
            "name": name.strip(),
            "portions": _whole(portions, "porções"),
            "minutes": _whole(minutes, "tempo de preparo"),
            "burners": _whole(burners, "bocas usadas", zero=True),
            "batches": _whole(batches, "levas"),
            "source": source,
            "ingredients": [_ingredient(i, pantry, page_text if source["type"] == "web" else None) for i in ingredients],
            "requirements": catalog.declared(equipment or [], techniques or [], preparation),
            "workarounds": {},
            "status": "candidate",
            "at": now(),
        }
        with self.store.change("recipe_register", {"dish": key, "source": source}) as state:
            state["dishes"][key] = dish
        return {**self.dish_check(session, key), "ingredientes_registrados": [views.registered(i) for i in dish["ingredients"]]}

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
        return views.check(key, dish, self._plan(books, key), books, self.blockers(books, key), _servings(dish))

    # ---------------------------------------------------------------- kitchen

    def kitchen_confirm(self, session: str | None, facts: list[dict] | None = None, workaround: dict | None = None) -> dict:
        if not facts and not workaround:
            raise SaborError("nada para guardar", "envie facts ou workaround")
        state = self.store.read()
        saved = {key: fact for key, fact in (self._fact(session, state, f) for f in facts or [])}
        self._limit_short_answers(state["kitchen"], saved)
        detour = self._workaround(session, state, workaround) if workaround else None
        with self.store.change("kitchen_confirm", {"facts": saved, "workaround": detour}) as state:
            state["kitchen"].update(saved)
            if detour:
                state["dishes"][detour[0]]["workarounds"][detour[1]] = detour[2]
        books = self.books()
        return {
            "ok": True,
            "cozinha": views.kitchen(books.state),
            "falta_por_prato": self._open_questions(books),
            "alertas": self.alerts(books),
        }

    def _fact(self, session: str | None, state: dict, fact: dict) -> tuple[str, dict]:
        heard = self._require_quote(session, fact["quote"])
        key, label = self._fact_key(state, fact["fact"])
        value, status = fact.get("value"), fact["status"]
        if key in catalog.WITH_VALUE and status == "yes":
            if value is None:
                raise SaborError(f"falta o número em “{fact['fact']}”", "envie value: número de bocas, ou minutos por sessão")
            value = _whole(value, fact["fact"])
        short = self._accept_proof(proof.confirms(heard, catalog.subject(key, label), status, value))
        before = state["kitchen"].get(key)
        if before and before["status"] != status and self.evidence.position(session, before["quote"]) > heard.index:
            raise SaborError(
                f"a resposta “{before['quote']}” é mais recente que “{fact['quote']}”",
                "vale a última palavra dela; pergunte de novo",
            )
        answer = f"{heard.session}:{heard.index}" if short else ""
        saved = {"label": label, "status": status, "value": value, "quote": fact["quote"], "answer": answer}
        return key, {**saved, "sequence": state["sequence"], "at": now()}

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
        self._accept_proof(proof.works_for_her(heard))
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
        offers = dict(self._offer(session, pantry, item) for item in items)
        with self.store.change("purchase_quote", offers) as state:
            state["offers"].update(offers)
        used = {i["key"] for d in state["dishes"].values() for i in d["ingredients"]}
        books = self.books()
        return {
            "ok": True,
            "precos_guardados": [views.offer(o) for o in offers.values()],
            "nao_usados_em_nenhum_prato": [o["name"] for k, o in offers.items() if k not in used],
            "falta_por_prato": self._open_questions(books),
            "orcamento": views.budget(books),
            "alertas": self.alerts(books),
        }

    def _offer(self, session: str | None, pantry: Pantry, item: dict) -> tuple[str, dict]:
        name, source = item["ingredient"], item["source"]
        price = _positive(item["price"], f"preço de {name}")
        size = to_base(_positive(item["pack_quantity"], f"embalagem de {name}"), item["pack_unit"])
        if not size:
            raise SaborError(f"não entendi a embalagem de {name}", "use g, kg, ml, L ou un")
        if source == "maria":
            self._accept_proof(proof.said_price(self._require_quote(session, item.get("quote", "")), price))
        if source == "web" and price not in money_in(self._page(item.get("url", ""))["text"]):
            raise SaborError(
                f"o preço {brl(price)} de {name} não aparece na página", "confira a página, ou pergunte o preço para ela"
            )
        key = _key(name, pantry)
        origin = {k: item[k] for k in ("quote", "url") if item.get(k)}
        return key, {
            "name": name,
            "pack": str(size[0].quantity),
            "unit": size[1],
            "price": str(price),
            "source": source,
            **origin,
            "at": now(),
        }

    # --------------------------------------------------------------- decisions

    def dish_decide(self, session: str | None, dish_id: str, decision: str, quote: str, reason: str = "") -> dict:
        state = self.store.read()
        key, dish = _find(state, dish_id)
        allowed = {"accept": "candidate", "withdraw": "accepted", "reject": "candidate", "reopen": "rejected"}
        if dish["status"] != allowed[decision]:
            raise SaborError(f"o prato está como “{views.STATUS[dish['status']]}”", "veja a situação em menu_summary")
        heard = self._require_quote(session, quote, latest=decision == "accept")
        if decision == "accept":
            self._accept_proof(proof.accepts(heard, dish["name"]))
            blockers = self.blockers(self.books(state), key)
            if blockers:
                raise SaborError(
                    f"{dish['name']} ainda não pode ser aceito, então nada de comprar",
                    "resolva as pendências com ela, uma ou duas por vez",
                    pendencias=blockers,
                )
        target = {"accept": "accepted", "withdraw": "candidate", "reject": "rejected", "reopen": "candidate"}[decision]
        with self.store.change("dish_decide", {"dish": key, "decision": decision, "quote": quote, "reason": reason}) as state:
            dish = state["dishes"][key]
            dish["status"] = target
            dish["decision"] = {"quote": quote, "reason": reason, "at": now()}
            if decision == "accept":
                state["sequence"] += 1
                dish["sequence"] = state["sequence"]
            if decision == "withdraw":
                dish.pop("price", None)
        books = self.books()
        result = {
            "ok": True,
            "prato": dish["name"],
            "situacao": views.STATUS[target],
            "orcamento": views.budget(books),
            "alertas": self.alerts(books),
        }
        if decision == "accept":
            result |= {"compras": views.shopping(books), "proximo_passo": "mostre a lista de compras e siga para price_scenarios"}
        return result

    def dish_feedback(
        self, session: str | None, dish_id: str, quote: str, portions: object = None, minutes: object = None, note: str = ""
    ) -> dict:
        heard = self._require_quote(session, quote)
        books = self.books()
        key, dish = _find(books.state, dish_id)
        if dish["status"] != "accepted":
            raise SaborError("só dá para aprender com um prato aceito", "use isto depois que ela cozinhar")
        before = self._portion(books, key)
        feedback = dict(dish.get("feedback", {}))
        told = {k: _whole(v, k) for k, v in (("portions", portions), ("minutes", minutes)) if v is not None}
        for value in told.values():
            self._accept_proof(proof.said_number(heard, value))
        feedback |= told
        feedback |= {"quote": quote, "at": now()} | ({"note": note} if note else {})
        with self.store.change("dish_feedback", {"dish": key, **feedback}) as state:
            state["dishes"][key]["feedback"] = feedback
        books = self.books()
        after = self._portion(books, key)
        return {
            "ok": True,
            "prato": dish["name"],
            "custo_por_porcao": {"antes": brl(before), "agora": brl(after)},
            "preco_minimo": {"antes": brl(min_price(before)), "agora": brl(min_price(after))},
            "alertas": self.alerts(books),
        }

    # ------------------------------------------------------------------ price

    def price_scenarios(self, session: str | None, dish_id: str, targets: list | None = None) -> dict:
        books = self.books()
        key, dish = self._accepted(books, dish_id)
        cost = self._portion(books, key)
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
        return views.price_options(dish, cost, options, _servings(dish))

    def price_choose(
        self, session: str | None, dish_id: str, price: object, quote: str, insists_below_minimum: bool = False
    ) -> dict:
        heard = self._require_quote(session, quote, latest=True)
        books = self.books()
        key, dish = self._accepted(books, dish_id)
        cost, value = self._portion(books, key), _positive(price, "preço")
        self._accept_proof(proof.chose_price(heard, value))
        result = breakdown(value, cost)
        if result.profit < 0 and not insists_below_minimum:
            raise SaborError(
                f"{brl(value)} dá prejuízo de {brl(-result.profit)} por porção",
                "explique o prejuízo e só insista se ela confirmar mesmo assim",
                preco_minimo=brl(min_price(cost)),
            )
        with self.store.change("price_choose", {"dish": key, "price": str(value), "quote": quote}) as state:
            state["dishes"][key]["price"] = {"value": str(value), "quote": quote, "below_minimum": result.profit < 0, "at": now()}
        return {"ok": True, "prato": dish["name"], "preco_escolhido": views.breakdown_view(result), "aviso": views.PROFIT_NOTE}

    # ---------------------------------------------------------------- overview

    def menu_summary(self, session: str | None = None) -> dict:
        books = self.books()
        return views.summary(
            books, {k: self._portion(books, k) for k in books.plans}, self._open_questions(books), self.alerts(books)
        )

    def context(self) -> str:
        """Live state added to each turn, so the model never works from memory."""
        books = self.books()
        return views.context(books, self._open_questions(books), self.alerts(books))

    # ----------------------------------------------------------------- derived

    def books(self, state: dict | None = None) -> Books:
        state = state or self.store.read()
        pantry = self._pantry(state)
        offers = {
            k: Offer(o["name"], Decimal(o["pack"]), o["unit"], Decimal(o["price"]), o["source"])
            for k, o in state["offers"].items()
        }
        ledger = Ledger(pantry, offers)
        accepted = sorted((d["sequence"], k) for k, d in state["dishes"].items() if d["status"] == "accepted")
        plans = {key: ledger.commit(_needs(state["dishes"][key], pantry)) for _, key in accepted}
        return Books(state, pantry, ledger, plans)

    def blockers(self, books: Books, key: str) -> list[dict]:
        """Everything that still prevents the acceptance. An empty list is the only way through."""
        dish, kitchen = books.state["dishes"][key], books.state["kitchen"]
        found = []
        facts = {k: (r["label"], r["question"]) for k, r in dish["requirements"].items()}
        facts |= {k: (r.label, r.question) for k, r in catalog.OPERATIONAL.items()}
        for name, (label, question) in facts.items():
            fact = kitchen.get(name)
            if name in dish["workarounds"]:
                continue
            if fact and self._menu_grew(books, key, name, fact):
                fact, question = None, f"Com mais {_servings(dish)} porções além do que já está no cardápio: {question}"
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
            if has and dish[field] > has and name not in dish["workarounds"]:
                found.append(
                    {
                        "tipo": "nao_cabe",
                        "detalhe": f"a receita usa {dish[field]} {unit} e ela tem {has}",
                        "pergunta": "Dá para dividir o preparo em etapas, ou prefere outro prato?",
                    }
                )
        plan = self._plan(books, key)
        found += [views.purchase_blocker(p, books.state["offers"]) for p in plan.problems]
        if key not in books.plans and plan.purchase_total > books.free:
            found.append(
                {
                    "tipo": "passa_do_orcamento",
                    "detalhe": f"as compras somam {brl(plan.purchase_total)} e sobram {brl(books.free)}",
                    "pergunta": "Quer trocar um ingrediente, fazer menos, ou escolher outro prato?",
                }
            )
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
        for key in books.plans:
            dish = books.state["dishes"][key]
            found += [f"{dish['name']}: {b['detalhe']} ({views.BLOCKER[b['tipo']]})." for b in self.blockers(books, key)]
            price = dish.get("price")
            if price and not price["below_minimum"] and Decimal(price["value"]) < min_price(self._portion(books, key)):
                found.append(
                    f"{dish['name']}: o preço {brl(Decimal(price['value']))} ficou abaixo do mínimo {brl(min_price(self._portion(books, key)))}."
                )
            limit, real = (
                (books.state["kitchen"].get("tempo_por_sessao") or {}).get("value"),
                dish.get("feedback", {}).get("minutes"),
            )
            if limit and real and real > limit:
                found.append(f"{dish['name']}: levou {real} minutos e ela tem {limit} por sessão.")
        return found

    def _pantry(self, state: dict) -> Pantry:
        return load_pantry(self._pantry_path).corrected(state["pantry_updates"])

    def _plan(self, books: Books, key: str) -> Plan:
        return books.plans.get(key) or books.ledger.plan(_needs(books.state["dishes"][key], books.pantry))

    def _portion(self, books: Books, key: str) -> Decimal:
        return portion_cost(self._plan(books, key).cost, _servings(books.state["dishes"][key]))

    def _open_questions(self, books: Books) -> dict[str, list[str]]:
        pending = {k: self.blockers(books, k) for k, d in books.state["dishes"].items() if d["status"] == "candidate"}
        return {k: [b["pergunta"] for b in found] for k, found in pending.items()}

    def _accepted(self, books: Books, dish_id: str) -> tuple[str, dict]:
        key, dish = _find(books.state, dish_id)
        if dish["status"] != "accepted":
            raise SaborError("o preço vem depois do aceite", "confirme se ela quer mesmo fazer o prato e use dish_decide")
        if self._plan(books, key).cost <= 0:
            raise SaborError("o custo deu zero", "confira os ingredientes e as quantidades do prato")
        return key, dish

    @staticmethod
    def _accept_proof(result: proof.Refusal | bool | None) -> bool:
        if isinstance(result, proof.Refusal):
            raise SaborError(result.problem, result.fix)
        return bool(result)

    def _require_quote(self, session: str | None, quote: str, latest: bool = False) -> proof.Heard:
        if heard := self.evidence.find(session, quote, latest=latest):
            return heard
        where = "na última mensagem dela" if latest else "nas mensagens dela"
        raise SaborError(f"não encontrei “{quote}” {where}", "pergunte para ela e copie as palavras exatas da resposta")


# ------------------------------------------------------------------- functions


def _find(state: dict, dish_id: str) -> tuple[str, dict]:
    key = norm(dish_id).replace(" ", "-")[:40]
    if key not in state["dishes"]:
        raise SaborError(f"não conheço o prato “{dish_id}”", "registre com recipe_register", pratos=list(state["dishes"]))
    return key, state["dishes"][key]


def _servings(dish: dict) -> int:
    return dish.get("feedback", {}).get("portions", dish["portions"]) * dish["batches"]


def _key(name: str, pantry: Pantry) -> str:
    found = pantry.match(name).item
    return found.key if found else clean_name(name)


def _ingredient(raw: dict, pantry: Pantry, page_text: str | None) -> dict:
    name = raw["name"].strip()
    chosen = raw.get("pantry_item")
    match = pantry.match(name)
    if chosen and not pantry.get(chosen):
        raise SaborError(f"“{chosen}” não é um item da despensa", "copie o nome exato de pantry_view, ou deixe pantry_item vazio")
    key = norm(chosen) if chosen else _key(name, pantry)
    to_taste = bool(raw.get("to_taste")) and raw.get("quantity") is None
    if to_taste and not _SEASONING.search(norm(name)):
        raise SaborError(f"“{name}” precisa de quantidade", "só água, sal e temperos podem ficar a gosto")
    if not to_taste and raw.get("quantity") is None:
        raise SaborError(f"falta a quantidade de “{name}”", "copie da receita, ou marque to_taste se for tempero")
    quantity = None if to_taste else _positive(raw["quantity"], f"quantidade de {name}")
    return {
        "name": name,
        "key": key,
        "quantity": None if quantity is None else str(quantity),
        "unit": raw.get("unit", ""),
        "to_taste": to_taste,
        "estimated": bool(raw.get("estimated")),
        "substitution": pantry.get(chosen).name if chosen and (not match.item or match.item.key != key) else "",
        "similar": [] if key in pantry.items else match.candidates,
        "note": _page_note(raw.get("source_text", ""), quantity, page_text),
    }


def _page_note(line: str, quantity: Decimal | None, page_text: str | None) -> str:
    """Difference between what the model registered and what the page says. Empty when they agree."""
    if page_text is None:
        return ""
    if not line or not contains(page_text, line):
        return "não achei esta linha na página"
    written = numbers_in(line)
    if quantity is not None and written and all(abs(n - quantity) > Decimal("0.01") for n in written):
        return f"a página diz “{line.strip()}”"
    return ""


def _preparation(page_text: str) -> str:
    """Only the preparation part of a page. Menus and related recipes would raise false requirements."""
    plain = norm(page_text)
    start = _PREPARATION.search(plain)
    return plain[start.start() : start.start() + _PREPARATION_CHARS] if start else ""


def _needs(dish: dict, pantry: Pantry) -> list[Need]:
    return [_need(i, pantry, dish["batches"]) for i in dish["ingredients"] if i["key"] != "agua"]


def _need(ingredient: dict, pantry: Pantry, batches: int) -> Need:
    key, name, item = ingredient["key"], ingredient["name"], pantry.items.get(ingredient["key"])
    if ingredient["to_taste"]:
        return Need(key, name, None, item.unit if item else "un", to_taste=True)
    quantity = Decimal(ingredient["quantity"]) * batches
    if item:
        converted, unit = convert(quantity, ingredient["unit"], item.unit, key), item.unit
    else:
        converted, unit = to_base(quantity, ingredient["unit"]) or (None, "")
    if converted is None:
        return Need(key, name, None, unit, problem="pack_size" if item and item.pack_unknown else "unit")
    return Need(key, name, converted.quantity, unit, estimated=converted.estimated or ingredient["estimated"])


def _positive(value: object, what: str, zero: bool = False) -> Decimal:
    try:
        number = parse_decimal(value)
    except ValueError:
        number = Decimal(-1)
    if number < 0 or (number == 0 and not zero):
        raise SaborError(f"{what}: “{value}” não serve", "envie um número maior que zero")
    return number


def _whole(value: object, what: str, zero: bool = False) -> int:
    number = _positive(value, what, zero)
    if number != number.to_integral_value():
        raise SaborError(f"{what}: “{value}” precisa ser um número inteiro", "arredonde para baixo")
    return int(number)
