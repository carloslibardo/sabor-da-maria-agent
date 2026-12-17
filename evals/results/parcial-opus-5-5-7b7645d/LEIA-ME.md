# Rodada parcial de uma versão anterior

**Estes números não medem a versão atual.** São da primeira bateria completa, com o código do commit `7b7645d`.

- 14 cenários, uma conversa cada, agente `claude-opus-5-5`, avaliador `claude-sonnet-5-5`, cliente `claude-haiku-5-5`.
- A versão só com prompt e os outros modelos não foram rodados.
- `report.md` é o relatório como o programa gerou. `conversas/` tem as 14 conversas em texto, com as ferramentas chamadas em cada resposta.

Os defeitos que apareceram aqui foram corrigidos nos commits `5d7fcd8`, `d2bb836` e `b1eae40`. A repetição dos 7 cenários que falharam foi
interrompida antes de gerar relatório, então **não há medida do efeito dessas correções**.

Os mesmos 14 cenários serviram para desenvolver e para medir. Não são um conjunto separado.
