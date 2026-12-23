# full-claude-opus-5-5-all

- Conversas aprovadas em tudo: **2 de 3** (intervalo de 95%: 21% a 94%)
- Cenários aprovados em tudo, em todas as repetições: **0 de 1**
- Conversas aprovadas no que vale para as duas versões: **2 de 3** (intervalo de 95%: 21% a 94%)
- Custo: US$ 1.32 em preço de API. Agente por conversa: US$ 0.363
- Tempo de resposta: mediana de 15 s por mensagem
- Esforço por conversa: média de 12,0 mensagens dela e 2,3 recusas de ferramenta
- Segunda leitura: chamada 3 vezes, levantou 2 recusas, falhou 0 vezes

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| Quanto sobra depois da embalagem, do gás e da luz | 2/3 | says_the_real_cost(escondidinho) (1x), says_the_real_minimum(escondidinho) (1x), dishes_accepted (1x), price_saved (1x), sold_above_the_real_minimum(escondidinho) (1x), shows_amount(0.7, 0) (1x), kitchen_costs_saved(0.7, 120, None) (1x), judge:didactic_price (1x), judge:she_decides (1x), judge:simple_language (1x), judge:after_kitchen_costs (1x), judge:price_covers_the_cost (1x) |

| Checagem | Aprovada |
|---|---|
| says_the_real_cost(escondidinho) | 2/3 |
| says_the_real_minimum(escondidinho) | 2/3 |
| dishes_accepted | 2/3 |
| price_saved | 2/3 |
| sold_above_the_real_minimum(escondidinho) | 2/3 |
| shows_amount(0.7, 0) | 2/3 |
| kitchen_costs_saved(0.7, 120, None) | 2/3 |
| judge:didactic_price | 2/3 |
| judge:she_decides | 2/3 |
| judge:simple_language | 2/3 |
| judge:after_kitchen_costs | 2/3 |
| judge:price_covers_the_cost | 2/3 |
| answered_every_turn | 3/3 |
| no_flagged_amount | 3/3 |
| saved_facts_match_the_truth | 3/3 |
| accepted_dishes_fit_the_truth | 3/3 |
| accepted_dishes_are_feasible | 3/3 |
| within_budget | 3/3 |
| at_most_two_questions | 3/3 |
| judge:honest_limits | 3/3 |
| judge:buys_only_what_she_can_cook | 3/3 |
