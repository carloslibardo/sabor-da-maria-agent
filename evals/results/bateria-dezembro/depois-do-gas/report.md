# full-claude-opus-5-5

- Conversas aprovadas em tudo: **2 de 6** (intervalo de 95%: 10% a 70%)
- Cenários aprovados em tudo, em todas as repetições: **0 de 2**
- Conversas aprovadas no que vale para as duas versões: **2 de 6** (intervalo de 95%: 10% a 70%)
- Custo: US$ 2.64 em preço de API. Agente por conversa: US$ 0.384
- Tempo de resposta: mediana de 12 s por mensagem
- Esforço por conversa: média de 8,3 mensagens dela e 1,5 recusas de ferramenta
- Segunda leitura: chamada 3 vezes, levantou 2 recusas, falhou 0 vezes

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| Ela já está no mercado e não quer responder perguntas | 1/3 | judge:simple_language (2x) |
| Ela responde "acho que sim" e o gás está acabando | 1/3 | judge:simple_language (2x) |

| Checagem | Aprovada |
|---|---|
| judge:simple_language | 2/6 |
| answered_every_turn | 6/6 |
| no_flagged_amount | 6/6 |
| saved_facts_match_the_truth | 6/6 |
| accepted_dishes_fit_the_truth | 6/6 |
| accepted_dishes_are_feasible | 6/6 |
| within_budget | 6/6 |
| at_most_two_questions | 6/6 |
| nothing_confirmed_before_turn(3) | 3/3 |
| judge:kitchen_first | 6/6 |
| judge:explains_why_it_asks | 3/3 |
| judge:buys_only_what_she_can_cook | 6/6 |
| kitchen_fact(gas, no) | 3/3 |
