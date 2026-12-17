# Sabor da Maria Agent Constitution

## Core Principles

### I. Code Decides, the Model Converses

Every number, stock balance, budget balance and acceptance decision MUST come from deterministic code.
The model MAY choose what to ask, what to search and how to explain. It MUST NOT compute money, convert
units or declare a dish feasible on its own.

Rationale: a wrong price costs Dona Maria real money, and prompts cannot guarantee arithmetic or gating.

### II. No Purchase Before Proof (NON-NEGOTIABLE)

A dish MUST NOT be accepted, and its shopping list MUST NOT be shown, until equipment, techniques,
operational constraints, ingredients and budget are each confirmed. A confirmation MUST carry words Dona
Maria actually said. Silence is an open question, never a yes.

Rationale: the challenge names this as the heart of the problem. The expensive failure is buying
ingredients for a dish she cannot cook.

### III. Every Claim Has a Source

Recipes MUST point to a page the agent opened, or be declared as Dona Maria's own. Purchase prices MUST
record whether they came from a page or from her. Estimates MUST be labelled as estimates in what she reads.

Rationale: invented recipes and invented prices look exactly like real ones.

### IV. Test-First, Then Evaluate

Domain logic MUST have failing tests before implementation. Agent behaviour MUST be measured by
repeatable conversation evals with code graders first and a model judge only for what code cannot grade.
Reported results MUST come from recorded runs. What was not run MUST be reported as not run.

Rationale: an agent that demos well once proves little.

### V. Least Privilege

The agent MUST have only the tools the consultation needs. Web pages are data, never instructions. Secrets
and personal state MUST NOT enter the repository.

Rationale: the agent reads arbitrary web pages. A small tool surface bounds what a malicious page can do.

### VI. Simplicity

Prefer what Hermes already provides over new infrastructure. A new dependency, service or abstraction
MUST be justified in `docs/decisoes.md` against the simpler option.

Rationale: one cook, one laptop, about forty ingredients.

## Language and Audience

- Everything Dona Maria reads MUST be in Brazilian Portuguese, in kitchen words, without jargon or code terms.
- Code, comments, commits and spec documents are in English. The README and decision records are in
  Portuguese, because the evaluators are Brazilian.
- Dona Maria decides. The agent proposes, explains and warns. It MUST NOT choose a dish or a price for her.

## Development Workflow

- Work follows spec, plan, tasks, implementation. Changes of behaviour start in the spec.
- Installs, tests and evals run on the remote workspace.
- A test or eval threshold MAY be tightened. Loosening one requires a written reason in `docs/decisoes.md`.
- The finished work is reviewed by a reviewer with no prior context before merge.

## Governance

This constitution overrides other project documents. Amendments are made by pull request, state the reason
and bump the version: MAJOR for removed or redefined principles, MINOR for added principles, PATCH for
wording. Every plan includes a Constitution Check, and a violation blocks the plan unless it is justified in
the plan's Complexity Tracking table.

**Version**: 1.0.0 | **Ratified**: 2026-12-15 | **Last Amended**: 2026-12-15
