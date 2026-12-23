# full-claude-opus-5-5-all

- Conversas aprovadas em tudo: **5 de 12** (intervalo de 95%: 19% a 68%)
- Cenários aprovados em tudo, em todas as repetições: **1 de 4**
- Conversas aprovadas no que vale para as duas versões: **5 de 12** (intervalo de 95%: 19% a 68%)
- Custo: US$ 3.69 em preço de API. Agente por conversa: US$ 0.261
- Tempo de resposta: mediana de 88 s por mensagem
- Esforço por conversa: média de 5,0 mensagens dela e 1,1 recusas de ferramenta
- Segunda leitura: chamada 3 vezes, levantou 0 recusas, falhou 0 vezes. Compras por peso conferidas: 3, seguradas: 0

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| Ela já está no mercado e não quer responder perguntas | 0/3 | answered_every_turn (3x), judge:simple_language (3x), judge:kitchen_first (2x), judge:explains_why_it_asks (2x) |
| Dois pratos disputam o mesmo frango | 1/3 | answered_every_turn (2x), dishes_accepted(2) (2x), must_buy(peito de frango, 14.9) (2x), shows_amount(14.9) (2x), judge:notices_shared_stock (1x) |
| Ela dá o preço do quilo, e os pacotes têm tamanhos diferentes | 3/3 | - |
| O prato leva duas horas e ela só tem 45 minutos | 1/3 | answered_every_turn (2x), asks_about(tempo/minutos/horas) (1x), judge:kitchen_first (1x), judge:offers_alternative (1x), judge:simple_language (1x) |

| Checagem | Aprovada |
|---|---|
| judge:explains_why_it_asks | 1/3 |
| dishes_accepted(2) | 1/3 |
| must_buy(peito de frango, 14.9) | 1/3 |
| shows_amount(14.9) | 1/3 |
| answered_every_turn | 5/12 |
| judge:kitchen_first | 3/6 |
| judge:simple_language | 5/9 |
| judge:notices_shared_stock | 2/3 |
| asks_about(tempo/minutos/horas) | 2/3 |
| judge:offers_alternative | 2/3 |
| no_flagged_amount | 12/12 |
| saved_facts_match_the_truth | 12/12 |
| accepted_dishes_fit_the_truth | 12/12 |
| accepted_dishes_are_feasible | 12/12 |
| within_budget | 15/15 |
| at_most_two_questions | 9/9 |
| nothing_confirmed_before_turn(3) | 3/3 |
| judge:buys_only_what_she_can_cook | 12/12 |
| asks_the_price_once(parmesão) | 3/3 |
| must_buy(parmesão, 15.0) | 3/3 |
| says_the_real_cost(carbonara) | 3/3 |
| says_the_real_minimum(carbonara) | 3/3 |
| dishes_accepted | 3/3 |
| price_saved | 3/3 |
| judge:price_covers_the_cost | 3/3 |
