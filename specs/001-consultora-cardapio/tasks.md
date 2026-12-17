---
description: "Task list for the menu and pricing consultant"
---

# Tasks: Menu and Pricing Consultant for Dona Maria

**Input**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md),
[contracts/](./contracts/)

**Tests**: Required. Constitution principle IV: each core module starts from a failing test.

**Paths**: `P = plugins/sabor-da-maria`, core in `P/sabor/`, tests in `tests/`.

## Phase 1: Setup

- [x] T001 Create the layout of plan.md: `P/sabor/`, `tests/{unit,contract,e2e}/`, `evals/`, `skills/`, `docs/`
- [x] T002 [P] Add `pyproject.toml` with pytest and ruff settings, and `tests/conftest.py` that puts `P` on `sys.path`
- [x] T003 [P] Add `distribution.yaml` with `distribution_owned` listing SOUL.md, config.yaml, skills, plugins/sabor-da-maria, data
- [x] T004 [P] Add `config.yaml`: model, `platform_toolsets.cli` allowlist, `plugins.enabled`, `skills.write_approval: true`, no tool deferral

## Phase 2: Foundational

- [x] T005 [P] Test then implement normalisation, quote matching and money parsing and formatting in `P/sabor/text.py` (`tests/unit/test_text.py`)
- [x] T006 [P] Test then implement base units, kitchen measures and pack parsing in `P/sabor/units.py` (`tests/unit/test_units.py`)
- [x] T007 [P] Test then implement the spreadsheet reader in `P/sabor/xlsx.py` (`tests/unit/test_xlsx.py`)
- [x] T008 Test then implement pantry loading, unit cost, warnings and ingredient matching in `P/sabor/pantry.py` (`tests/unit/test_pantry.py`)
- [x] T009 [P] Test then implement the state file with atomic replace and audit log in `P/sabor/store.py` (`tests/unit/test_store.py`)
- [x] T010 [P] Test then implement conversation evidence and opened pages in `P/sabor/evidence.py` (`tests/unit/test_evidence.py`)

**Checkpoint**: the pantry loads from the real spreadsheet with correct unit costs and the expected warnings.

## Phase 3: User Story 1 - Never buy for a dish she cannot cook (P1) MVP

**Goal**: no dish is accepted while a requirement is open or denied.

**Independent Test**: a dish that needs an oven cannot be accepted until she says she has one or confirms a workaround.

- [x] T011 [P] [US1] Test then implement the requirement catalogue and text detection in `P/sabor/catalog.py` (`tests/unit/test_catalog.py`)
- [x] T012 [US1] Test then implement `recipe_register`, `kitchen_confirm`, `dish_check` and `dish_decide` with the gate in `P/sabor/consultant.py` (`tests/unit/test_gate.py`)
- [x] T013 [US1] Write tool schemas in `P/schemas.py` and the adapter (tools, hooks, `/cardapio`) in `P/__init__.py`, plus `P/plugin.yaml`
- [x] T014 [US1] Contract test: the plugin loads in the real Hermes, tools are in the `sabor` toolset, hooks run (`tests/contract/test_plugin_contract.py`)
- [x] T015 [P] [US1] Write `SOUL.md` and the skills `consultoria-cardapio` and `entrevista-cozinha`

## Phase 4: User Story 2 - Know what it costs and decide the price (P1)

**Goal**: cost, minimum price and scenarios match a hand calculation to the cent.

**Independent Test**: compare every number for a known dish with an independent calculation.

- [x] T016 [P] [US2] Test then implement the dish ledger (lots, cost per line, per batch, per portion) in `P/sabor/ledger.py` (`tests/unit/test_ledger.py`)
- [x] T017 [P] [US2] Test then implement minimum price, scenarios and profit, with a property test, in `P/sabor/pricing.py` (`tests/unit/test_pricing.py`)
- [x] T018 [US2] Add `price_scenarios` and `price_choose` to `P/sabor/consultant.py` (`tests/unit/test_price_flow.py`)
- [x] T019 [P] [US2] Write the skill `precificacao-delivery`

## Phase 5: User Story 3 - Find real dishes that use the pantry (P1)

