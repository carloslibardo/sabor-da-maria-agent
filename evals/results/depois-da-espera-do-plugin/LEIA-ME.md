# Depois da espera do plugin

Oito conversas de 24 de dezembro de 2026, depois da [bateria no código final](../bateria-no-codigo-final/LEIA-ME.md). O código do agente é o mesmo do
commit `8c0be14`. Rodaram com `claude-opus-5-5`, pela assinatura do Claude, e com as mesmas checagens.

| Cenário | Conversas | Resultado |
|---|---|---|
| 19, comprou e desistiu do prato | 3 | As 3 passaram em tudo |
| 01, 06, 10, 18 e 20 | 1 de cada | As 5 passaram em tudo |

As ferramentas do plugin estavam presentes nas oito.

**O que elas mostram.** Com o plugin no ar, a compra de R$ 4,50 da 19 foi gravada, ela desistiu do prato, e o saldo continuou em R$ 75,50.

**O que elas não mostram**

- Que a espera de 120 segundos resolve. O plugin carregou rápido nestas conversas, e o limite antigo de 10 segundos também teria bastado. A prova do
  limite é outra: com o plugin atrasado de propósito em 12 segundos, o padrão abriu a conversa sem as ferramentas, e o perfil novo abriu com elas.
- Que a 06 e a 10 foram consertadas. O código delas não mudou, e uma conversa boa não prova conserto.
- Uma nota nova. Os cenários foram escolhidos, então o resultado não se soma nem se compara com os 21 de 27.

`report-19.md` e `report-01-10-18-20.md` são os relatórios como o programa gerou. A 06 rodou sozinha e ficou sem relatório guardado. `conversas/` tem
cada conversa em texto.
