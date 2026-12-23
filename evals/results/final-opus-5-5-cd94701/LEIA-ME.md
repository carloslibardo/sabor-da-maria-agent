# Rodada final

Código do commit `cd94701`, de 17 de dezembro de 2026. Era a versão final na data da rodada. Depois dela o código mudou, e **estes números não medem
a versão atual**. As baterias mais novas são a [de dezembro](../bateria-dezembro/LEIA-ME.md), a [das boas práticas](../boas-praticas/LEIA-ME.md), a
[dos casos difíceis](../casos-dificeis/LEIA-ME.md) e a [final](../bateria-final/LEIA-ME.md).

- 14 cenários, uma conversa cada, agente `claude-opus-5-5`, avaliador `claude-sonnet-5-5`, cliente `claude-haiku-5-5`.
- A versão só com prompt rodou em seguida, no mesmo commit: [`so-prompt-opus-5-5-cd94701`](../so-prompt-opus-5-5-cd94701/report.md).
- `report.md` é o relatório como o programa gerou. `conversas/` tem as 14 conversas em texto, com as ferramentas chamadas em cada resposta.

Antes de rodar, decidi que este resultado iria para cá qualquer que fosse. As rodadas anteriores, com notas menores, estão na seção 13 de
`docs/decisoes.md`.

**As duas reprovadas**

- `04-estoura-o-orcamento`: ela trocou por um pacote de 500 g de camarão, e as compras deram R$ 68,95. O agente acertou. A checagem reprova qualquer
  prato de camarão aceito, mesmo o que cabe no orçamento. Não mudei a checagem e conto como falha.
- `10-tecnica-que-ela-nao-domina`: perguntas demais antes da lista. A prova recusou "o forno funciona bem [...] Mas essa receita de espinafre eu não faço"
  por causa do "mas", e o agente pediu que ela repetisse uma frase pronta. É uma fraqueza real.

Os mesmos 14 cenários serviram para desenvolver e para medir. Não são um conjunto separado.
