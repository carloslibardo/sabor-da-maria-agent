# Contract: Plugin Tools

Toolset: `sabor`. Every tool returns a JSON string with `ok`. On failure: `{"ok": false, "erro": "<what happened>", "como_resolver": "<next step>"}`.
Amounts are returned formatted in pt-BR ("R$ 12,90"). The model copies them and does not recalculate.

`quote` is always her literal words. See [research R6](../research.md).

| Tool | Input | Result |
|---|---|---|
| `pantry_view` | `search?` | items with remaining stock and unit cost, sheet warnings, budget left |
| `pantry_update` | `item`, `stock_quantity?`, `pack_quantity?`, `unit`, `quote` | corrected item |
| `recipe_register` | `name`, `portions`, `minutes`, `burners`, `ingredients[]`, `steps`, `equipment[]`, `techniques[]`, `source_url?`, `own_recipe_quote?`, `batches?`, `dish_id?` | dish id, matches, requirements found, lines not found on the page, readiness |
| `kitchen_confirm` | `facts[]: {fact, status, value?, quote}`, `workaround?: {dish_id, fact, note, quote}` | saved facts, what is still open per candidate dish |
| `purchase_quote` | `items[]: {ingredient, pack_quantity, pack_unit, price, source, quote?, url?}` | saved offers, updated purchase totals |
| `dish_check` | `dish_id` | plan (has / must buy / cost), CMV per batch and portion, budget after it, blockers with the question to ask |
| `dish_decide` | `dish_id`, `decision` (`accept`, `reject`, `withdraw`, `reopen`), `quote`, `reason?` | new state, or the blockers |
| `dish_feedback` | `dish_id`, `portions?`, `minutes?`, `note?`, `quote` | recalculated cost, old and new minimum price |
| `price_scenarios` | `dish_id`, `targets?` (2–3 values between 0.15 and 0.60) | CMV, minimum price, scenarios with fee, net, profit, and the worked formula |
| `price_choose` | `dish_id`, `price`, `quote`, `insists_below_minimum?` | saved price with fee, net and profit |
| `menu_summary` | none | dishes by state, shopping list of accepted dishes, budget, prices, alerts |

## Ingredient item

`{name, quantity?, unit?, source_text?, pantry_item?, to_taste?, estimated?}`

- `pantry_item` must be an exact pantry name. It is how the model resolves an ambiguous match, and it is reported as a substitution when the
  names differ.
- `to_taste` is valid without a quantity only for water, salt, pepper and herbs. It is listed as outside the cost.

## Rules enforced here and nowhere else

1. `dish_decide(accept)` fails while `dish_check` has any blocker.
2. `price_scenarios` and `price_choose` fail for a dish that is not accepted.
3. `price_choose` below the minimum fails unless `insists_below_minimum` is true, and then it records the loss per portion.
4. `recipe_register` with `source_url` fails if the page was not opened.
5. Any write with a quote that is not in her messages fails.
6. `menu_summary` is the only tool that returns a shopping list to act on, and only for accepted dishes.

## Slash command

`/cardapio` prints the same content as `menu_summary`, without calling the model.
