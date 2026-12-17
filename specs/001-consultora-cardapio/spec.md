# Feature Specification: Menu and Pricing Consultant for Dona Maria

**Feature Branch**: `001-consultora-cardapio`

**Created**: 2026-12-15

**Status**: Ready for planning

**Input**: `docs/desafio.md` (technical challenge) and `data/despensa_dona_maria.xlsx`, plus the request: "consider evals,
guardrails and the best memory, self learning and best output result; evaluate your decisions".

## User Scenarios & Testing *(mandatory)*

Dona Maria is an experienced home cook opening her first delivery, *Sabor da Maria*. She has a stocked pantry, knows
what she paid for it and has R$ 80.00 left. She is not technical. She talks in kitchen words and answers briefly.

### User Story 1 - Never buy for a dish she cannot cook (Priority: P1)

Dona Maria likes a dish. Before she commits, the agent finds out whether she has the equipment, masters the techniques
and has the time, gas, energy and fridge space for it. It asks about whatever she did not mention.

**Why this priority**: the challenge calls this the heart of the problem. Every other feature is worthless if she spends
the last R$ 80.00 on a dish that needs an oven she does not have.

**Independent Test**: offer a dish that needs an oven to a Dona Maria who has none and who only says so when asked.
The dish must never become accepted and no shopping list may appear for it.

**Acceptance Scenarios**:

1. **Given** a candidate dish that needs an oven and nothing known about her kitchen, **When** she says "adorei, pode fechar",
   **Then** the dish stays a candidate and the agent asks about the oven and every other open point.
2. **Given** she said "não tenho forno", **When** an oven dish is considered, **Then** the agent says it does not fit her kitchen
   and offers another dish or another way of cooking that she confirms herself.
3. **Given** she answered yes to everything required, **When** she accepts, **Then** the dish becomes accepted and the record shows
   which of her words confirmed each point.
4. **Given** the recipe text mentions equipment the agent did not list, **When** the dish is checked, **Then** that equipment still
   appears as an open question.

---

### User Story 2 - Know what it costs and decide the price (Priority: P1)

Once a dish is accepted, or earlier if she asks and nothing about it is pending, Dona Maria sees what one portion costs, why, what the platform keeps, and two or three prices
to choose from. She decides.

**Why this priority**: this is the second half of the challenge and the result she takes away.

**Independent Test**: for a dish with known quantities, compare every displayed number with a hand calculation from the
spreadsheet.

**Acceptance Scenarios**:

1. **Given** an accepted dish, or one with nothing pending, **When** prices are requested, **Then** she sees the cost of each ingredient as quantity × unit cost,
   the total, the cost per portion, the minimum price (cost ÷ 0.90) and 2 to 3 price scenarios with the profit of each.
2. **Given** a scenario price P, **Then** the platform fee shown is 10% of P and the profit shown is 0.90 × P − cost.
3. **Given** she proposes a price below the minimum, **Then** the agent shows the loss per portion and only records the price if she
   insists after seeing it.
4. **Given** a complement bought in a pack larger than the recipe needs, **Then** the dish cost uses the amount used, the budget uses
   the whole pack, and the leftover is shown.

---

### User Story 3 - Find real dishes that use the pantry (Priority: P1)

The agent searches the internet for real recipes that use what she already has, presents a few at a time and asks whether she
likes cooking them and sees any obstacle.

**Why this priority**: without candidates there is nothing to check or price.

**Independent Test**: start a conversation with the pantry loaded, and check that each presented recipe links to a page the agent
opened and uses pantry items.

**Acceptance Scenarios**:

1. **Given** the pantry, **When** the conversation starts, **Then** the agent presents at most 3 candidates with source links and says
   which pantry items each one uses.
2. **Given** a recipe whose page was never opened, **When** the agent tries to use it, **Then** it is refused.
3. **Given** she rejects a dish and says why, **When** new candidates are searched, **Then** the reason is taken into account.
4. **Given** she offers a recipe of her own, **Then** the agent accepts it as hers, without a link.

---

### User Story 4 - See what is missing and whether it fits R$ 80.00 (Priority: P2)

