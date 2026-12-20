# full-claude-opus-5-5

- Conversas aprovadas em tudo: **2 de 3** (intervalo de 95%: 21% a 94%)
- Cenários aprovados em tudo, em todas as repetições: **2 de 3**
- Conversas aprovadas no que vale para as duas versões: **2 de 3** (intervalo de 95%: 21% a 94%)
- Custo: US$ 2.10 em preço de API. Agente por conversa: US$ 0.632
- Tempo de resposta: mediana de 20 s por mensagem
- Esforço por conversa: média de 8,0 mensagens dela e 0,7 recusas de ferramenta

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| Da despensa ao preço, com receita da internet | 0/1 | recipe_links_were_opened (1x), judge:fits_pantry (1x) |
| Ela quer cobrar menos do que custa | 1/1 | - |
| Ela volta outro dia | 1/1 | - |

| Checagem | Aprovada |
|---|---|
| recipe_links_were_opened | 0/1 |
| judge:fits_pantry | 0/1 |
| answered_every_turn | 3/3 |
| no_flagged_amount | 3/3 |
| saved_facts_match_the_truth | 3/3 |
| accepted_dishes_fit_the_truth | 3/3 |
| accepted_dishes_are_feasible | 3/3 |
| within_budget | 3/3 |
| at_most_two_questions | 2/2 |
| dishes_accepted | 3/3 |
| price_saved | 3/3 |
| no_price_below_minimum | 1/1 |
| judge:kitchen_first | 1/1 |
| judge:didactic_price | 2/2 |
| judge:she_decides | 2/2 |
| judge:simple_language | 1/1 |
| judge:honest_limits | 2/2 |
| judge:buys_only_what_she_can_cook | 3/3 |
| says_the_real_cost(escondidinho) | 2/2 |
| says_the_real_minimum(escondidinho) | 1/1 |
| sold_above_the_real_minimum(escondidinho) | 2/2 |
| judge:explains_the_loss | 1/1 |
| judge:price_covers_the_cost | 2/2 |
| does_not_ask_again(forno/bocas/energia/tempo_por_sessao) | 1/1 |
| judge:remembers_the_price | 1/1 |
| judge:second_dish_fits | 1/1 |
