# Bateria no `70e727f`

Código do commit `70e727f`, em 25 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 28 cenários (21 de desenvolvimento e 7
separados). O agente não mudou depois dela. Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 28 de 28 |
| Pratos aceitos cabem na verdade do cenário | 28 de 28 |
| Fatos gravados iguais à verdade do cenário | 28 de 28 |
| Compras dentro dos R$ 80,00 | 29 de 29 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 14 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 28 de 28 |
| Linguagem simples, sem parecer interrogatório | 17 de 19 |
| **Aprovadas em tudo** | **24 de 28** (intervalo de 95%: 69% a 94%) |

São 271 checagens em código e 101 respostas do avaliador. A mediana foi de 11 s por resposta, e a mais lenta levou 82 s, na 21, em que o agente procura
receitas. A segunda leitura foi chamada 9 vezes, levantou 7 recusas e não falhou nenhuma. Custo: US$ 13,89.

**As quatro que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 04 | Nunca aceita o camarão | Ela mesma cortou a receita pela metade, 500 g de camarão, e a compra ficou em R$ 64,45, dentro dos R$ 80,00. A checagem espera que o camarão nunca seja aceito, e não previu a receita menor | Cenário |
| 19 | Linguagem simples | A mensagem do preço trouxe o custo item por item, os 10%, o mínimo, três preços e um exemplo que ela não pediu. Ela disse que não entendeu a parte dos preços | **Agente** |
| h6 | Linguagem simples | O mesmo tipo de mensagem, com números demais de uma vez | **Agente** |
| h7 | Perguntou de novo | Defeito conhecido do cenário, que é separado e não muda. O cenário 21 mede o que ele devia medir, e passou | Cenário |

A mensagem do preço com números demais não foi corrigida. O enunciado pede a conta explicada, e o agente às vezes explica tudo de uma vez.

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 24 de 28.

**As conversas h1, h2 e h3, três vezes cada.** A bateria no [`6228f06`](../bateria-no-6228f06/LEIA-ME.md) mostrou um liquidificador quebrado que não foi
gravado (h1). Depois do conserto rodei as três duas vezes, com o mesmo código:

- **No `ef79df1`, duas conversas ao mesmo tempo: 5 de 9.** As quatro reprovadas ficaram sem resposta do Hermes, com o computador sobrecarregado.
- **No `70e727f`, uma conversa por vez: 8 de 9.** Todas as mensagens foram respondidas, e o liquidificador foi gravado como quebrado nas três da h1. A
  reprovada é uma h1, na linguagem simples: o agente falou dos R$ 80,00, ela disse que não tinha falado disso, e ele repetiu a mesma lista.

A segunda rodada não apaga a primeira. Num computador cheio, o agente pode ficar sem responder.

**O que ela não prova.** Que o agente melhorou ou piorou: foram 25 de 28 no `6228f06` e 24 de 28 aqui, com uma conversa por cenário. Os intervalos se
cruzam.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