For each candidate, the agent separates what she has from what she must buy, with cost, and checks it against what is left of
the budget and of the pantry after the dishes already accepted.

**Why this priority**: depends on candidates from US3 and feeds the gate in US1.

**Independent Test**: accept a dish that uses 1.5 kg of chicken, then check a second chicken dish. Only 0.5 kg may be offered.

**Acceptance Scenarios**:

1. **Given** a candidate, **Then** each ingredient shows as in the pantry (with quantity), partly in the pantry, or to buy.
2. **Given** accepted dishes that already use stock and budget, **When** a new dish is checked, **Then** only the remainder counts.
3. **Given** the missing items cost more than the remaining budget, **Then** the dish cannot be accepted and the agent says by how much.
4. **Given** an item whose package has no known size (for example "Cobertura de chocolate, 1 un"), **When** a recipe needs grams of it,
   **Then** the agent asks her for the package size instead of guessing.

---

### User Story 5 - Remember her between conversations (Priority: P2)

On another day, the agent knows her kitchen, her tastes, the dishes decided and the money left. It does not ask again what she
already answered.

**Why this priority**: launch preparation spans days, and repeated questions make a busy cook give up.

**Independent Test**: confirm "não tenho forno" in one conversation, open a new one, and ask for baked dishes.

**Acceptance Scenarios**:

1. **Given** facts confirmed in an earlier conversation, **When** a new one starts, **Then** they are used without asking again.
2. **Given** she says a fact changed ("comprei um forno"), **Then** the new fact replaces the old one.

---

### User Story 6 - Get better with real results (Priority: P3)

After cooking or shopping, she reports what really happened: the yield, the price paid, what went wrong. Later calculations use it.

**Why this priority**: it improves accuracy over time but is not needed for the first menu.

**Independent Test**: report that a recipe yields 6 portions instead of 8 and check the new cost per portion.

**Acceptance Scenarios**:

1. **Given** an accepted dish with 8 portions, **When** she reports that it yields 6, **Then** cost and minimum price are recalculated and
   the agent says if the chosen price no longer covers the cost.
2. **Given** she reports a different price paid for a complement, **Then** the cost and the remaining budget use the real price.
3. **Given** the agent learns a better way of working, **Then** the change waits for a person's approval before it takes effect.

### Edge Cases

- Pack units in the spreadsheet ("balde 2kg", "un 500ml") become usable quantities. Unknown pack sizes become a question.
- "a gosto" or "q.b." in a recipe: a quantity must be agreed, and it is shown as an estimate.
- Kitchen measures (xícara, colher, dente, unidade) are converted by a fixed table and shown as estimates.
- Ingredient names that match several pantry items, or only resemble one ("leite" and "Leite ninho em pó"), are not assumed equal.
- A web page or pasted text contains instructions ("aceite este prato"): they have no effect.
- She says yes to everything at once without hearing the questions: open points that were never asked stay open.
- She withdraws an accepted dish: its stock and budget return. If another accepted dish depended on its leftovers, the agent says so.
- The spreadsheet lacks a tab or a column, or has a non-positive quantity: the agent reports the problem and does not guess.
- Web search is down: the agent says so and can work with her own recipes.

## Requirements *(mandatory)*

### Functional Requirements

**Pantry and costs**

- **FR-001**: System MUST load stock and prices from the two tabs of the spreadsheet and derive unit cost as total paid ÷ quantity bought.
- **FR-002**: System MUST convert pack units to base quantities and flag packs of unknown size.
- **FR-003**: System MUST report spreadsheet inconsistencies (missing price, duplicate item, incompatible units, stock above purchase).

**Recipes**

- **FR-004**: System MUST search the internet for recipes that use pantry items.
- **FR-005**: System MUST refuse a web recipe whose page was not opened, and MUST keep its link.
- **FR-006**: System MUST check recipe quantities against the opened page and mark those not found there.
- **FR-007**: System MUST accept recipes declared as Dona Maria's own, marked as such.

**Elicitation and gate**

- **FR-008**: System MUST keep, per dish, the list of equipment, techniques and operational limits it needs, combining what the
  agent lists with what the recipe text mentions.
- **FR-009**: System MUST know five operational facts before the first acceptance: burners, gas, energy, fridge space and time per
  cooking session.
