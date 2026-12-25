"""Tool schemas. Descriptions tell the model when to call each tool; the rules themselves are enforced in code."""

QUOTE = {
    "type": "string",
    "description": "Dona Maria's literal words, copied from her messages, that prove this. Never paraphrase and never write words for her.",
}


def _object(properties: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}


_INGREDIENT = _object(
    {
        "name": {"type": "string", "description": "Ingredient as written in the recipe, e.g. 'cebola média picada'."},
        "quantity": {"type": "number", "description": "Amount as written in the recipe. Omit only for seasoning 'a gosto'."},
        "unit": {
            "type": "string",
            "description": "Unit as written: g, kg, ml, L, un, xícara, colher de sopa, dente... Empty for units.",
        },
        "source_text": {"type": "string", "description": "The ingredient line copied from the page, used to check it."},
        "pantry_item": {
            "type": "string",
            "description": (
                "Exact name from pantry_view. Fill it in the first call when the pantry has the same product under another name. "
                "Leave it out when it is only a similar product, until she agrees to use what she has."
            ),
        },
        "to_taste": {"type": "boolean", "description": "True for water, salt, pepper or herbs 'a gosto' without an amount."},
        "estimated": {
            "type": "boolean",
            "description": "True when you converted the amount yourself, e.g. '1 caixinha' to 200 g. Tell her it is approximate.",
        },
        "change_quote": QUOTE
        | {
            "description": "Only when the amount differs from the page because she wants it so: her words asking for or agreeing to it."
        },
        "buy_quote": QUOTE
        | {
            "description": "Only after a 'tem_parecido' pending: she has a kind of this at home and said she would rather buy it. Her words."
        },
    },
    ["name"],
)

