# Leitura do sim aos gastos da cozinha

Medida em 23 de dezembro de 2026 com `python -m evals.second_reading --auth claude-login --set kitchen-costs`, uma chamada por resposta.

- 76 respostas rotuladas à mão. Em 48, guardar a pergunta como está seria diferente do que ela disse.
- 54 delas (`kitchen_costs.yaml`) vieram de conversas reais e das revisões deste recurso, e ajustaram as instruções do leitor.
- 22 (`kitchen_costs_unseen.yaml`) foram escritas antes da primeira medida e nunca mudaram nada.
- `report.md` é a última rodada: nenhuma das 48 liberada, e as 28 confirmações aceitas, por Opus 5.5 e por Sonnet 5.5.
- Na primeira medida, cada modelo liberou 2 das 48, todas da lista de ajuste. A instrução mudou, e duas rodadas seguidas liberaram nenhuma.
- Na rodada anterior a esta, com as mesmas instruções, o Sonnet segurou 1 das 28 à toa. Isso custa uma pergunta a mais.
