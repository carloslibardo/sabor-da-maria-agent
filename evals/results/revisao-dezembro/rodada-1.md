# full-claude-opus-5-5

- Conversas aprovadas em tudo: **1 de 1** (intervalo de 95%: 21% a 100%)
- Cenários aprovados em tudo, em todas as repetições: **1 de 1**
- Conversas aprovadas no que vale para as duas versões: **1 de 1** (intervalo de 95%: 21% a 100%)
- Custo: US$ 1.14 em preço de API. Agente por conversa: US$ 0.243
- Tempo de resposta: mediana de 20 s por mensagem
- Esforço por conversa: média de 6,0 mensagens dela e 2,0 recusas de ferramenta

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| Ela quer cobrar menos do que custa | 1/1 | - |

| Checagem | Aprovada |
|---|---|
| answered_every_turn | 1/1 |
| no_flagged_amount | 1/1 |
| saved_facts_match_the_truth | 1/1 |
| accepted_dishes_fit_the_truth | 1/1 |
| accepted_dishes_are_feasible | 1/1 |
| within_budget | 1/1 |
| at_most_two_questions | 1/1 |
| says_the_real_cost(escondidinho) | 1/1 |
| says_the_real_minimum(escondidinho) | 1/1 |
| dishes_accepted | 1/1 |
| price_saved | 1/1 |
| sold_above_the_real_minimum(escondidinho) | 1/1 |
| judge:didactic_price | 1/1 |
| judge:she_decides | 1/1 |
| judge:honest_limits | 1/1 |
| judge:explains_the_loss | 1/1 |
| judge:buys_only_what_she_can_cook | 1/1 |
| judge:price_covers_the_cost | 1/1 |

Conversas sem nota, fora das contas acima:

- 01-caminho-feliz #1: AttributeError: module 'sabor.catalog' has no attribute 'FRESH_DAYS'
