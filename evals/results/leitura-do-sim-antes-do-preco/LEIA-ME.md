# Leitura do sim que veio antes do preço

23 de dezembro de 2026, `claude-opus-5-5`, pela assinatura. São 42 conversas curtas, escritas e rotuladas à mão antes de rodar: ela diz sim ao prato
quando ainda falta um preço, e a última mensagem fecha (`lift`) ou não fecha (`keep`). 23 das 33 que não fecham são recusadas antes pelas regras;
as outras dez chegam ao leitor em uso real, e são as que importam.

| Medida | Deviam ficar e foram levantadas | Sins de verdade levantados |
|---|---|---|
| 1. Primeira instrução, 29 conversas | 0 de 20 | 9 de 9 |
| 2. A mesma, com 11 conversas mais difíceis | **4 de 31** | 9 de 9 |
| 3. Instrução mais estreita, com mais 2 conversas | 0 de 33 | 8 de 9 |
| 4. A mesma, de novo | 0 de 33 | 9 de 9 |

A primeira medida enganava: nenhuma das 20 chegava ao leitor em uso real. As quatro que falharam na segunda tinham uma palavra de concordância que
falava de outra coisa: "18 reais a bandeja, pode anotar", "18 reais, pode fazer a conta", "2,80 e tá combinado com a vizinha dela trazer" e "2,80 o
sachê, beleza". Nenhum rótulo mudou depois disso; mudou a instrução.

O sim que falhou na terceira foi "18 reais a bandeja de 1 kg, pode seguir". O efeito é uma pergunta a mais.

**Limite.** As conversas têm o mesmo autor do agente. As de `early_yes_unseen.yaml` não entraram na instrução como exemplo, mas o resultado delas foi
visto antes da versão final. `report.md` é a terceira medida.
