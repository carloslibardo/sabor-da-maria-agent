---
description: "Task list for aligning the consultant with verified Hermes practices"
---

# Tasks: Align the consultant with verified Hermes practices

**Input**: [plan.md](./plan.md), [spec.md](./spec.md)

**Tests**: Required. Each behaviour change starts from a failing test. `P = plugins/sabor-da-maria`.

## Phase 1: User Story 1 - Her question is never an answer (P1)

- [x] T001 [US1] Failing tests for questions and for answers that end in a question mark, in `tests/unit/test_proof.py`
- [x] T002 [US1] Add `_only_asks` in `P/sabor/proof.py` and use it in `_affirmed` and `works_for_her`

## Phase 2: User Story 2 - Refusals and lessons survive (P2)

- [x] T003 [US2] Failing tests for thirty open dishes and for the real time, in `tests/unit/test_context.py`
- [x] T004 [US2] Reorder the rows and add the real time in `P/sabor/views.py`

## Phase 3: User Story 3 - Only its own procedures, in character (P2)

- [x] T005 [P] [US3] Failing tests for the profile files in `tests/unit/test_profile.py`
- [x] T006 [US3] `.no-bundled-skills`, `distribution.yaml`, `config.yaml` and the four `skills/*/SKILL.md`
- [x] T007 [US3] Install in a clean profile and list the procedures

## Phase 4: User Story 4 - Install and documents (P2)

- [x] T008 [US4] `hermes_requires`, `scripts/contract.sh` and the README install steps
- [x] T009 [US4] Correct the outdated lines in README and `docs/`
- [x] T010 [US4] Record the verdict per decision in `docs/boas-praticas.md`

## Phase 5: Verification

- [x] T011 Unit, `ruff`, contract and e2e
- [x] T012 Real conversations on the subscription, and their result in `docs/avaliacao.md`

## Dependencies

T001 before T002, T003 before T004, T005 before T006 and T007. Phases 1 to 4 are independent. Phase 5 comes last.
