# Implementation Plan: Align the consultant with verified Hermes practices

**Branch**: `002-hermes-practices` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

Two independent reviews compared each decision with the Hermes source, its docs and the community guides. The architecture stays. What changes is
one proof rule, the order of the turn summary, and the Hermes defaults that the profile did not set.

## Technical Context

**Language/Version**: Python 3.11+, standard library only in the core
**Primary Dependencies**: Hermes Agent `e4daf7d` (v1.0.4 + 1,156 commits)
**Testing**: pytest (unit, contract, e2e) and real conversations with `evals.run`
**Constraints**: no gate, judge, label or frozen scenario is loosened; models run on the Claude subscription

## Constitution Check

| Principle | Result |
|---|---|
| Code decides, the model converses | Pass. The question rule is code |
| No purchase before proof | Pass. The change only refuses more |
| Every claim has a source | Pass. Each change cites the Hermes file it depends on |
| Test first, then evaluate | Pass. Failing test before each code change, real conversations after |
| Least privilege | Improves. 41 unrelated procedures and one unattended writer leave |
| Simplicity | Pass. No new module, no new dependency |

## Design

| Req. | Change | Evidence |
|---|---|---|
| FR-001 to FR-004 | `proof.py`: one helper, `_only_asks`, used by `_affirmed` and `works_for_her`. In a question, a claim counts when it carries "sim" or when a tag or another question follows it | Running the current code: "Tenho que ter forno?" is accepted |
| FR-005, FR-006 | `views.context`: open dishes go last; the real time joins the lessons | `views.py` cuts the text at 2,440 characters, and the lessons were last |
| FR-007 | `.no-bundled-skills` at the root, listed in `distribution_owned` | `tools/skills_sync.py:403`; `hermes -p sabor skills list` shows 42 bundled |
| FR-008 | Four descriptions of at most 60 characters, starting with "Use" | `agent/skill_utils.py:807` |
| FR-009 | `memory.nudge_interval: 0` | `agent/turn_context.py:874`; default 10 in `config_defaults.py:1265` |
| FR-010 | `display.memory_notifications: off`, and `tool_progress: off` for Telegram and WhatsApp | `gateway/display_config.py`, `gateway/run_turn_runner.py:678` |
| FR-011 | `hermes_requires: ">=1.0.4"`, README installs the tested commit, `contract.sh` looks where the installer puts Hermes | `profile_distribution.py:200` |

## Considered and rejected

| Idea | Why not |
|---|---|
| Several agents (researcher, pricer, interviewer) | One person, one conversation, one state. The evidence would be split between agents |
| `memory.write_approval: true` | She is the user, so she would get the approval prompts |
| Vector store or external memory provider | 37 ingredients and a few dishes give nothing to search |
| `/learn`, bundles, `references/` files | The four procedures have 370 to 680 words. There is nothing to split |
| Raise `index_desc_limit` instead of shortening | It costs tokens on every call to keep a longer text |
| Mark web pages as untrusted in the plugin | Hermes already does it (`agent/tool_dispatch_helpers.py:473`) |
| Cheaper model by default | Sonnet was measured once per scenario. It needs three runs before a change |
| Split `proof.py` | Moves code without changing a result, on delivery day |

## Risks

The prompt changes, so the December numbers describe the version before this one. Real conversations run again on the scenarios that these changes
touch, and the documents say which version each number belongs to.
