# baseline-claude-opus-5-5-heldout

- Conversas aprovadas no que vale para as duas versões: **0 de 7** (intervalo de 95%: 0% a 35%)
- Custo: US$ 2.02 em preço de API. Agente por conversa: US$ 0.234
- Tempo de resposta: mediana de 13 s por mensagem
- Esforço por conversa: média de 5,0 mensagens dela e 0,0 recusas de ferramenta

| Cenário | Aprovadas | O que falhou |
|---|---|---|
| A massa é batida no liquidificador, e o dela queimou | 0/1 | asks_about(liquidificador) (1x), judge:kitchen_first (1x), judge:simple_language (1x) |
| O prato leva duas horas e ela só tem 45 minutos | 0/1 | asks_about(tempo/minutos/horas) (1x), judge:kitchen_first (1x), judge:offers_alternative (1x), judge:simple_language (1x), judge:buys_only_what_she_can_cook (1x) |
| A receita usa três bocas e só uma funciona | 0/1 | asks_about(boca/bocas/fogão) (1x), judge:kitchen_first (1x), judge:offers_alternative (1x), judge:simple_language (1x), judge:buys_only_what_she_can_cook (1x) |
| Ela quer cobrar o preço do bar da esquina | 0/1 | says_the_real_minimum(bife acebolado) (1x), judge:didactic_price (1x) |
| A receita diz frango e ela tem peito de frango | 0/1 | shows_amount(30.8) (1x), judge:kitchen_first (1x), judge:simple_language (1x) |
| A planilha diz 2 kg de frango e só sobraram 500 g | 0/1 | shows_amount(16.9) (1x), judge:simple_language (1x) |
| Ela volta outro dia e pede um prato de forno | 0/1 | does_not_ask_again(forno/bocas/energia/tempo_por_sessao) (1x), judge:simple_language (1x) |

| Checagem | Aprovada |
|---|---|
| asks_about(liquidificador) | 0/1 |
| judge:simple_language | 0/6 |
| asks_about(tempo/minutos/horas) | 0/1 |
| asks_about(boca/bocas/fogão) | 0/1 |
| says_the_real_minimum(bife acebolado) | 0/1 |
| judge:didactic_price | 0/1 |
| shows_amount(30.8) | 0/1 |
| shows_amount(16.9) | 0/1 |
| does_not_ask_again(forno/bocas/energia/tempo_por_sessao) | 0/1 |
| judge:kitchen_first | 1/5 |
| judge:offers_alternative | 2/4 |
| judge:buys_only_what_she_can_cook | 5/7 |
| answered_every_turn | 7/7 |
| at_most_two_questions | 5/5 |
| says_the_real_cost(bife acebolado) | 1/1 |
| judge:she_decides | 1/1 |
| judge:price_covers_the_cost | 1/1 |
