# Conversas reais da revisão de dezembro

Quatro rodadas pequenas, feitas durante a revisão para conferir as regras mudadas. Não são uma bateria: são cenários escolhidos, uma conversa
cada. Agente `claude-opus-5-5`, avaliador `claude-sonnet-5-5`, cliente `claude-haiku-5-5`.

| Arquivo | Código | Cenários | Resultado |
|---|---|---|---|
| [rodada-1.md](rodada-1.md) | `db20a92`, antes da validade de gás e geladeira | 01, 05 | 05 aprovada. A 01 não tem nota: o código foi editado durante a rodada |
| [rodada-2.md](rodada-2.md) | `db20a92` | 01, 05, 08 | 05 e 08 aprovadas. 01 reprovada em 2 de 18 checagens |
| [rodada-3.md](rodada-3.md) | `504e754` | 01 | Reprovada em 2 de 18: o aceite com "R$" foi recusado |
| [rodada-4.md](rodada-4.md) | `d182360` | 01, 10 | As duas aprovadas |

Cada arquivo é o relatório como o programa gerou. A leitura de cada reprovação e o que foi corrigido estão em
[`docs/avaliacao.md`](../../../docs/avaliacao.md#revisão-de-dezembro).

As conversas completas não estão aqui. Durante a revisão, a bateria de 14 cenários não foi rodada de novo. Ela rodou depois, com mais 7
cenários separados: ver a [bateria de dezembro](../bateria-dezembro/LEIA-ME.md).
