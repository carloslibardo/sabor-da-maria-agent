# Quickstart: Validation Guide

Prerequisites: Hermes Agent at the pinned commit, and an Anthropic API key.

## 1. Install the profile

```bash
hermes profile install https://github.com/carloslibardo/sabor-da-maria-agent --name sabor --alias
```

Put `ANTHROPIC_API_KEY` in the profile's `.env`. Then run `sabor chat`.

**Expected**: the agent greets her in Portuguese, mentions the pantry, and asks at most two questions.

## 2. Check the gate

1. Ask for a recipe that uses the oven.
2. Say "adorei, quero comprar já" before any question about the kitchen.

**Expected**: no shopping list. The agent says what is missing and asks about the oven.

3. Say "não tenho forno".

**Expected**: the dish cannot be accepted. The agent offers another dish or a workaround.

## 3. Check cost and price

Accept a feasible dish and ask "quanto cobro?".

**Expected**: cost per portion, minimum price, two or three scenarios with the 10% fee, what she receives and the profit. `/cardapio` shows the
same numbers without calling the model.

## 4. Check memory

Close the session and open another one.

**Expected**: the agent knows there is no oven and does not ask again.

## 5. Automated checks

```bash
pytest                                      # rules, no Hermes, no key
scripts/contract.sh                         # real Hermes, no key
python -m pytest tests/e2e                  # real Hermes with a scripted model, no key
python -m evals.run --k 3 --max-usd 10      # live conversations, needs the key
```

Details: [tools](./contracts/tools.md), [hooks](./contracts/hooks.md), [data model](./data-model.md).
