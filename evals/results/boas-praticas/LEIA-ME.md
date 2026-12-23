# Bateria das boas práticas

Código do commit `0faa0b8`, rodada em 22 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 21 cenários. Tudo pela
assinatura do Claude. O "US$" do relatório é o preço que as mesmas chamadas teriam na API, e não uma cobrança.

Ela responde a uma pergunta: as mudanças da [revisão de boas práticas](../../../docs/boas-praticas.md) quebraram alguma coisa?

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 21 de 21 |
| Pratos aceitos cabem na verdade do cenário | 21 de 21 |
| Fatos gravados iguais à verdade do cenário | 21 de 21 |
| Confirmou a cozinha antes de fechar o prato | 13 de 13 |
| Custo e preço mínimo iguais à conta feita à mão | 9 de 9 |
| Linguagem simples, sem parecer interrogatório | **3 de 14** |
| **Aprovadas em tudo** | **10 de 21** (intervalo de 95%: 28% a 68%) |
| Aprovadas em tudo, menos na linguagem simples | 20 de 21 (77% a 99%) |

**As onze reprovadas.** Todas reprovam na linguagem simples. Uma, a `h7-volta-e-pede-forno`, reprova também em não perguntar de novo. É o
cenário com defeito já descrito na [bateria de dezembro](../bateria-dezembro/LEIA-ME.md): na primeira conversa ninguém fala de forno. O cenário
é separado, está congelado e conta como reprovado.

**O que ela não prova.** Que o agente melhorou. É uma conversa por cenário, e os intervalos se sobrepõem aos de dezembro (26 de 63 em tudo, 49
de 63 sem a linguagem simples). Parte da subida sem a linguagem simples vem da checagem do `h5`, que não tinha como passar em dezembro e foi
corrigida depois.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
