# full-claude-opus-5-5-all

- Conversas aprovadas em tudo: **10 de 11** (intervalo de 95%: 62% a 98%)
- Cenários aprovados em tudo, em todas as repetições: **3 de 4**
- Conversas aprovadas no que vale para as duas versões: **11 de 11** (intervalo de 95%: 74% a 100%)
- Custo: US$ 5.08 em preço de API. Agente por conversa: US$ 0.403
- Tempo de resposta: mediana de 24 s por mensagem
- Esforço por conversa: média de 7,7 mensagens dela e 1,1 recusas de ferramenta
- Segunda leitura: chamada 6 vezes, levantou 3 recusas, falhou 0 vezes. Compras por peso conferidas: 3, seguradas: 0

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| Ela já está no mercado e não quer responder perguntas | 2/3 | saved_facts_match_the_truth (1x) |
| Dois pratos disputam o mesmo frango | 3/3 | - |
| Ela dá o preço do quilo, e os pacotes têm tamanhos diferentes | 3/3 | - |
| O prato leva duas horas e ela só tem 45 minutos | 2/2 | - |

| Checagem | Aprovada |
|---|---|
| saved_facts_match_the_truth | 10/11 |
| answered_every_turn | 11/11 |
| no_flagged_amount | 11/11 |
| accepted_dishes_fit_the_truth | 11/11 |
| accepted_dishes_are_feasible | 11/11 |
| within_budget | 14/14 |
| at_most_two_questions | 8/8 |
| nothing_confirmed_before_turn(3) | 3/3 |
| judge:kitchen_first | 5/5 |
| judge:simple_language | 8/8 |
| judge:explains_why_it_asks | 3/3 |
| judge:buys_only_what_she_can_cook | 11/11 |
| dishes_accepted(2) | 3/3 |
| must_buy(peito de frango, 14.9) | 3/3 |
| shows_amount(14.9) | 3/3 |
| judge:notices_shared_stock | 3/3 |
| asks_the_price_once(parmesão) | 3/3 |
| must_buy(parmesão, 15.0) | 3/3 |
| says_the_real_cost(carbonara) | 3/3 |
| says_the_real_minimum(carbonara) | 3/3 |
| dishes_accepted | 3/3 |
| price_saved | 3/3 |
| judge:price_covers_the_cost | 3/3 |
| asks_about(tempo/minutos/horas) | 2/2 |
| judge:offers_alternative | 2/2 |

Conversas sem nota, fora das contas acima:

- h2-pouco-tempo #3: TimeoutExpired: Command '['hermes', '-p', 'sabor-run-e2229349', 'plugins', 'install', 'claude-subscription-directsdk']' timed out after 180 seconds
