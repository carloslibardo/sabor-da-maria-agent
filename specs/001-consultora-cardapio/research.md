# Research: Menu and Pricing Consultant for Dona Maria

Hermes facts come from the source and documentation at commit `e4daf7dec4451ed4ad8b5b507a1a413764a4c5f2`.

## R1. How to extend Hermes

- **Decision**: One Hermes plugin with tools and lifecycle hooks.
- **Why**: The gate and the evidence checks need to see her messages (`pre_llm_call`) and the pages the agent opened (`post_tool_call`).
  Only a plugin gets both, in the same process as the tools.
- **Rejected**: An MCP server sees tool arguments only, so it could not verify a quote. Scripts inside a skill need the terminal toolset,
  which breaks least privilege. Prompt rules alone are advice that a model under pressure can drop.

## R2. How to package it

- **Decision**: The repository root is a Hermes profile distribution.
- **Why**: `hermes profile install <repo>` copies persona, settings, skills, plugin and data in one command, into a profile isolated from
  any other Hermes use on the machine. Updates keep her memory.
- **Rejected**: A setup script that copies files into `~/.hermes` would mix with the evaluator's own agent.

## R3. Where truth lives

- **Decision**: Four tiers, each with one job.

| Tier | Holds | Written by |
|---|---|---|
| Plugin state (JSON) | kitchen facts, dishes, purchases, prices, real yields | tools, with her quote |
| Hermes `USER.md` / `MEMORY.md` | taste, way of speaking, soft preferences | the agent, freely |
| Hermes session search | what was said in past conversations | Hermes |
| Skills | how to run the consultation | changes wait for a person |

- **Why**: Hermes memory is small (2,200 and 1,375 characters), free text, and frozen at the start of a session. That suits preferences. It
  does not suit "has no oven" or "R$ 23,40 left", which must be exact, current and checkable.
- **Rejected**: An external memory provider adds an account, a key and a second place for facts, with no recall problem to solve at this
  size. A vector store for 37 items has the same problem.

## R4. Stock and budget

- **Decision**: Do not store counters. Replay the accepted dishes, in order, over the spreadsheet every time.
- **Why**: Withdrawing a dish, correcting a price or reporting a real yield is then correct by construction. There is no counter to drift.
- **Detail**: Stock is a list of lots with a unit cost. A purchased pack becomes a lot, so its leftover serves the next dish.

## R5. Cost and price rules

- **Decision**: The ingredient cost (CMV) uses the amount used times unit cost. The budget uses whole packs. Cost per portion is rounded up to
  the cent. Minimum price is cost ÷ 0.90, rounded up to the cent. Fee is 10% of the final price, rounded to the cent.
- **Why**: These are the challenge's formulas. Rounding the cost up means a displayed profit of zero is never a hidden loss.
- **Default scenarios**: ingredient cost at 40%, 33% and 28% of the price, rounded up to end in ",90". Secondary sources attribute a 25–40%
  range to Abrasel, and a Sebrae article suggests about 30%. No source was found for a delivery-specific range, so the agent presents them
  as options and not as a rule.

## R6. Proof of what she said

- **Decision**: Confirmations, acceptance and price choice carry a `quote` that must appear in a real message of hers. Acceptance and price
  need it in her latest message. Quotes under 8 characters ("sim") count only in the latest message.
- **Why**: This blocks the most likely failure, a model that fills in "yes" for her, and it also blocks a web page from confirming anything.
- **Limit**: It proves that she said the words, not that the model understood them. The scenarios and the judge cover that part.

## R7. Grounding recipes

- **Decision**: A web recipe is accepted only if `web_extract` returned that page in this profile. Each ingredient line is compared with the
  page text. A line or quantity that does not match stays, marked as not found on the page.
- **Why**: A made-up link or quantity becomes a wrong cost. Blocking every mismatch would be brittle, because pages vary in format.

## R8. Finding what a recipe needs

- **Decision**: The model lists equipment and techniques, and a keyword catalogue scans the preparation text as well. The result is the union.
- **Why**: If the model forgets the oven, the word "asse" still raises it. A false alarm costs one extra question. A miss costs her money.

## R9. Wrong amounts in replies

- **Decision**: After each reply, compare the amounts in reais with those seen in tool results, pages and her messages. For unknown amounts, add
  a short warning to the reply and tell the model to recalculate on the next turn.
- **Rejected**: Holding the reply until it is rewritten disables streaming for every turn, to fix a rare case. Silent logging hides the
  error from the person it affects.

## R10. Model

- **Decision**: `claude-opus-5-5` as the default, with `claude-sonnet-5-5` and `claude-haiku-5-5` measured on the same scenarios. The README
  reports quality and cost per conversation for each one that was run.
- **List prices per million tokens (input / output)**: Opus 5.5 US$ 4 / 20, Sonnet 5.5 US$ 2 / 10, Haiku 5.5 US$ 0.10 / 0.50.
- **Access**: An Anthropic API key. Anthropic limits subscription sign-in to its own applications, so the profile does not use it. A Max plan
  includes monthly API credits that can be linked to a Console organization.

## R11. Evaluation

- **Decision**: Three layers. Unit tests prove the rules. Contract and scripted tests prove the wiring on the real Hermes without a key. Live
  conversations with a simulated Dona Maria measure behaviour.
- **Graders**: Code reads the plugin state and the transcript for everything that has a right answer. A judge model answers yes/no
  questions about tone and teaching only. Its agreement with human labels is reported next to its scores.
- **Judge model**: `claude-sonnet-5-5`, different from the default agent model. It runs without a fallback model, because a silent change of
  judge would invalidate the calibration. A refused grading counts as ungraded.
- **Baseline**: The same scenarios on Hermes with the same persona and data but without the plugin. This shows what the plugin is worth.

## R12. Spreadsheet reader

- **Decision**: A small reader over `zipfile` and `xml.etree`.
- **Why**: `openpyxl` is not a Hermes dependency, and plugins do not install packages. Two flat tabs need under 70 lines.
