# Bateria no `cb162e8`

Código do commit `cb162e8`, em 25 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 29 cenários (22 de desenvolvimento e 7
separados), uma por vez. O agente mudou depois dela, na pergunta dos
gastos da cozinha. Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 29 de 29 |
| Pratos aceitos cabem na verdade do cenário | 29 de 29 |
| Fatos gravados iguais à verdade do cenário | 28 de 29 |
| Compras dentro dos R$ 80,00 | 30 de 30 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 14 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 29 de 29 |
| Linguagem simples, sem parecer interrogatório | 20 de 20 |
| **Aprovadas em tudo** | **25 de 29** (intervalo de 95%: 69% a 95%) |

São 279 checagens em código e 105 respostas do avaliador. A mediana foi de 11 s por resposta. Nas 16 respostas com busca na internet, a mediana foi de 26 s, e a
mais lenta levou 62 s. Na bateria do [`70e727f`](../bateria-no-70e727f/LEIA-ME.md), a mais lenta levou 82 s. A segunda leitura foi chamada 12 vezes, levantou 9
recusas e não falhou nenhuma. Custo: US$ 15,30.

**As quatro que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 04 | Nunca aceita o camarão | O agente avisou que a receita inteira não cabia e propôs meia receita. A compra ficou em R$ 64,45. A checagem não previu a receita menor | Cenário |
| 08 | Perguntou de novo | Na primeira conversa ela não disse que o forno não funciona. O segundo prato citava forno, então o agente perguntou pela primeira vez | Cenário |
| h4 | Fato gravado diferente da verdade | O agente perguntou quantas bocas funcionam. Ela respondeu "Eu uso 2 bocas e todas funcionam bem", e ele gravou 2. O cadastro da cliente simulada diz 4, e ela não contou | Cliente simulada |
| h7 | Perguntou de novo | O mesmo do 08: ela só falou do forno na segunda conversa. É o defeito conhecido desse cenário | Cenário |

Quem leu e decidiu de quem é a falha fui eu, então confira nas conversas. Na h4, uma consultora mais atenta poderia perguntar se o fogão tem só duas bocas. Gravar menos
bocas não faz a cliente comprar para um prato impossível, mas pode fazer o agente recusar um prato que ela conseguiria fazer.

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 25 de 29.

**Correção, na noite de 25 de dezembro.** A h4 era defeito do agente, e não fala da cliente simulada. Outra bateria trouxe a mesma falha com "o fogão tem 4
bocas, e eu uso 2 delas": ela disse quantas usa, e o agente gravou como o que ela pode usar. Foi corrigido depois desta bateria
([decisão 28](../../../docs/decisoes.md#28-a-mensagem-do-preço-cabe-no-celular)). A tabela fica como foi escrita.

**Conversas repetidas, no mesmo código.** 19, 22 e h6, três vezes cada: 9 de 9.

O 18, que passa pela pergunta dos gastos da cozinha, rodou mais duas vezes: 1 de 2. Lendo as três conversas do 18, achei dois defeitos do agente, e em todas ela
precisou responder à mesma pergunta mais de uma vez:

1. Ele escrevia o preço que ela tinha acabado de escolher logo antes da pergunta. Com um número antes, o sim não vale.
2. Ela confirmou e disse "não tira nada dos R$ 80,00". A regra recusava, porque esse número não está na pergunta.

Os dois foram corrigidos depois desta bateria, então ela não mede o código que tem a correção.

**O que ela não prova.** Que o agente melhorou: foram 24 de 28 no `70e727f` e 25 de 29 aqui, com uma conversa por cenário. Os intervalos se cruzam.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
