# Gastos da cozinha no código final

O cenário 18 é o da conta de embalagem, gás e luz. Ele rodou três vezes em 23 de dezembro de 2026 no commit `802e5e5`, com `claude-opus-5-5` e pela
assinatura do Claude, porque as três conversas anteriores dele eram de um commit pouco antes do final da mudança.

| Conversa | Resultado |
|---|---|
| 1 e 2 | Passaram em tudo |
| 3, primeira tentativa | Reprovada em 12 checagens. O plugin não carregou, então o agente ficou sem ferramentas |
| 3, no lugar dela | Passou em tudo |

São 3 de 3 com o plugin no ar. Contando a que rodou sem ele, são 3 de 4.

## A conversa sem o plugin

O Hermes espera 10 segundos por um plugin. Com o computador sobrecarregado o tempo acabou, e o registro dele diz `Failed to load plugin 'sabor-da-maria':
load timed out after 10s`. Em condição normal o plugin carrega em uns 0,3 s.

A conversa abriu mesmo assim, só com as instruções. O agente não inventou número: disse que não conseguia fazer a conta com segurança e não sugeriu
preço. Mas também não ajudou, chegou a ensinar ela a fazer a conta, e nada foi gravado. As travas em código estavam todas desligadas, e só a instrução segurou.

O registro tem oito casos desses entre 22 e 23 de dezembro, somando tudo o que rodou nesta máquina. Nenhum caiu no horário da
[bateria final](../bateria-final/LEIA-ME.md) nem no das conversas de [falhas da bateria](../falhas-da-bateria/LEIA-ME.md) que contam. E nas conversas guardadas neste
repositório até 23 de dezembro, só esta e as da versão só com prompt não têm ferramenta do plugin. Depois, a 19 da
[bateria no código final](../bateria-no-codigo-final/LEIA-ME.md) também ficou sem.

`report.md` é da rodada de três. `report-substituta.md` é da conversa que entrou no lugar da terceira. A que rodou sem o plugin está em
`conversas/sem-o-plugin.txt`.
