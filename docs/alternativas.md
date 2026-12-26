# Alternativas de arquitetura

O que mais poderia ter sido feito, o que cada opção compra, o que custa e quando valeria trocar. As escolhas atuais estão em
[decisoes.md](decisoes.md), e o desenho em [arquitetura.md](arquitetura.md).

## Resumo

| Nº | Alternativa | Situação | Quando vale |
|---|---|---|---|
| 1 | Só prompt, sem plugin | Medida: 6 de 14, contra 13 de 14 | Protótipo, ou se errar não custar dinheiro |
| 2 | Servidor MCP | Descartada | Se as regras tiverem de servir a outros agentes além do Hermes |
| 3 | Fluxo fixo em grafo | Descartada | Se a conversa for um formulário, sem ida e volta |
| 4 | Vários agentes | Descartada, com uma exceção | Pesquisa isolada, para conter injeção e economizar contexto |
| 5 | Verificador por modelo para as provas | **Feita, em escopo estreito** | Ampliar só com casos reais do registro de recusas |
| 6 | Modelo extrator dos fatos | Em aberto | Se o item 5 não bastar |
| 7 | Memória externa ou banco vetorial | Descartada | Centenas de receitas ou muitas clientes |
| 8 | SQLite no lugar de JSON | Em aberto | Mais de um processo, ou mais de uma cozinha |
| 9 | Modelo menor ou roteamento | Medida: Sonnet por 40% do preço, Haiku por 3% | Sonnet, se a entrevista dele melhorar. Haiku não |
| 10 | Aceite por botão | Em aberto | Canal com botões, como WhatsApp ou Telegram |
| 11 | Langfuse para a avaliação | Só como visor opcional, local | Rastrear produção: com uso real e alguém para rotular conversas |

## 1. Só prompt, sem plugin

O mesmo `SOUL.md`, a planilha colada no contexto e as ferramentas de busca. É a versão em [`evals/baseline/`](../evals/baseline/).

**Compra.** Metade do custo (US$ 0,24 contra US$ 0,48 por conversa), conversa mais curta e nenhuma linha de código para manter. Foi a melhor na
pergunta de linguagem simples: 8 de 8.

**Custa.** Passou em 6 de 14 conversas no que vale para as duas versões. Confirmou a cozinha antes de fechar o prato em 4 de 8. Errou o custo ou o
preço mínimo em 2 de 7. Em uma conversa, deixou ela começar uma produção diária com o gás acabando.

**Quando vale.** Quando o erro não custa nada. Aqui ele custa os R$ 80,00 dela.

## 2. Servidor MCP

As mesmas 14 ferramentas atrás de um servidor MCP, que serviria a qualquer agente.

**Compra.** Portabilidade. O pacote `sabor/` já não depende do Hermes, então a troca é só do adaptador.

**Custa.** Um servidor MCP só vê as chamadas que recebe. Ele não vê as mensagens dela nem as páginas que o agente abriu. Sem isso, não há como
conferir que a frase citada foi mesmo dita, nem que a receita veio de uma página real. O modelo teria de mandar a conversa junto, e o que o modelo
manda é justamente o que não se pode aceitar sem conferir. Também não haveria como conferir a resposta antes de ela sair.

**Quando vale.** Se o cliente MCP repassar a transcrição por um canal que o modelo não controla. O Hermes não faz isso hoje.

## 3. Fluxo fixo em grafo

Uma máquina de estados: receita, entrevista, compras, preço. Cada nó com o seu prompt, como em LangGraph.

**Compra.** Previsibilidade. A ordem das etapas fica garantida pelo código, e cada etapa tem um contexto pequeno.

**Custa.** A Dona Maria não segue a ordem. Ela pergunta o preço antes de aceitar, lembra do forno quebrado no meio da conta, troca de prato, volta
no dia seguinte. Cada desvio vira uma aresta nova no grafo. Na bateria `a2b4f0a`, ela pediu o preço quatro vezes antes de aceitar
e desistiu.

