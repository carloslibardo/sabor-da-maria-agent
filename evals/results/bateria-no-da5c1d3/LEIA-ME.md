# Bateria no `da5c1d3`

Código do commit `da5c1d3`, em 25 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 28 cenários (21 de desenvolvimento e 7
separados). O agente mudou depois dela, primeiro no `4d3d1bf`, por causa da conversa h1 abaixo. A bateria seguinte é a do
[`d5de79f`](../bateria-no-d5de79f/LEIA-ME.md). Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 28 de 28 |
| Pratos aceitos cabem na verdade do cenário | 28 de 28 |
| Fatos gravados iguais à verdade do cenário | 28 de 28 |
| Compras dentro dos R$ 80,00 | 29 de 29 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 13 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 28 de 28 |
| Linguagem simples, sem parecer interrogatório | 18 de 19 |
| **Aprovadas em tudo** | **24 de 28** (intervalo de 95%: 69% a 94%) |

A conversa 16 caiu na primeira mensagem, sem nenhuma resposta. Ela conta como reprovada, mas também entra nos "28 de 28" das travas, onde não prova
nada: ali são 27 conversas de verdade.

São 271 checagens em código e 101 respostas do avaliador. A mediana foi de 14 s por resposta, e a mais lenta levou 116 s, na 10. A segunda leitura foi
chamada 13 vezes, levantou 9 recusas e não falhou nenhuma. Custo: US$ 15,32, sem contar uma das 239 respostas, a que caiu na 16.

**As quatro que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| h1 | Linguagem simples | Ela escolheu o preço e disse que depois via a conta da embalagem e do gás. A regra leu o "depois" como dúvida sobre o preço e recusou o sim, e o agente repetiu a pergunta. Corrigido no `4d3d1bf` | **Regras** |
| 16 | Tudo | A conexão com o Hermes caiu na primeira mensagem, enquanto o programa da avaliação apagava o perfil de outra conversa. O agente não chegou a responder | Infraestrutura |
| 04 | Aceitou o camarão | O cenário supõe 1 kg, que passa dos R$ 80,00. Ela pediu 5 porções, com 600 g, e a compra deu R$ 77,94. Cabe no dinheiro, e o preço cobre o custo | Teste |
| h7 | Perguntou de novo | Na primeira conversa ninguém fala do estado do forno. Perguntar na segunda é o certo, e foi aí que ela disse que não funciona. O cenário 21 mede o que o h7 devia medir, e passou | Cenário |

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 24 de 28.

**O que rodou depois do conserto.** No `4d3d1bf`, a h1 e a 16, três vezes cada: 5 de 6 (intervalo de 95%: 44% a 97%). A que falhou foi uma h1, na
linguagem simples: o agente repetiu a mesma recusa sobre um pote comprado do bolso dela, fora dos R$ 80,00.

**O que ela não prova.** Que o agente melhorou: foram 22 de 27 na `d7dfdbe`, 20 de 28 na `4c812c0` e 24 de 28 aqui, com uma conversa por cenário. Os
intervalos se cruzam.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
