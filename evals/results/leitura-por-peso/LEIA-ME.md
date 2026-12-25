# Leitura da compra por peso

Medida em 25 de dezembro de 2026 com `python -m evals.second_reading --auth claude-login --set by-weight`, uma chamada por conversa.

- 81 conversas rotuladas à mão. Em 52, guardar a compra pequena esconderia o que ela gasta.
- 60 delas (`by_weight.yaml`) saíram das revisões deste recurso e ajustaram as instruções do leitor. Uma tinha sido escrita como inédita e mudou de
  lista, porque ajudou a mudar uma frase ("costumo pegar 2 bandejinhas de 250 g").
- As 6 últimas vieram da cenoura: ela paga por peso e leva uma de 150 g, a receita pede "cenoura ralada", e o leitor dizia que era outro item. O agente
  repetia a pergunta. Antes da mudança, os dois casos que deviam passar erraram em 5 de 6 leituras do Opus, três por caso. Depois, acertaram nas 6. Os
  quatro casos parecidos em que o pacote é fechado, ou a peça é maior, ficaram certos antes e depois. Esses casos ajustaram a instrução, então mostram
  que o defeito saiu, e não que frases novas passam.
- 21 (`by_weight_unseen.yaml`) nunca mudaram nada.
- `report.md` é a última rodada: nenhuma das 52 liberada por Opus 5.5 nem por Sonnet 5.5. As 21 inéditas saíram todas certas nos dois.
- O que o leitor segurou à toa custa uma pergunta: 1 de 29 em cada modelo.
