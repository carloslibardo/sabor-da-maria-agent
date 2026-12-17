import pytest

from sabor.consultant import Consultant
from sabor.evidence import Evidence
from sabor.store import Store

from .helpers import REAL_SHEET

URL = "https://www.receitas.com.br/escondidinho"
PAGE = """Escondidinho de frango. Receitas de forno para o domingo.
Rendimento: 6 porções
Ingredientes
- 600 g de peito de frango
- 1 kg de batata
- 2 colheres (sopa) de manteiga
- 1 caixinha (200 g) de creme de leite
- Sal a gosto
Modo de preparo
Cozinhe a batata e amasse com a manteiga. Refogue o frango, junte o creme de leite e monte.
Leve ao forno por 20 minutos.
Creme de leite a partir de R$ 4,50."""


class Table:
    """Dona Maria and the agent at the same table: she talks, the tools answer."""

    def __init__(self, root):
        self.evidence = Evidence()
        self.store = Store(root)
        self.agent = Consultant(self.store, REAL_SHEET, self.evidence)
        self.history: list[dict] = []

    def says(self, text: str) -> None:
        self.evidence.start_turn("s1", text, self.history)
        self.history.append({"role": "user", "content": text})

    def asks(self, text: str) -> None:
        """What the agent wrote before her next message."""
        if text:
            self.history.append({"role": "assistant", "content": text})

    def new_session(self) -> None:
        self.evidence = Evidence()
        self.agent = Consultant(Store(self.store.root), REAL_SHEET, self.evidence)
        self.history = []

    def opens(self, url: str = URL, text: str = PAGE) -> None:
        from sabor.evidence import canonical_url

        self.store.save_page(canonical_url(url), "Receita", text)

    def escondidinho(self, **changes) -> dict:
        """The recipe of the page. Other ingredients are written on the page too, unless they bring their own ``source_text``."""
        written = []
        for item in changes.get("ingredients", []):
            if "source_text" not in item:
                item = item | {"source_text": f"{item.get('quantity', '')} {item.get('unit', '')} de {item['name']}"}
            written.append(item)
        if written:
            changes["ingredients"] = written
        self.opens(text="\n".join([PAGE, *(i["source_text"] for i in written if i["source_text"] and i.get("on_page", True))]))
        for item in written:
            item.pop("on_page", None)
        recipe = {
            "name": "Escondidinho de frango",
            "portions": 6,
            "minutes": 60,
            "burners": 2,
            "ingredients": [
                {"name": "peito de frango", "quantity": 600, "unit": "g", "source_text": "600 g de peito de frango"},
                {"name": "batata", "quantity": 1, "unit": "kg", "source_text": "1 kg de batata"},
                {"name": "manteiga", "quantity": 2, "unit": "colheres (sopa)", "source_text": "2 colheres (sopa) de manteiga"},
                {"name": "creme de leite", "quantity": 200, "unit": "g", "source_text": "1 caixinha (200 g) de creme de leite"},
                {"name": "sal", "to_taste": True, "source_text": "Sal a gosto"},
            ],
            "steps": "Cozinhe a batata, refogue o frango, monte e sirva.",
            "source_url": URL,
        } | changes
        return self.agent.recipe_register("s1", **recipe)

    def kitchen_is_ready(self, oven: str = "yes") -> None:
        has_oven = "tenho forno" if oven == "yes" else "não tenho forno"
        self.says(
            f"tenho fogão de 4 bocas, o gás dá conta, a energia é boa, sobra espaço na geladeira e tenho 120 minutos. E {has_oven}"
        )
        facts = [
            ("bocas", "yes", 4, "fogão de 4 bocas"),
            ("gas", "yes", None, "o gás dá conta"),
            ("energia", "yes", None, "a energia é boa"),
            ("espaco_geladeira", "yes", None, "sobra espaço na geladeira"),
            ("tempo_por_sessao", "yes", 120, "tenho 120 minutos"),
            ("forno", oven, None, has_oven),
        ]
        self.agent.kitchen_confirm("s1", [{"fact": f, "status": s, "value": v, "quote": q} for f, s, v, q in facts])

    def cream_costs(self, price="4,50") -> dict:
        self.says(f"o creme de leite de 200 g custa {price}")
        return self.agent.purchase_quote(
            "s1",
            [
                {
                    "ingredient": "creme de leite",
                    "pack_quantity": 200,
                    "pack_unit": "g",
                    "price": price,
                    "source": "maria",
                    "quote": "creme de leite de 200 g",
                }
            ],
        )

    def accepts(self, dish="escondidinho-de-frango") -> dict:
        self.says("pode ser, aceito esse prato")
        return self.agent.dish_decide("s1", dish, "accept", "aceito esse prato")


@pytest.fixture
def table(tmp_path):
    return Table(tmp_path / "state")


@pytest.fixture
def ready(table):
    """Everything is proven; only her acceptance is missing."""
    table.escondidinho()
    table.kitchen_is_ready()
    table.cream_costs()
    return table


@pytest.fixture
def accepted(ready):
    ready.accepts()
    return ready
