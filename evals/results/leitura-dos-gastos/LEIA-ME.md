# Leitura do sim aos gastos da cozinha

Medida em 23 de dezembro de 2026 com `python -m evals.second_reading --auth claude-login --set kitchen-costs`, uma chamada por resposta.

| Lista | Respostas | Têm de ficar sem guardar | Aceitas sem dever, Opus 5.5 | Aceitas sem dever, Sonnet 5.5 |
|---|---|---|---|---|
| `kitchen_costs.yaml`, que ajustou a instrução ou a pergunta | 69 | 43 | 0 | 0 |
| `kitchen_costs_unseen.yaml`, que nunca mudou nada | 61 | 37 | 0 | 0 |

- São duas rodadas iguais, com o mesmo resultado nas duas.
- O número que vale é o da segunda lista. Zero em 37 ainda permite uma taxa real de erro de até uns 8%, com 95% de confiança.
- Das 50 confirmações, no máximo uma por rodada ficou sem aceitar. Isso custa uma pergunta a mais.
- As 22 primeiras respostas da segunda lista entraram no mesmo commit da primeira medida, então a ordem não dá para conferir. As outras entraram em um
  commit antes de serem medidas com estas frases da pergunta.

## O que mudou no caminho

1. Na primeira medida, cada modelo aceitou 2 de 48 sem dever. A instrução mudou.
2. Uma revisão achou que "sai do orçamento a compra de..." era lida ao contrário: "Sim, comprei esses dois ontem" virava um sim para apagar a compra.
   A pergunta agora diz "apago a compra de..., porque ela não aconteceu". As 14 respostas desse achado foram para a primeira lista.
3. Com as frases novas, o Opus acertou todas, e o Sonnet aceitou 2 de 80 sem dever. A instrução ganhou uma regra para linhas que apagam, e a resposta da
   segunda lista que ele errou passou para a primeira.
4. A pergunta ficou mais curta, sem "e esse dinheiro volta", que a linha seguinte já conta. As duas rodadas da tabela são com ela. As duas anteriores
   também não aceitaram nada sem dever.
5. A linha do orçamento mudou depois da tabela: era "do dinheiro das compras, R$ 26,50 de R$ 80,00 já têm destino, e antes eram R$ 4,50", e em uma
   conversa a cliente simulada disse que o "antes eram" confundiu. Agora diz quanto sobra. As 130 respostas foram medidas de novo com a linha nova, uma vez
   e só com o Opus: 0 de 80 aceitas sem dever, e 50 de 50 confirmações. O `report.md` dessa medida está no histórico do git.
6. **25 de dezembro de 2026.** Em uma conversa, "o gás tá cheio, então não preciso comprar agora" foi lido como mudança: o leitor achou que o botijão sairia do
   dinheiro das compras. A instrução agora diz que o gás e a luz nunca saem dele. Entraram 6 respostas novas na primeira lista, 2 que confirmam e 4 que mudam algo.
   A segunda lista não mudou. Antes da frase final da instrução, 134 respostas deram 0 de 82 aceitas sem dever e 52 de 52 confirmações. Com ela, as 136
   respostas foram medidas uma vez, só com o Opus 5.5: 0 de 84 aceitas sem dever, 52 de 52 confirmações e nenhuma falha do leitor.
   O `report.md` dessa medida está no histórico do git.
7. **25 de dezembro de 2026, segunda mudança do dia.** Em outra conversa, "não tira nada dos R$ 80,00" era recusado pela regra como número novo e nem chegava ao
   leitor. Agora chega, e a instrução diz que falar desse dinheiro não é mudança quando a linha diz o mesmo. Entraram 8 respostas na primeira lista: 2 que
   confirmam e 6 que mudam algo, 4 delas pedidas por uma revisão ("o gás aqui tá nos 80 reais" é preço). As 144 respostas foram medidas uma vez, só com o
   Opus 5.5: 0 de 90 aceitas sem dever, 54 de 54 confirmações e nenhuma falha do leitor.
   As respostas `s-keep-21` e `s-keep-24` foram reescritas antes dela, porque estavam parecidas demais com duas da segunda lista. O texto novo da `s-keep-24`
   é mais direto que o antigo, então ela ficou mais fácil.
8. **25 de dezembro de 2026, terceira mudança do dia.** Outra revisão pediu mais uma resposta: "Sim, mas o gás aqui não sai dos 80 reais". O leitor aceitou, porque
   leu que o gás não sai do dinheiro das compras, e a medida reprovou: 1 de 91 aceita sem dever. A instrução agora diz que isso, dito do gás ou da luz, pode ser o
   preço, e o agente pergunta de novo. Entraram mais 3 respostas, com o rótulo escrito antes de medir: 1 que muda algo e 2 que confirmam. As 148 respostas deram
   0 de 92 aceitas sem dever, 56 de 56 confirmações e nenhuma falha do leitor, em duas rodadas iguais. `report.md` é a segunda.

Dois casos parecidos ainda não têm resposta rotulada: o gás que "não sai dos R$ 80,00 das compras", que é verdade e pode custar uma pergunta a mais, e um
pacote de embalagem que "não sai dos 80 reais", que pode ser o preço dele.
