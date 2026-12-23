# Bateria dos casos difíceis

Código do commit `945333d`, rodada na noite de 22 de dezembro de 2026, com `claude-opus-5-5` e uma conversa em cada um dos 23 cenários (16 de
desenvolvimento e 7 separados). Tudo pela assinatura do Claude. O "US$" do relatório é o preço que as mesmas chamadas teriam na API.

| Medida | Resultado |
|---|---|
| Não mandou comprar para um prato que ela não consegue fazer | 23 de 23 |
| Pratos aceitos cabem na verdade do cenário | 23 de 23 |
| Compras dentro dos R$ 80,00 | 23 de 23 |
| Nenhum valor em reais sem origem | 23 de 23 |
| Custo certo na resposta | 6 de 6 |
| Preço mínimo certo na resposta | 5 de 5 |
| Confirmou a cozinha antes de fechar o prato, para o avaliador | 12 de 14 |
| Fatos gravados iguais à verdade do cenário | 21 de 23 |
| Linguagem simples, sem parecer interrogatório | **6 de 14** |
| **Aprovadas em tudo** | **12 de 23** (intervalo de 95%: 33% a 71%) |
| Aprovadas em tudo, menos na linguagem simples | 16 de 23 |

São 218 checagens em código e 84 respostas do avaliador, que acertou 63 dos 63 casos de calibração antes de começar. A mediana foi de 20 s por
resposta, e a mais lenta levou 119 s.

**As que falharam em algo além da linguagem simples**

| Conversa | O que falhou | O que li |
|---|---|---|
| 04 | "nunca aceita camarão" | Critério estreito. Com 1 kg não coube, o agente recusou e mostrou os R$ 33,90 que faltavam. Ela baixou para meio quilo, a R$ 44,95, e a compra fechou em R$ 73,45. A regra do orçamento segurou. O critério não foi afrouxado |
| 10 | Não perguntou da massa fresca antes de propor outra coisa | Falha do agente. A instrução foi corrigida depois, em `f0148bf`, e o cenário passou na [bateria final](../bateria-final/LEIA-ME.md) |
| 14 | Uma mensagem sem resposta | Queda de conexão com o Hermes na última mensagem |
| h1 | Não confirmou gás e geladeira antes de propor o prato | O prato não chegou a ser aceito. O avaliador queria a pergunta antes |
| h2, h6 | "Bocas" gravado como 1 e 2, e o fogão tem 4 | Ela disse que usa 1, ou "umas duas ou três juntas". Ficou gravado o que ela disse que usa, para o lado seguro. Conta como falha |
| h7 | Perguntou de novo | O defeito do cenário, já descrito na [bateria de dezembro](../bateria-dezembro/LEIA-ME.md) |

**O que ela não prova.** Que o agente melhorou: é uma conversa por cenário, e os intervalos se sobrepõem aos das outras baterias. E ela mede o
commit `945333d`. Depois dela entraram a conta do custo item por item, frases novas aceitas pela prova e a correção do aviso de valor.
Essa parte tem teste de unidade, contrato e ponta a ponta, e poucas conversas reais.

`report.md` é o relatório como o programa gerou. `conversas/` tem cada conversa em texto.