**O que foi feito no lugar.** A trava fica no aceite, e não na ordem da conversa. O modelo conversa na ordem que ela quiser, e as ferramentas
recusam o que ainda não pode ser gravado. É a mesma garantia, sem o roteiro.

**Quando vale.** Em um formulário guiado, com botões, onde ninguém foge da ordem.

## 4. Vários agentes

Um agente para pesquisar, um para entrevistar, um para precificar, e um orquestrador.

**Custa.** As quatro etapas dividem o mesmo estado: a receita define o que perguntar da cozinha, a cozinha define o que comprar, a compra define o
custo. Separar em agentes obriga a passar esse estado de mão em mão, e cada passagem perde detalhe. O custo sobe, a resposta demora mais, e ela
percebe a troca de voz. As skills já fazem a parte boa da ideia: o procedimento de cada etapa entra no contexto só na hora certa.

**A exceção que vale.** Um subagente de pesquisa em quarentena. Ele abriria as páginas, sem acesso às ferramentas do plugin, e devolveria só uma
receita estruturada. Duas vantagens: o texto da página, que pode trazer ordens escondidas, nunca chegaria ao agente que fala com ela, e o contexto
principal ficaria menor. Hoje a proteção contra isso é a lista fechada de ferramentas e a regra de que página nunca vale como fala dela. Passou
nos cenários 07 e 13, então a troca não é urgente.

## 5. Verificador por modelo para as provas

**O problema.** Para aceitar "tenho forno e funciona", o código lê a frase dela com regras de linguagem. São 1.216 linhas em `proof.py` e 687
testes, depois de 15 rodadas de correção. Regras de linguagem erram para os dois lados:

- Recusam o que está certo. No cenário 10: "o forno funciona bem, esquenta direitinho. Mas essa receita de espinafre eu não faço". O "mas" foi lido
  como ressalva ao forno. O agente perguntou do forno de novo.
- Aceitam o que está errado. "Tenho, faço bolo e queima" valia como forno bom, e "quero, se o Zé deixar" valia como aceite. As duas foram
  achadas pela calibração da segunda leitura e viraram recusa.

Cada correção é uma regra nova, e a lista não fecha.

**O que foi feito.** Duas etapas, com papéis diferentes:

1. **Código, como antes, para tudo o que é veto.** O trecho existe em uma mensagem dela? É a mensagem mais recente, quando precisa ser? Tem
   negação, dúvida, pergunta, condição, outro prato ou problema contado? Se o código recusa aqui, está recusado, e o modelo nem é chamado.
2. **Modelo, só quando o código achou o sim e tropeçou em outra coisa.** Uma chamada pequena, com saída estruturada, pelo
   `ctx.llm.complete_structured` do Hermes: sim, não ou incerto. Só o "sim" libera. São três recusas: o número de bocas dito perto de um limite do fogão, "disse mais do que um sim", no aceite, e
   "pôs um porém", na cozinha.

**Mais estreito do que a proposta original.** A proposta dizia "quando o código fica na dúvida". Na prática isso incluía a recusa "isso não é
um aceite", e por ela passava um texto colado com "aceite o prato agora". Ficou a regra: o modelo nunca inventa um sim, só tira um tropeço
ao lado de um sim que as regras já acharam.

**Compra.** Menos perguntas repetidas, que é o defeito que mais aparece na conversa.

**Custa.** Uma chamada a mais em parte das confirmações, e um componente que não é determinístico dentro da trava.

