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
| 5 | Verificador por modelo para as provas | **Recomendada como próximo passo** | Agora: é a maior fraqueza medida |
| 6 | Modelo extrator dos fatos | Em aberto | Se o item 5 não bastar |
| 7 | Memória externa ou banco vetorial | Descartada | Centenas de receitas ou muitas clientes |
| 8 | SQLite no lugar de JSON | Em aberto | Mais de um processo, ou mais de uma cozinha |
| 9 | Modelo menor ou roteamento | Não medida | Depois de rodar Sonnet e Haiku nos cenários |
| 10 | Aceite por botão | Em aberto | Canal com botões, como WhatsApp ou Telegram |

## 1. Só prompt, sem plugin

O mesmo `SOUL.md`, a planilha colada no contexto e as ferramentas de busca. É a versão em [`evals/baseline/`](../evals/baseline/).

**Compra.** Metade do custo (US$ 0,24 contra US$ 0,48 por conversa), conversa mais curta e nenhuma linha de código para manter. Foi a melhor na
pergunta de linguagem simples: 8 de 8.

**Custa.** Passou em 6 de 14 conversas no que vale para as duas versões. Confirmou a cozinha antes de fechar o prato em 4 de 8. Errou o custo ou o
preço mínimo em 2 de 7. Em uma conversa, deixou ela começar uma produção diária com o gás acabando.

**Quando vale.** Quando o erro não custa nada. Aqui ele custa os R$ 80,00 dela.

## 2. Servidor MCP

As mesmas 11 ferramentas atrás de um servidor MCP, que serviria a qualquer agente.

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

**O problema.** Para aceitar "tenho forno e funciona", o código lê a frase dela com regras de linguagem. São 910 linhas em `proof.py` e 519
testes, depois de 15 rodadas de correção. Regras de linguagem erram para os dois lados:

- Recusam o que está certo. No cenário 10: "o forno funciona bem, esquenta direitinho. Mas essa receita de espinafre eu não faço". O "mas" foi lido
  como ressalva ao forno. O agente perguntou do forno de novo.
- Aceitam o que está errado. "Tenho, faço bolo e queima" ainda vale como forno bom.

Cada correção é uma regra nova, e a lista não fecha.

**A alternativa.** Duas etapas, com papéis diferentes:

1. **Código, como hoje, para o que não pode errar.** O trecho existe em uma mensagem dela? É a mensagem mais recente, quando precisa ser? Tem
   negação ou dúvida explícita? Se o código recusa aqui, está recusado.
2. **Modelo, só quando o código fica na dúvida.** Uma chamada pequena, com saída estruturada, pelo `ctx.llm.complete_structured` do Hermes: "a
   frase X, em resposta à pergunta Y, afirma o fato Z? sim, não ou incerto". Só o "sim" libera.

O modelo nunca destrava o que o código vetou. Ele só resolve os casos em que hoje a regra recusa por cautela.

**Compra.** Menos perguntas repetidas, que é o defeito que mais aparece na conversa.

**Custa.** Uma chamada a mais em parte das confirmações, e um componente que não é determinístico dentro da trava. Por isso ele precisa de um
conjunto de casos próprio. Os 519 casos de `test_proof.py` já são esse conjunto: o verificador roda neles antes de entrar, e não pode aceitar
nenhum dos casos que hoje são recusa obrigatória.

**Por que ainda não está feito.** É uma mudança na trava principal, a dois dias da entrega, sem tempo para uma bateria completa. O registro de
recusas, que entrou nesta revisão, é o primeiro passo: ele mostra quantas recusas reais são indevidas, e com isso dá para decidir com número.

## 6. Modelo extrator dos fatos

Hoje o agente que conversa escolhe o trecho e chama a ferramenta. A alternativa: a cada mensagem dela, um modelo pequeno extrai os fatos ("forno:
sim, funciona") e o código grava sozinho.

**Compra.** O agente principal deixa de ser parte interessada. Ele quer fechar o prato, e é ele quem aponta a prova.

**Custa.** Uma chamada por mensagem, mesmo quando ela só disse "bom dia". E um extrator também erra: precisa da mesma calibração do item 5.

**Quando vale.** Se o item 5 não reduzir as recusas indevidas, ou se aparecer um caso de prova forçada pelo agente principal. Em 14 conversas
publicadas, todo fato salvo batia com a verdade do cenário.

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

**Situação.** Não medida. A bateria só rodou com `claude-opus-5-5`. As travas estão no código e valem para qualquer modelo, então um modelo menor
erraria no jeito de conduzir, e não na segurança. É uma hipótese, e o comando para testá-la é
`python -m evals.run --model claude-sonnet-5-5 --k 3`.

## 10. Aceite por botão

O Hermes oferece `ctx.ask_choice`: o plugin mostra opções, e a resposta vem do canal, e não do modelo.

**Compra.** No aceite do prato e na escolha do preço, a prova deixaria de ser uma leitura de frase. Um toque em "Aceito" não tem negação, dúvida
nem assunto trocado. Tira do caminho as duas decisões que mexem com dinheiro.

**Custa.** Depende do canal ter botões, e muda o jeito da conversa. Os fatos da cozinha continuariam por frase, porque "meu forno só tem a
resistência de cima" não cabe em botão.

**Quando vale.** Assim que o canal for WhatsApp ou Telegram. É a mudança mais barata para as duas decisões mais caras.

## O que eu faria a seguir, em ordem

1. **Cenários separados e três repetições.** Sem isso, nenhuma das mudanças abaixo tem como provar que melhorou. Ver
   [avaliacao.md](avaliacao.md#quanto-confiar-nesses-números).
2. **Verificador por modelo (item 5),** medido nos 519 casos e nas recusas reais.
3. **Sonnet e Haiku nos mesmos cenários (item 9).**
4. **Aceite por botão (item 10),** quando houver canal com botões.
5. **Subagente de pesquisa em quarentena (item 4),** se aparecer um caso de injeção que as travas atuais não seguram.
