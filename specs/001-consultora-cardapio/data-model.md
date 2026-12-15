# Data Model: Menu and Pricing Consultant for Dona Maria

Money is `Decimal` in reais. Quantities are `Decimal` in a base unit: `g`, `ml` or `un`. In JSON both are strings.

## PantryItem (from the spreadsheet, read-only)

| Field | Meaning |
|---|---|
| `name`, `key` | name as written, and its normalised form |
| `stock`, `bought` | quantities in the base unit |
| `unit` | `g`, `ml` or `un` |
| `paid`, `unit_cost` | total paid, and `paid ÷ bought` |
| `pack_unknown` | true when the sheet says only "un" for something that is not counted by unit |

Rules: both tabs are joined by `key`. A missing price, a duplicate, incompatible units, or stock above purchase produces a warning.

## State (`state.json`)

| Field | Type |
|---|---|
| `version` | `1` |
| `kitchen` | map of fact key → KitchenFact |
| `dishes` | map of dish id → Dish |
| `offers` | map of ingredient key → Offer |
| `pantry_updates` | map of item key → correction of stock or pack size, with quote |

### KitchenFact

`key`, `kind` (`equipment`, `technique`, `operational`), `label`, `status` (`yes`, `no`), `value` (burners or minutes), `quote`, `at`.

The five operational keys are `bocas`, `gas`, `energia`, `espaco_geladeira` and `tempo_por_sessao`. `bocas` and `tempo_por_sessao` need a
`value`.

### Dish

| Field | Meaning |
|---|---|
| `id` | short slug, unique |
| `name`, `portions`, `batches` | one batch makes `portions` |
| `source` | `{type: web, url}` or `{type: maria, quote}` |
| `ingredients` | list of Ingredient |
| `requirements` | list of `{key, kind, label, origin}`; origin is `declared` or `detected` |
| `burners`, `minutes` | what the recipe needs |
| `workarounds` | map of requirement key → `{note, quote}`, valid for this dish only |
| `status` | see below |
| `decision` | quote and reason of the last decision |
| `price` | `{value, quote, below_minimum}` |
| `feedback` | `{portions, minutes, note, quote}` after she cooked it |

### Ingredient

`name`, `key` (pantry key or own normalised name), `quantity`, `unit` (as in the recipe), `base_quantity`, `base_unit`, `estimated`,
`source_text`, `on_page`, `to_taste`, `substitution`, `problem` (`unit`, `pack_size` or empty), `candidates`.

### Offer

`key`, `name`, `pack_quantity`, `unit`, `price`, `source` (`maria`, `web` or `estimate`), `quote` or `url`.

## Dish states

```text
candidate ──accept (gate passes)──▶ accepted ──withdraw──▶ candidate
    │                                   │
    └──reject──▶ rejected ──reopen──▶ candidate
```

Registering a dish again with the same id replaces the recipe and returns it to `candidate`.

## Derived values (never stored)

- **Stock and budget**: replay of accepted dishes, in order of acceptance, over the spreadsheet lots.
- **DishPlan**: one line per ingredient with the amount from the pantry, the amount to buy, packs, purchase total and cost.
- **Readiness**: list of blockers. Empty means the dish can be accepted.

| Blocker | Cause |
|---|---|
| `requirement_open` | nobody asked her, or she did not answer |
| `requirement_denied` | she said no, and there is no workaround for this dish |
| `burners`, `time` | the recipe needs more than she has |
| `ingredient_unresolved` | unit or pack size cannot be converted |
| `price_missing` | something to buy has no price |
| `price_estimated` | the price is a guess that she has not confirmed |
| `over_budget` | purchases of accepted dishes plus this one exceed R$ 80.00 |

## Evidence (per conversation, in memory)

Her messages, the latest message, and the amounts in reais seen so far. It is rebuilt from the conversation history at each turn.

## Opened pages (`pages.json`)

Map of canonical URL → `{title, text, at}`. Keeps the last 40 pages.
