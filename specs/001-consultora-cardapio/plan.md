# Implementation Plan: Menu and Pricing Consultant for Dona Maria

**Branch**: `001-consultora-cardapio` | **Date**: 2026-12-15 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-consultora-cardapio/spec.md`

## Summary

Dona Maria talks to a Hermes Agent profile. The model runs the conversation and reads recipes. A single Hermes plugin owns every fact that
must not be wrong: stock, unit cost, budget, kitchen facts, the acceptance gate and the price formula. The model can ask the plugin for a
result, but it cannot skip the gate, because acceptance is a tool call that the plugin refuses while anything is open.

The repository root is itself a Hermes *profile distribution*, so `hermes profile install` gives an evaluator the persona, the settings, the
skills, the plugin and the spreadsheet in one step.

## Technical Context

**Language/Version**: Python 3.11+ (the version Hermes Agent runs on)

**Primary Dependencies**: Hermes Agent, pinned to commit `e4daf7dec4451ed4ad8b5b507a1a413764a4c5f2`. The plugin uses the standard library
only. The evaluation harness adds `anthropic` and `pyyaml`.

**Storage**: One JSON state file with atomic replace, plus an append-only JSONL audit log, under the profile folder

**Testing**: pytest for the core, contract tests against the real Hermes, a scripted end-to-end conversation with a stub model, and live
evaluations with a simulated Dona Maria

**Target Platform**: Linux or macOS terminal. Any Hermes gateway channel works with the same profile

**Project Type**: Agent profile (persona, skills, plugin) with an evaluation harness

**Performance Goals**: Tool calls under 100 ms without network. A conversation costs under US$ 2 with the default model

**Constraints**: No secrets in the repository. No shell, file, browser or code tools for the agent. All money in `Decimal`

**Scale/Scope**: One cook, one kitchen, 37 pantry items, tens of dishes

## Constitution Check

*Checked before research and again after the design.*

| Principle | How the design meets it | Status |
|---|---|---|
| I. Code Decides, the Model Converses | Stock, cost, budget, gate and price live in `plugins/sabor-da-maria/sabor/`. Tools return finished, formatted numbers | Pass |
| II. No Purchase Before Proof | `dish_decide` refuses to accept while the readiness report has a blocker. The shopping list reads accepted dishes only | Pass |
| III. Every Claim Has a Source | Web recipes need a page opened in this profile. Confirmations need her literal words. Amounts in replies are checked against known amounts | Pass |
| IV. Test-First, Then Evaluate | Each core module starts from a failing test. Live behaviour has scenarios, code graders and a calibrated judge | Pass |
| V. Least Privilege | Toolset allowlist: web, skills, memory, session search and the plugin. Skill edits wait for approval | Pass |
| VI. Simplicity | One plugin, one state file, no database, no external memory service, no server | Pass |

Post-design check: no violations, so Complexity Tracking stays empty.

## Project Structure

### Documentation (this feature)

```text
specs/001-consultora-cardapio/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   ├── tools.md
│   └── hooks.md
├── checklists/requirements.md
└── tasks.md
```

### Source Code (repository root)

```text
distribution.yaml            # Hermes profile distribution manifest
SOUL.md                      # persona and non-negotiable rules (pt-BR)
config.yaml                  # model, toolset allowlist, plugin, approvals
data/despensa_dona_maria.xlsx
skills/
├── consultoria-cardapio/    # main flow, from first message to price
├── pesquisa-receitas/       # how to search, read and register a recipe
├── entrevista-cozinha/      # how to ask about the kitchen without an interrogation
└── precificacao-delivery/   # how to explain cost, fee and profit
plugins/sabor-da-maria/
├── plugin.yaml
├── __init__.py              # Hermes adapter: tools, hooks, slash command
├── schemas.py               # tool schemas
└── sabor/                   # pure core, no Hermes import
    ├── text.py              # normalisation, quotes, money parsing and formatting
    ├── units.py             # base units, kitchen measures, pack sizes
    ├── xlsx.py              # minimal spreadsheet reader
    ├── pantry.py            # pantry, unit cost, ingredient matching
    ├── catalog.py           # equipment, techniques and operational facts
    ├── ledger.py            # stock lots, purchases, budget, dish cost
    ├── pricing.py           # minimum price, scenarios, profit
    ├── store.py             # state file and audit log
    ├── evidence.py          # her words, opened pages, known amounts
    └── consultant.py        # use cases behind the tools
tests/
├── unit/                    # core
├── contract/                # plugin on the real Hermes
└── e2e/                     # scripted conversation with a stub model
evals/
├── scenarios/               # personas with hidden facts
├── calibration/             # labelled transcripts for the judge
├── results/                 # curated, committed results
└── *.py                     # driver, persona, graders, judge, report
docs/
├── desafio.md               # challenge text
├── decisoes.md              # decision records with evidence (pt-BR)
└── demo.md                  # video script and transcript
README.md                    # pt-BR
```

**Structure Decision**: A single project whose root is the installable profile. The core is a plain package inside the plugin, so it is
tested without Hermes and shipped without a build step.

## Complexity Tracking

No violations.
