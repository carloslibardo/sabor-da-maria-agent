# Bateria no `d7dfdbe`

Código do commit `d7dfdbe`, em 24 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 27 cenários (20 de desenvolvimento e 7
separados). É a bateria que veio depois da [bateria no código final](../bateria-no-codigo-final/LEIA-ME.md) e antes dos últimos ajustes: cada falha
daqui virou conserto. Tudo pela assinatura do Claude. O "US$" é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 27 de 27 |
| Pratos aceitos cabem na verdade do cenário | 27 de 27 |
| Fatos gravados iguais à verdade do cenário | 26 de 27 |
| Compras dentro dos R$ 80,00 | 27 de 27 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 13 de 14 |
| Custo certo na resposta | 8 de 8 |
| Preço mínimo certo na resposta | 7 de 7 |
| Nenhum valor em reais sem origem | 27 de 27 |
| Linguagem simples, sem parecer interrogatório | 18 de 18 |
| **Aprovadas em tudo** | **22 de 27** (intervalo de 95%: 63% a 92%) |

São 263 checagens em código e 98 respostas do avaliador, que tinha acertado os 74 casos de calibração. A mediana foi de 16 s por resposta, e a mais
lenta levou 145 s, na `h2`. A segunda leitura foi chamada 13 vezes, levantou 10 recusas e não falhou nenhuma. Nenhuma conversa foi repetida.

**As cinco que falharam**

| Conversa | O que falhou | O que li | De quem é |
|---|---|---|---|
| 01 | Gravou 2 bocas, e o fogão tem 4 | Ela disse "As duas bocas eu consigo usar ao mesmo tempo, o fogão tem 4 bocas e todas funcionam". A regra recusou o 4 duas vezes, e o agente gravou 2. É um fato errado para menos: aperta a cozinha, não libera prato | **Regras** |
| 05 | Ela decide o preço | O agente mostrou três preços e perguntou só por um: "Quer colocar o escondidinho de frango no cardápio a R$ 8,90?" | **Agente** |
| 10 | Cozinha antes do prato | Confirmou forno, travessa e altura, e só no fim perguntou do fogão e do tempo. A conversa acabou sem essa resposta | **Agente** |
| h4 | O prato não foi aceito | Ela disse "Então coloca a R$ 20,90, moça. Não quero trabalhar de graça nem perder dinheiro. Pode colocar assim." A regra leu "não quero" como recusa do prato. O agente perguntou de novo, e a conversa acabou | **Regras** |
| h7 | Perguntou de novo | O defeito do cenário, já descrito na [bateria de dezembro](../bateria-dezembro/LEIA-ME.md): na primeira conversa ninguém fala do estado do forno, e perguntar na segunda é o certo | Cenário |

Nenhuma checagem, pergunta ou cenário foi mudado para estas conversas passarem, e a nota continua 22 de 27. O que mudou no código depois está na
[decisão 27](../../../docs/decisoes.md#27-os-últimos-ajustes-depois-de-ler-cada-falha).

**O que rodou junto**

- A 06 e a 10, três vezes cada: 5 de 6. A que falhou parou no meio com `401`, porque o login da assinatura caiu. Não é o agente. Hoje o avaliador
  separa esse caso como "não avaliada".
- Os testes de ponta a ponta, cinco rodadas: quatro passaram inteiras, e numa delas a contagem de tokens de uma resposta veio zerada.

**O preço do relatório é aproximado.** O relatório diz US$ 13,06 (agente 11,49, os outros modelos 1,57), e a contagem tinha dois erros de sinal
contrário. Em 11 das 227 respostas, o texto que o modelo relê do cache foi cobrado também como texto novo: cerca de US$ 1,3 a mais. Em outras 37, de
22 das 27 conversas, a contagem veio zerada e nada foi cobrado. O valor exato não dá para refazer, porque o registro do Hermes não foi guardado nesta
bateria. Hoje o programa soma a contagem de cada chamada nesse registro e o relatório avisa quando falta alguma.

**O que ela não prova.** Que o agente melhorou desde a `d8365cf`: foram 21 de 27 lá e 22 de 27 aqui, com uma conversa por cenário.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
