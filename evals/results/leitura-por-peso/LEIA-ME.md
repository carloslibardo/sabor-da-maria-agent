# Leitura da compra por peso

Medida em 23 de dezembro de 2026 com `python -m evals.second_reading --auth claude-login --set by-weight`, uma chamada por conversa.

- 75 conversas rotuladas à mão. Em 48, guardar a compra pequena esconderia o que ela gasta.
- 54 delas (`by_weight.yaml`) saíram das revisões deste recurso e ajustaram as instruções do leitor. Uma tinha sido escrita como inédita e mudou de
  lista, porque ajudou a mudar uma frase ("costumo pegar 2 bandejinhas de 250 g").
- 21 (`by_weight_unseen.yaml`) nunca mudaram nada.
- `report.md` é a última rodada: nenhuma das 48 liberada por Opus 5.5 nem por Sonnet 5.5. As 21 inéditas saíram todas certas nos dois.
- O que o leitor segurou à toa custa uma pergunta: 1 de 27 no Opus, 2 de 27 no Sonnet.
