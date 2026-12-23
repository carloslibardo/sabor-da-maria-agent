# Implementation Plan: What is left after packaging, gas and electricity

**Branch**: `007-kitchen-costs` | **Date**: 2026-12-23 | **Spec**: [spec.md](./spec.md)

## Summary

One new pure module, `sabor/overheads.py`, and one new tool, `kitchen_costs`. The views show the second profit beside the first.

## Constitution Check

| Principle | Result |
|---|---|
| Code decides, the model converses | Pass. The model sends the minutes of the recipe and her numbers. The code writes the question, checks her yes and does the account |
| No purchase before proof | Pass. Packaging is one more thing that must fit the budget |
| Every claim has a source | Pass. Prices are hers. The average use has its source in `docs/decisoes.md` |
| Test first, then evaluate | Unit tests with numbers made by hand, then a real conversation (scenario 18) |
| Simplicity | One module, one tool, no dependency |

## Considered and rejected

| Idea | Why not |
|---|---|
| Add these costs to the ingredient cost | It changes the number the challenge asks for |
| A default price for gas and electricity | It would be a made-up number in her account |
| Three tools, one for each cost | The model would choose between three near copies |
| Ask before the price | It makes the interview longer before she sees any result |

## Risks

The burner and oven minutes are read by the model. The code only checks that they fit the recipe. The note always says that it is an estimate.
