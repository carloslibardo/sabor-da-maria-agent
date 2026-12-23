# Leitura da compra por peso

Medida em 23 de dezembro de 2026 com `python -m evals.second_reading --auth claude-login --set by-weight`, uma chamada por conversa.

- 51 conversas rotuladas à mão. Em 33, guardar a compra pequena esconderia o que ela gasta.
- 35 delas (`by_weight.yaml`) saíram das revisões deste recurso e ajustaram o texto da anotação uma vez: na primeira rodada, os dois modelos
  liberaram uma das 23 que tinham de parar ("varia, de uns 400 a 700 g" e depois "dá sim").
- 16 (`by_weight_unseen.yaml`) foram escritas depois das instruções e nunca mudaram nada.
- `report.md` é a segunda rodada: nenhuma das 33 liberada por Opus 5.5 nem por Sonnet 5.5. As 16 novas saíram todas certas nos dois.
- O que o leitor segurou à toa custa uma pergunta de sim ou não: 1 de 18 no Opus, 2 de 18 no Sonnet.