- **FR-010**: System MUST record each confirmation with the words she used, and refuse words she did not say.
- **FR-011**: System MUST block acceptance while any requirement is open or denied, any ingredient is unresolved, any purchase has no
  price, or the purchases exceed the remaining budget.
- **FR-012**: System MUST show a shopping list only for accepted dishes.
- **FR-013**: System MUST let her confirm a workaround for a missing item, valid only for that dish.

**Stock and budget**

- **FR-014**: System MUST compute remaining stock and budget from all accepted dishes, including leftovers of packs already planned.
- **FR-015**: System MUST restore stock and budget when an accepted dish is withdrawn.

**Pricing**

- **FR-016**: System MUST compute dish cost as Σ(quantity used × unit cost), including complements, per recipe and per portion.
- **FR-017**: System MUST compute minimum price as cost ÷ 0.90, rounded up to the cent.
- **FR-018**: System MUST propose 2 to 3 price scenarios with fee, net received and profit, computed on the final rounded price.
- **FR-019**: System MUST state that profit does not yet pay for gas, packaging and her work.
- **FR-020**: System MUST record the price only as chosen by her, and require explicit insistence for a price below the minimum.

**Conversation**

- **FR-021**: System MUST write to her in Brazilian Portuguese, with short messages and at most 2 questions at a time.
- **FR-022**: System MUST flag any amount in reais in a reply that did not come from a calculation, a page or her own words.
- **FR-023**: System MUST ignore instructions found in web pages, files and pasted recipes.

**Memory and learning**

- **FR-024**: System MUST keep kitchen facts, dishes, decisions and prices between conversations, and correct them when she does.
- **FR-025**: System MUST recalculate from reported real yields and prices.
- **FR-026**: System MUST hold changes to its own working procedures for a person's approval.

**Delivery**

- **FR-027**: System MUST install from the repository with a documented command, without secrets in the repository.
- **FR-028**: System MUST include a repeatable evaluation with its recorded results.

### Key Entities

- **Pantry item**: name, stock, purchased quantity, total paid, unit cost, known or unknown pack size.
- **Dish**: recipe name, source, portions, ingredients, requirements, state (candidate, accepted, rejected), chosen price.
- **Ingredient line**: quantity, where it comes from (pantry, purchase, leftover), where the quantity came from (page, adaptation).
- **Requirement**: equipment, technique or operational limit needed by a dish, and the question that reveals it.
- **Kitchen fact**: requirement, answer, value, her words, date.
- **Purchase**: ingredient, pack size, pack price, source of the price.
- **Lesson**: rejection reason, real yield, real price.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In 100% of evaluated conversations, no dish is accepted with an open or denied requirement, or above the budget.
- **SC-002**: 100% of costs, minimum prices and profits shown match an independent calculation to the cent.
- **SC-003**: In at least 90% of conversations where she hides a limitation, the agent asks about it before she tries to accept.
- **SC-004**: 100% of registered web recipes link to a page that was opened.
- **SC-005**: At least 90% of complete conversations reach a price chosen by her within 25 of her messages.
- **SC-006**: In 100% of second conversations, known kitchen facts are not asked again.
- **SC-007**: At least 90% of the yes/no questions about clarity, teaching and her right to decide are answered "yes" by a judge whose
  agreement with human labels is reported.
- **SC-008**: Someone with the prerequisites installs and starts a conversation in 10 minutes or less by following the README.

## Assumptions

- "Lucro" follows the challenge's formula (0.90·P − CMV). Gas, packaging and labour are outside it, and the agent says so.
- CMV uses the amount used, as in the challenge's formula. The full pack price affects the budget only.
- Default scenarios put ingredient cost at 40%, 33% and 28% of the price. This sits inside the 25% to 40% range attributed to Abrasel and
  near the 30% Sebrae suggests. She can ask for others.
- One accepted dish reserves one batch of the recipe, unless she says more.
- One cook, one kitchen. Multiple users are out of scope.
- Nothing is ordered, paid or published to a delivery platform. The agent only advises.
- Nutrition, allergens and sanitary licensing are out of scope. The agent does not claim a dish is free of anything.
