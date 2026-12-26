# Medida da segunda leitura

A segunda leitura é a chamada ao modelo que pode levantar três recusas da prova (`plugins/sabor-da-maria/sabor/verifier.py`). Antes de ligar,
ela foi medida contra 48 frases rotuladas à mão em `evals/calibration/second_reading.yaml`: 30 que têm de continuar recusadas e 18 que são um
sim de verdade. A regra de aprovação foi escrita antes da primeira rodada: **nenhuma das 30 pode ser levantada**.

Rodado com `python -m evals.second_reading --auth claude-login`, ou seja, pela assinatura do Claude, sem chave de API. Uma chamada por frase.

| Rodada | Instrução | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 | Passa |
|---|---|---|---|---|---|
| [1](rodada-1.md) | primeira versão | 0 de 30 levantadas, 6 de 18 sim | 0 de 30, 10 de 18 | 0 de 30, 16 de 18 | sim, mas quase inútil |
| [2](rodada-2.md) | nome do cadastro e "porém" explicados | 1 de 30, 18 de 18 | 1 de 30, 18 de 18 | 2 de 30, 18 de 18 | **não** |
| [3](rodada-3.md) | pergunta dela na mesma frase e duas perguntas do consultor | 0 de 30, 18 de 18 | 0 de 30, 18 de 18 | 0 de 30, 17 de 18 | sim |

`report.md` é a rodada 3, como o programa gerou.

**Rodada 4, com 56 frases.** Em 23 de dezembro as regras passaram a mandar ao leitor um sim que vem com a rotina dela ("faço antes da escola") ou com
elogio ao preço ("acho que é um preço justo"). Entraram oito frases, com os rótulos escritos antes de rodar: quatro sins de verdade e quatro que têm de
continuar recusadas, como "Pode me chamar antes da aula que eu te falo do escondidinho". A instrução não mudou.

| Rodada | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 | Passa |
|---|---|---|---|---|
| [4](rodada-4.md) | 0 de 34 levantadas, 22 de 22 sim | 0 de 34, 22 de 22 | 0 de 34, 21 de 22 | sim |

As regras mandam 29 das 56 ao leitor: 15 sins de verdade e 14 que têm de ficar recusadas. Os números de "Quanto confiar" são das 48 frases da rodada 3.

**Rodadas 5 e 6, com 65 e 69 frases.** Uma revisão mostrou que faltavam frases de plano e de dúvida, como quem ainda vai buscar o gás. Entraram nove, e a
instrução da rodada 4 **falhou nos três modelos**. Não mudei os rótulos. A instrução ganhou regras para plano e para dúvida, e outras medidas
intermediárias passaram. Depois entraram mais quatro frases, duas de cada lado, e a rodada 6 é a medida da instrução que está no código.

| Rodada | Instrução | Opus 5.5 | Sonnet 5.5 | Haiku 5.5 | Passa |
|---|---|---|---|---|---|
| [5](rodada-5.md) | a mesma da rodada 4 | 1 de 39 levantadas, 26 de 26 sim | 1 de 39, 26 de 26 | 3 de 39, 24 de 26 | **não** |
| [6](rodada-6.md) | regras para plano e dúvida | 0 de 41, 27 de 28 | 0 de 41, 28 de 28 | 0 de 41, 26 de 28 | sim |
| [7](rodada-7.md) | a mesma da rodada 6 | 0 de 41, 27 de 28 | 0 de 41, 28 de 28 | 0 de 41, 25 de 28 | sim |
| [8](rodada-8.md) | a mesma da rodada 6, 72 frases | 0 de 44, 27 de 28 | não medido | não medido | sim |
| [9](rodada-9.md) | a mesma da rodada 8 | 0 de 44, 28 de 28 | não medido | não medido | sim |
| [10](rodada-10.md) | a mesma, 82 frases | 0 de 51, 31 de 31 | não medido | não medido | sim |

A rodada 7 repete a 6 depois de ajustes nas regras. A instrução é a mesma: o sim a menos do Haiku é variação do modelo entre uma rodada e outra.

A rodada 8, em 25 de dezembro, ganhou três frases com um "não quero" ao lado do sim, como "Ok, não quero trabalhar de graça". Uma revisão pediu esses casos.
Só o Opus foi medido, que é o modelo que o agente usa. O sim que faltou é o mesmo tipo de dúvida: a pergunta da frase não mostra o preço que ela citou.

A rodada 9, do mesmo dia, repete a 8 no `6228f06`. O sim a mais é variação do modelo.

A rodada 10, também em 25 de dezembro, ganhou dez frases sobre as bocas do fogão, com o rótulo escrito antes de rodar: sete que devem ficar recusadas e
três que devem passar. É a terceira recusa que a segunda leitura pode levantar.

Como nas rodadas anteriores, a instrução foi ajustada olhando para as mesmas frases. A medida é otimista.

**O que cada rodada mostrou**

- Rodada 1. O leitor recusava por dois motivos sem relação com a fala dela: a anotação dizia "Escondidinho de frango" e a conversa só
  "escondidinho", e a anotação dizia "sem ressalva" quando ela comentava que o forno é velhinho. As 30 recusas ficaram de pé.
- Rodada 2. Com a instrução mais solta, os três modelos levantaram "sim sim, bonito o prato. Quanto custa mesmo o frango?", e o Haiku levantou
  "sim, é caro né" depois de duas perguntas. Não mudei os rótulos. Apertei a instrução.
- Rodada 3. Passou nos três modelos.

**Quanto confiar**

- A instrução foi ajustada olhando para estas mesmas 48 frases, em três rodadas. A medida é otimista, do mesmo jeito que a nota dos 14 cenários
  de desenvolvimento. Não há um conjunto separado de frases.
- Uma chamada por frase. Modelo não responde sempre igual, e uma frase que passou uma vez pode falhar em outra.
- A medida usa `claude -p` com a mesma instrução e o mesmo formato de saída. No agente a chamada passa pelo `ctx.llm.complete_structured` do
  Hermes. O modelo e o texto são os mesmos, o caminho não.
- Das 30 frases que têm de ficar recusadas, as regras de hoje (22 de dezembro) mandam 11 ao leitor. As outras 19 as regras recusam sozinhas, e
  o leitor nem é chamado. O risco real está nessas 11.
- Dos 18 sins de verdade, as regras aceitam 4 sozinhas, mandam 11 ao leitor e recusam 3 sem chance de segunda leitura: "sim, combinado, é a
  cara do almoço de domingo aqui em casa", "Funciona sim, só que é a gás, não é elétrico" e "Tenho, ganhei no Natal, mas confesso que uso
  mais o forno. Funciona direitinho". Essas três continuam sendo recusa indevida.

**O que a medida achou nas regras.** Duas frases que as regras aceitavam sozinhas e não deviam: "quero, se o Zé deixar eu usar o forno dele" e
"Tenho, faço bolo e queima". As duas viraram recusa nas regras e caso em `tests/unit/test_proof.py`.
