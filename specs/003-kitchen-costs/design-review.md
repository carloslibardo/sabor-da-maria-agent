# Design review: she confirms the numbers, the code does not read them

Three review rounds found bugs in the same two places: the money of the packaging, and the rules that read her sentences. The first version of this
page kept both and added a confirmation question as the way out of a refusal. Its review showed that the question has to be the main path. With it
there, most of the rest has no use.

## The flow

1. The agent collects the prices in free conversation and calls `kitchen_costs` with the numbers.
2. The code saves nothing. It returns the question, already written, with one line for each thing that would change:

   > Anotei assim:
   > - marmita: pacote com 50 por R$ 20,00. Você comprou 2 com o dinheiro das compras: R$ 40,00
   > - gás: botijão de 13 kg por R$ 120,00
   > - do dinheiro das compras, R$ 44,50 de R$ 80,00 já têm destino
   >
   > Está certo?

3. She answers. The agent repeats the same call with `confirmed: true`.
4. The code writes the question again from the current state. It saves only if the agent's message ends with that whole question, with no other
   question and no other number, and if everything she wrote since then is a yes that changes nothing. "Sim, mas vem 50" saves nothing.

One question confirms everything in the call. It costs one more turn, only for this second calculation, which is optional.

## Rules

- **The code never infers what a sentence did to the money.** Each change is an explicit argument, and she reads it before it is saved.
- **`bought` adds a purchase. `to_buy` sets the plan. `had` clears the plan and touches no purchase.** Buying takes its packs off the plan, and
  `undo` gives them back. Another size ends the plan of the old one.
- **A purchase changes only by its id**, in `undo`. A correction is `undo` plus the right purchase, in one call and one question.
- **A purchase she already made is saved above R$ 80,00 too**, with a warning. Only a call with `to_buy` is refused for
  the budget. A new price of a pack she already planned is a fact: it is saved, and the warning says that it no longer fits.
- **The number of packs is an argument** (`packs`), and it is in the question with the total. It may come from an account ("100 marmitas, 50 in
  each pack"), so it is not refused when she did not say it. When she told only the total, `total` says that the price is of all the packs.
- **A price or a quantity nobody said is refused.** She must have said the number, or the total of the packs. This stops a guess from being
  suggested to her. It does not read what the number was about: the question does that.
- **A plain yes saves at once. A yes with something more goes to the reader** (`verifier.costs`), and only its clear yes saves. In real
  conversations she confirms, repeats the prices and asks for the result in one message, and a rule of only "sim" asked her up to five times.
- **The code stops a new number before the reader**: a number that is not in the question is a change. Without a reader, or when it fails,
  she is asked again.
- **The rules do not try to read the rest of her answer.** Two versions did, with words and then with whole clauses. The reviews found changes of plan
  that both accepted, and real conversations found ordinary answers that both refused.
- **One yes confirms one call once.** The key is the position of her answer in the session and the question, not her words. Ids are never used again.
- **Each effect has its own line**: a plan that ends, a packaging that leaves, two packagings in each portion, and the money before and after.
- **A line that takes something out says that it did not happen, or that she no longer uses it.** "Sai do orçamento" also reads as "paid from the
  budget", and both the reader and she could take it that way.
- **One answer goes to the reader once.** Calling again until it agrees would turn a doubt into a yes. A call that failed may be tried again.
- **The profit of the whole batch comes from the tool.** In a real conversation the agent multiplied it by itself, and the amount had no source.
- **Every packaging line says what happens to the money**, also when nothing happens.
- **This yes is no answer for another tool.** The question names gas and prices, so `kitchen_confirm`, `price_choose` and `dish_decide` refuse it.
  What she says beside that yes counts only for what it says by itself: "o gás está cheio" proves the gas, and "pode fazer a conta" proves nothing.
  What the agent wrote before the question may name another dish, and still stops a price or an acceptance for the wrong one.
  The code knows its question by the lines of money, not by the opening: the agent may write "Anotei assim" in a summary of its own.
- **More portions than packs reserve one more pack.** It is a calculated value, shown in the shopping list, and never saved as her plan. Packs of
  any size count. After `had` she has enough at home, so only a pack she plans is still to buy.
- **What is still to buy is written once for each packaging, at the end**, from the state before the call to the state after it.
- **The oven is a line of the question. The minutes of use come from the recipe** and need no yes.
- **State saved by earlier commits of this branch does not have to open.** It was never released.
- **Every purchase is listed with its id** in the result, in the context of a new conversation and in `menu_summary`.

## Deleted

`said_costs.py`, whole: which cost each number belongs to, piped gas, several packs, two answers, removal, the oven. `same_thing` too: with two
packagings in use, the question says that both go in each portion.

## What counts as a defect

| Result | Severity |
|---|---|
| Money or a price saved without a yes to a question that showed it | major |
| What was saved is not what the question said | major |
| A purchase lost, or counted twice, without a line that says so | major |
| The question leaves out an effect on the money, or its arithmetic is wrong | major |
| The numbers of the challenge calculation change | major |
| An answer with a change or a doubt taken as a yes | major when it touches the budget, medium when not |
| An ordinary yes refused (the list `YES` of the tests) | medium |
| A number she did say is refused as not hers | medium |
| The question cannot be confirmed after a change of bold, bullets or line breaks only | medium |
| A refusal gives a reason that is not true | medium |
| A wrong oven or gas size saved without a line that shows it | medium |
| An unusual yes refused, and asking again works | minor |

## Accepted limit

She can say yes without reading. The question is short, and each number is on its own line. The same is true of any receipt.