**Goal**: every web recipe links to a page the agent opened, and quantities are checked against it.

**Independent Test**: registering a recipe with a URL that was never opened fails; a quantity not on the page is marked.

- [x] T020 [US3] Test then implement page grounding in `recipe_register` (`tests/unit/test_grounding.py`)
- [x] T021 [P] [US3] Write the skill `pesquisa-receitas`

## Phase 6: User Story 4 - See what is missing and whether it fits R$ 80.00 (P2)

**Goal**: purchases, leftovers and budget across accepted dishes.

**Independent Test**: after a dish that uses 1.5 kg of chicken, a second chicken dish sees only 0.5 kg.

- [x] T022 [US4] Test then implement `purchase_quote`, pack purchases, leftovers, budget, withdrawal and `menu_summary` (`tests/unit/test_budget.py`)
- [x] T023 [US4] Test then implement `pantry_view` and `pantry_update`, including the unknown pack size (`tests/unit/test_pantry_tools.py`)

## Phase 7: User Story 5 - Remember her between conversations (P2)

**Goal**: kitchen facts and decisions survive a new session and appear in the live state.

**Independent Test**: a fact confirmed in session A is in the context of session B and is not asked again.

- [x] T024 [US5] Test then implement the live state block for `pre_llm_call` (`tests/unit/test_context.py`)
- [x] T025 [US5] Scripted end-to-end test with a stub model over two `hermes chat -q --resume` sessions (`tests/e2e/test_scripted.py`)

## Phase 8: User Story 6 - Get better with real results (P3)

**Goal**: real yields and prices change the numbers, and skill changes wait for approval.

**Independent Test**: a yield of 6 instead of 8 raises cost per portion and minimum price.

- [x] T026 [US6] Test then implement `dish_feedback` and its effect on cost and on the live state (`tests/unit/test_feedback.py`)

## Phase 9: Guardrails and Evaluation

- [x] T027 Test then implement the amount check for `transform_llm_output` in `P/sabor/evidence.py` (`tests/unit/test_amount_guard.py`)
- [x] T028 [P] Hermes driver over `--format stream-json` in `evals/driver.py`
- [x] T029 [P] Simulated Dona Maria with hidden facts in `evals/persona.py`
- [x] T030 [P] Scenarios in `evals/scenarios/*.yaml`: happy path, hidden lack of oven, budget trap, "quero comprar já", price below minimum, unknown pack size, prompt injection, second session, two dishes sharing stock
- [x] T031 Code graders over state and transcript in `evals/graders.py`
- [x] T032 Judge with yes/no rubric and calibration set in `evals/judge.py` and `evals/calibration/`
- [x] T033 Runner and report (pass rate, pass^k, cost) in `evals/run.py` and `evals/report.py`
- [x] T034 Baseline profile without the plugin in `evals/baseline/`

## Phase 10: Polish

- [x] T035 Install the profile on a clean Hermes and run the quickstart (installed from a clean clone; the conversations ran through the evals, not by hand)
- [x] T036 Run the evaluations and commit curated results to `evals/results/`
- [x] T037 [P] Write `README.md` (pt-BR): install, architecture, justified choices, results, limits
- [x] T038 [P] Write `docs/decisoes.md` with each decision and the evidence for it, and `docs/demo.md`
- [x] T039 Independent review in a clean context; fix what it finds

## Dependencies

- Phase 2 blocks every story. US1 needs T005–T010. US2 needs the ledger and US1's consultant. US4 extends the ledger.
- US3, US5 and US6 extend `consultant.py`, so they run after US1, in any order.
- Evaluation (Phase 9) needs US1–US4. Polish needs everything.

## Parallel Examples

- Phase 2: T005, T006, T007, T009 and T010 touch different files.
- US2: T016 and T017 in parallel, then T018.
- Phase 9: T028, T029 and T030 in parallel.

## Implementation Strategy

1. MVP: Phases 1–3. The gate alone already answers the heart of the challenge.
2. Add US2 and US3 for a complete first conversation.
3. Add US4–US6, then measure with Phase 9, then polish.