TOOLS = [
    {
        "name": "pantry_view",
        "description": "Dona Maria's pantry: what is left of each item after accepted dishes, unit cost, spreadsheet warnings and budget left.",
        "parameters": _object({"search": {"type": "string", "description": "Optional item name to look up."}}, []),
    },
    {
        "name": "pantry_update",
        "description": (
            "Correct the pantry when she says so: stock left of an item, the package size the spreadsheet does not give, "
            "or a seasoning (pepper, oregano) that she has at home and the spreadsheet does not list."
        ),
        "parameters": _object(
            {
                "item": {"type": "string"},
                "stock_quantity": {"type": "number", "description": "How much is in her kitchen now."},
                "cooked_dishes": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "With stock_quantity: accepted dishes she has already cooked, so they are not deducted again.",
                },
                "pack_quantity": {"type": "number", "description": "Content of one package, for items listed only as 'un'."},
                "unit": {"type": "string", "description": "Unit of the quantity: g, kg, ml, L, un."},
                "has_at_home": {
                    "type": "boolean",
                    "description": "True when she has this seasoning at home. It is not bought and stays out of the cost.",
                },
                "quote": QUOTE,
            },
            ["item", "quote"],
        ),
    },
    {
        "name": "recipe_register",
        "description": (
            "Register a candidate dish so it can be checked. A web recipe needs a page you opened with web_extract in this "
            "conversation; copy quantities exactly as on the page. Her own recipe needs her words. Returns ingredients matched "
            "to the pantry, what to buy, cost, and the open questions about her kitchen. Registering does not accept anything."
        ),
        "parameters": _object(
            {
                "name": {"type": "string"},
                "dish_id": {"type": "string", "description": "Id of a dish to replace. Omit for a new dish."},
                "source_url": {"type": "string", "description": "Page the recipe came from, opened with web_extract."},
                "own_recipe_quote": QUOTE | {"description": "For her own recipe: her words saying the recipe is hers."},
                "portions": {"type": "integer", "minimum": 1, "description": "Yield of one batch, as the page says."},
                "portions_quote": QUOTE | {"description": "Her words, when she says it yields a different number of portions."},
                "batches": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "How many times she will make the recipe. Default 1.",
                },
                "minutes": {"type": "integer", "minimum": 1, "description": "Total time of one batch, from the recipe."},
                "burners": {"type": "integer", "minimum": 0, "description": "Stove burners used at the same time."},
                "ingredients": {"type": "array", "items": _INGREDIENT, "minItems": 1},
                "steps": {"type": "string", "description": "The preparation steps, copied or summarised from the recipe."},
                "equipment": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Equipment beyond pans and a stove, without which the dish cannot be made. "
                    "Leave out what the page only suggests, and what only a side dish needs.",
                },
                "techniques": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Techniques that can ruin the dish. Leave out everyday cooking such as chopping, frying onions or mashing.",
                },
            },
            ["name", "portions", "minutes", "burners", "ingredients", "steps"],
        ),
    },
    {
        "name": "kitchen_confirm",
        "description": (
            "Save what she told you about her kitchen: equipment, techniques, stove burners, gas, energy, fridge space and minutes "
            "per cooking session. Or save a workaround she confirmed for one dish. Facts are kept for future conversations; gas and "
            "fridge space are asked again after a week."
        ),
        "parameters": _object(
            {
                "facts": {
                    "type": "array",
                    "items": _object(
                        {
                            "fact": {
                                "type": "string",
                                "description": "Requirement name as dish_check shows it, e.g. 'forno', 'bocas do fogão', 'gás'.",
                            },
                            "status": {"type": "string", "enum": ["yes", "no"]},
                            "value": {
                                "type": "integer",
                                "description": (
                                    "Burners she can use, or minutes she has per session. What one recipe uses or takes is not her limit: ask."
                                ),
                            },
                            "quote": QUOTE,
                        },
                        ["fact", "status", "quote"],
                    ),
                },
                "workaround": _object(
                    {"dish_id": {"type": "string"}, "fact": {"type": "string"}, "note": {"type": "string"}, "quote": QUOTE},
                    ["dish_id", "fact", "note", "quote"],
                ),
            },
            [],
        ),
    },
    {
        "name": "purchase_quote",
        "description": (
            "Save the price of something she must buy. source 'maria' needs her words; 'web' needs an opened page that shows "
            "the price; 'estimate' is allowed only to show her a number, and blocks acceptance until she confirms it: ask her in the same "
            "message, even when the rough price came from her. "
            "A weaker source never replaces a better one. "
            "For a price per kilo or litre, send that price with by_weight: the tool works out what she pays, so never ask her for the "
            "price of the package, unless a refusal tells you to."
        ),
        "parameters": _object(
            {
                "items": {
                    "type": "array",
                    "minItems": 1,
                    "items": _object(
                        {
                            "ingredient": {"type": "string"},
                            "pack_quantity": {"type": "number"},
                            "pack_unit": {"type": "string"},
                            "price": {"type": "number"},
                            "source": {"type": "string", "enum": ["maria", "web", "estimate"]},
                            "by_weight": {
                                "type": "boolean",
                                "description": (
                                    "True when the price is for each kilo or litre and she can buy less, e.g. '100 reais o kg' is price 100, "
                                    "pack_quantity 1, pack_unit 'kg'. Needs pack_sizes, or her word that she can buy less. A closed package of 1 kg is not by weight."
                                ),
                            },
                            "pack_sizes": {
                                "type": "array",
                                "items": {"type": "number"},
                                "maxItems": 2,
                                "description": (
                                    "Only with by_weight, and required when she or the page told a package size. Always in g or ml, never in kilos: "
                                    "smallest and largest package, e.g. [150, 300] for 'pacotes de 150 a 300g', or the only size, e.g. [1000] "
                                    "for 'pacote de 1 kg'."
                                ),
                            },
                            "quote": QUOTE,
                            "url": {"type": "string"},
                        },
                        ["ingredient", "pack_quantity", "pack_unit", "price", "source"],
                    ),
                }
            },
            ["items"],
        ),
    },
    {
        "name": "purchase_done",
        "description": (
            "She says that she bought something, or that she did not. Money spent stays out of the R$ 80 even if the dish leaves the "
            "menu. Call it whenever she says so, and with her answer to a `pergunte` or `conferir` about a purchase. Without items, it "
            "covers everything she said about the shopping list. A refusal comes with the question to ask her: copy it whole, alone in the "
            "message, and call again with her answer in quote. Packaging goes in kitchen_costs."
        ),
        "parameters": _object(
            {
                "bought": {"type": "boolean", "description": "True when she bought it, false when she says that she did not."},
                "items": {
                    "type": "array",
                    "minItems": 1,
                    "description": "Only what she named. Omit it for 'comprei tudo' or 'não comprei nada'.",
                    "items": _object(
                        {
                            "ingredient": {"type": "string"},
                            "packs": {
                                "type": "integer",
                                "minimum": 1,
                                "description": "Packages, only when she says how many. Omit it for what the list asks.",
                            },
                            "amount": {
                                "type": "number",
                                "description": "How much came home, for what is sold by weight, when she says it.",
                            },
                            "unit": {"type": "string", "description": "Unit of amount: g, kg, ml or L."},
                            "paid": {
                                "type": "number",
                                "description": "What she paid in all for this item, only when she says it. Never your own sum, unless a refusal gives it.",
                            },
                        },
                        ["ingredient"],
                    ),
                },
                "quote": QUOTE,
            },
            ["bought", "quote"],
        ),
    },
    {
        "name": "dish_check",
        "description": "Full check of one dish: pantry use, purchases, cost, budget after it, and every open item with the question to ask.",
        "parameters": _object({"dish_id": {"type": "string"}}, ["dish_id"]),
    },
    {
        "name": "dish_decide",
        "description": (
            "Record her decision. 'accept' works only when dish_check has no open item and her latest message says she accepts. "
            "'reject' keeps her reason. 'withdraw' undoes an acceptance and frees stock and the money not spent yet: what she already bought stays spent. Send "
            "the question in `pergunte` when it comes. 'reopen' brings back a rejected dish."
        ),
        "parameters": _object(
            {
                "dish_id": {"type": "string"},
                "decision": {"type": "string", "enum": ["accept", "reject", "withdraw", "reopen"]},
                "quote": QUOTE,
                "reason": {"type": "string"},
            },
            ["dish_id", "decision", "quote"],
        ),
    },
    {
        "name": "dish_feedback",
        "description": "After she cooks an accepted dish: real portions, real minutes and notes. Cost and minimum price are recalculated.",
        "parameters": _object(
            {
                "dish_id": {"type": "string"},
                "portions": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "Total portions she got from all the batches she made, not per batch.",
                },
                "minutes": {"type": "integer", "minimum": 1, "description": "Real time in minutes: 2h30 is 150."},
                "note": {"type": "string"},
                "quote": QUOTE,
            },
            ["dish_id", "quote"],
        ),
    },
    {
        "name": "agent_feedback",
        "description": (
            "Keep what she asks or complains about you, the consultant: shorter messages, fewer questions, simpler words, how to call her. "
            "It reaches every future conversation. Not for the kitchen, dishes, prices or taste in food, and it never changes a rule."
        ),
        "parameters": _object(
            {
                "quote": QUOTE,
                "remove": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Ids of earlier requests that this one replaces, such as 'f1'.",
                },
            },
            ["quote"],
        ),
    },
    {
        "name": "price_scenarios",
        "description": (
            "Price options for a dish: cost per portion, minimum price, and 2 or 3 prices with the 10% platform fee, "
            "what she receives and her profit, with the worked arithmetic to explain. When she names a price or asks 'e se eu cobrar "
            "20?', send it in prices: nothing is saved, and the answer already brings the cost and other prices to compare, so one "
            "call is enough. Never show more than three prices in a message. Use it after she accepts, or before that when she wants to see the prices to decide: "
            "then the dish must have nothing pending. Say every sentence in diga_sempre. Never calculate prices yourself."
        ),
        "parameters": _object(
            {
                "dish_id": {"type": "string"},
                "targets": {
                    "type": "array",
                    "items": {"type": "number"},
                    "description": "Optional 2 or 3 shares of ingredient cost in the price, between 0.15 and 0.60. Default 0.40, 0.33, 0.28.",
                },
                "prices": {
                    "type": "array",
                    "items": {"type": "number"},
                    "minItems": 1,
                    "maxItems": 3,
                    "description": "Prices she asked about, to simulate. Nothing is saved.",
                },
            },
            ["dish_id"],
        ),
    },
    {
        "name": "price_choose",
        "description": "Save the price she chose, from her latest message. A price below the minimum needs her explicit insistence.",
        "parameters": _object(
            {
                "dish_id": {"type": "string"},
                "price": {"type": "number"},
                "quote": QUOTE,
                "insists_below_minimum": {
                    "type": "boolean",
                    "description": "Only when your previous reply showed her the minimum price or the loss, and she still wants it.",
                },
            },
            ["dish_id", "price", "quote"],
        ),
    },
    {
        "name": "kitchen_costs",
        "description": (
            "What she pays for packaging, cooking gas and electricity, and her profit after them. It is a second calculation: "
            "ingredient cost and minimum price do not change. Offer it after the price is chosen, or when she asks about these "
            "costs. Two calls: the first saves nothing and returns `pergunte_assim`. Send that question as it is. After her yes, "
            "repeat the same call with confirmed true. Send only numbers she said: never guess. Gas and electricity come out as "
            "estimates: say so."
        ),
        "parameters": _object(
            {
                "prices": {
                    "type": "array",
                    "items": _object(
                        {
                            "kind": {"type": "string", "enum": ["embalagem", "gas", "energia"]},
                            "name": {
                                "type": "string",
                                "description": "Packaging only: what it is, e.g. 'marmita'. Keep the saved name.",
                            },
                            "price": {
                                "type": "number",
                                "description": "Of one pack, one cylinder or one bill, unless total is true. Leave piped gas out.",
                            },
                            "quantity": {
                                "type": "number",
                                "description": (
                                    "Units in one pack (omit when the price is of one unit); kg of the cylinder (omit for the usual "
                                    "13 kg); kWh on the bill (omit when price is already the price of one kWh)."
                                ),
                            },
                            "status": {
                                "type": "string",
                                "enum": ["to_buy", "bought", "had"],
                                "description": (
                                    "Packaging only, required the first time. bought: a purchase already paid with the money of the "
                                    "shopping; each one adds up. to_buy: she still has to buy it. had: she has it, and it takes no "
                                    "money of the shopping. Omit it when only the current price or the units changed."
                                ),
                            },
                            "packs": {
                                "type": "integer",
                                "minimum": 1,
                                "description": "How many packs she bought or will buy. Default 1.",
                            },
                            "total": {
                                "type": "boolean",
                                "description": "True when price is what all the packs cost together: 3 packs for 100 is price 100, packs 3.",
                            },
                        },
                        ["kind", "price"],
                    ),
                },
                "oven": {"type": "string", "enum": ["gas", "eletrico"], "description": "Her oven, when the recipe uses it."},
                "remove": {
                    "type": "array",
                    "description": "Saved names of packaging she no longer uses. What she already paid stays spent.",
                    "items": {"type": "string"},
                },
                "undo": {
                    "type": "array",
                    "description": (
                        "Ids of purchases that did not happen or were told wrong, such as 'c1'. To correct one, send its id here and "
                        "the right purchase in prices, in the same call."
                    ),
                    "items": {"type": "string"},
                },
                "confirmed": {
                    "type": "boolean",
                    "description": "True only after she said yes to the question of this same call.",
                },
                "use": _object(
                    {
                        "dish_id": {"type": "string"},
                        "burner_minutes": {
                            "type": "integer",
                            "minimum": 0,
                            "description": "For one batch, from the recipe: minutes of each lit burner added up. Two burners for 20 is 40.",
                        },
                        "oven_minutes": {
                            "type": "integer",
                            "minimum": 0,
                            "description": "Oven time of one batch, with preheating.",
                        },
                        "appliances": {
                            "type": "array",
                            "items": _object(
                                {"name": {"type": "string"}, "minutes": {"type": "integer", "minimum": 1}}, ["name", "minutes"]
                            ),
                            "description": "Electric appliances of the recipe and their minutes. Leave out what she does not plug in.",
                        },
                    },
                    ["dish_id", "burner_minutes"],
                ),
            },
            [],
        ),
    },
    {
        "name": "menu_summary",
        "description": "Accepted dishes with cost and price, dishes still in conversation, rejected dishes, the shopping list and the budget.",
        "parameters": _object({}, []),
    },
]