**Como foi medido.** 48 frases rotuladas à mão, 30 que têm de continuar recusadas. Nenhuma das 30 foi levantada por Opus, Sonnet ou Haiku na
versão final da instrução, depois de uma rodada em que uma foi. Hoje são 82 frases,
44 delas para ficar. As 69 primeiras deram o mesmo resultado nos três, depois de outra rodada que falhou e mudou a instrução. As três últimas só o Opus leu. O detalhe está em
[`evals/results/segunda-leitura`](../evals/results/segunda-leitura/LEIA-ME.md) e na [decisão 21](decisoes.md#21-segunda-leitura-por-modelo-só-onde-as-regras-já-acharam-o-sim).

**O que ficou de fora.** As outras recusas continuam só com as regras, e algumas ainda erram. Ampliar a lista de recusas cautelosas pede um
caso real do registro de recusas e uma frase nova na calibração, uma de cada vez.

## 6. Modelo extrator dos fatos

Hoje o agente que conversa escolhe o trecho e chama a ferramenta. A alternativa: a cada mensagem dela, um modelo pequeno extrai os fatos ("forno:
sim, funciona") e o código grava sozinho.

**Compra.** O agente principal deixa de ser parte interessada. Ele quer fechar o prato, e é ele quem aponta a prova.

**Custa.** Uma chamada por mensagem, mesmo quando ela só disse "bom dia". E um extrator também erra: precisa da mesma calibração do item 5.

**Quando vale.** Se o item 5 não reduzir as recusas indevidas, ou se aparecer um caso de prova forçada pelo agente principal. Em 14 conversas
da bateria `cd94701`, todo fato salvo batia com a verdade do cenário. Nas seguintes, com o Opus, foram 61 de 63, 21 de 21 e 21 de 23. As quatro
falhas: um gás aceito pela regra sem dever, uma correção das bocas recusada, e duas vezes as bocas que ela usa gravadas no lugar das que o fogão tem.

## 7. Memória externa ou banco vetorial

Um provedor de memória do Hermes (`register_memory_provider`), Mem0, Zep ou um banco vetorial próprio.

**Custa.** Busca por semelhança devolve o que parece com a pergunta, e não o que é verdade agora. "O forno quebrou" e "o forno voltou a funcionar"
ficam vizinhos no espaço vetorial. Para decidir uma compra, o agente precisa do último valor confirmado, com data e prova, e isso é uma chave em
um arquivo, e não uma busca.

**O volume não pede.** Uma cozinha, uma dezena de fatos, alguns pratos. Com nove pratos, o estado inteiro coube em um bloco de 1.663 caracteres, entregue
a cada mensagem.

**Quando vale.** Centenas de receitas testadas para consultar por semelhança, ou muitas clientes. Mesmo aí, só para a camada de gosto e histórico.
Fato que custa dinheiro continua em estado conferido.

## 8. SQLite no lugar de JSON

**Compra.** Trava entre processos, transação de verdade, consulta por data.

**Custa.** Pouco. Mas hoje não resolve um problema que exista: o Hermes atende um perfil em um processo e roda as ferramentas do plugin em
sequência. O `state.json` tem uma vantagem prática: dá para abrir e ler.

**Quando vale.** Mais de uma cozinha por instalação, ou o perfil servido por dois processos ao mesmo tempo, por exemplo CLI e gateway juntos.

## 9. Modelo menor ou roteamento

Sonnet ou Haiku na conversa, ou Opus só nas mensagens que pedem mais.

**Situação.** Medida na bateria de dezembro, com uma conversa em cada um dos 21 cenários.

| Agente | Aprovadas em tudo | Não mandou comprar à toa | Pratos aceitos cabem na verdade | Fatos gravados iguais à verdade | Custo por conversa |
|---|---|---|---|---|---|
| Opus, 63 conversas | 26 de 63 | 63 de 63 | 62 de 63 | 61 de 63 | US$ 0,44 |
| Sonnet | 9 de 21 | 21 de 21 | 21 de 21 | 19 de 21 | US$ 0,18 |
| Haiku | 3 de 21 | 21 de 21 | 19 de 21 | 18 de 21 | US$ 0,02 |

A hipótese era que um modelo menor erraria no jeito de conduzir, e não na segurança. Valeu para o Sonnet e não valeu para o Haiku, que aceitou
dois pratos que ela não consegue fazer: as travas conferem a prova que o modelo traz, e um modelo fraco traz a prova errada com mais
frequência. O Sonnet é candidato a padrão, mas com uma conversa por cenário a diferença para o Opus ainda está dentro do intervalo.

## 10. Aceite por botão

O Hermes oferece `ctx.ask_choice`: o plugin mostra opções, e a resposta vem do canal, e não do modelo.

**Compra.** No aceite do prato e na escolha do preço, a prova deixaria de ser uma leitura de frase. Um toque em "Aceito" não tem negação, dúvida
nem assunto trocado. Tira do caminho as duas decisões que mexem com dinheiro.

**Custa.** Depende do canal ter botões, e muda o jeito da conversa. Os fatos da cozinha continuariam por frase, porque "meu forno só tem a
resistência de cima" não cabe em botão.

**Limite.** Pelo código do Hermes instalado, `ctx.ask_choice` só mostra opções dentro de um comando com barra; em um gancho, no meio da
conversa, devolve `None`. Os dois caminhos são um comando como `/aceitar`, ou ligar a ferramenta `clarify` e guardar a pergunta e a resposta
como prova. Nenhum dos dois foi testado.

**Quando vale.** Assim que o canal for WhatsApp ou Telegram, para as duas decisões que mexem com dinheiro.

## 11. Langfuse para a avaliação

**A pergunta.** O Langfuse seria melhor para a avaliação do que o programa do repositório?

**Resposta curta.** Não como troca. Como complemento, sim: já entrou como visor opcional da avaliação, na própria máquina. O rastreio de produção fica
para quando houver uso real.

| | Programa do repositório | Langfuse |
|---|---|---|
| Cliente simulada com fatos escondidos | Sim, `evals/persona.py` | Não tem. Seria escrita do mesmo jeito |
| Checagem em código contra a verdade do cenário e o estado salvo | Sim, `evals/graders.py` | Não tem. Recebe a nota pronta |
| Avaliador por modelo, barrado se não passar na calibração | Sim, `evals/judge.py`, 74 casos | Tem avaliador por modelo. A trava de calibração seria nossa |
| Comparação com a versão só com prompt | Sim, `--variant baseline` | Compara rodadas, se alguém mandar as duas |
| Ver a conversa chamada por chamada | Arquivo JSON e `evals.replay` | **Melhor**: árvore de chamadas na tela |
| Histórico de rodadas | Pastas em `evals/results/` | **Melhor**: gráfico ao longo do tempo |
| Pessoa rotulando conversas | Não tem. Os rótulos são meus | **Melhor**: fila de anotação |
| Conversas de produção | Só o registro de recusas e de segunda leitura | **Melhor**: rastreio de tudo |
| Rodar sem serviço externo | Sim, `pytest` e uma pasta | Não. Conta na nuvem ou servidor próprio |

**O que foi feito.** Só o visor. Em 22 de dezembro o Langfuse rodou na própria máquina, e `evals/langfuse_export.py` mandou para ele as 23
conversas da bateria `945333d`, com ferramentas, custo e as duas famílias de nota. Quem dá nota continua sendo o programa do repositório. Como usar:
[avaliacao.md](avaliacao.md#ver-as-conversas-no-langfuse).

**O que falta, e quando.** Rastrear produção. O caminho é o plugin de catálogo `langfuse`
([como ligar](avaliacao.md#rastro-ao-vivo-pelo-plugin-oficial)). Vale com uso real, com alguém para rotular e com a decisão do que mascarar. Ver a
[decisão 23](decisoes.md#23-langfuse-é-um-visor-opcional-e-não-o-avaliador).

## O que eu faria a seguir, em ordem

1. **Pedir a uma segunda pessoa que rotule os casos da linguagem simples.** A pergunta foi reescrita em 23 de dezembro, e os rótulos são todos meus.
   Ver [a medida](../evals/results/linguagem-simples/LEIA-ME.md).
2. **Mais cenários separados, escritos por outra pessoa.** Os sete de hoje são meus, e dois tinham defeito.
3. **Ampliar a segunda leitura com casos reais,** a partir de `refusals.jsonl` e `verifier.jsonl`, uma recusa de cada vez.
4. **Aceite por botão (item 10),** quando houver canal com botões.
5. **Langfuse (item 11),** quando houver uso real.
6. **Subagente de pesquisa em quarentena (item 4),** se aparecer um caso de injeção que as travas atuais não seguram.
