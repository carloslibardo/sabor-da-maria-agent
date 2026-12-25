# Arquitetura

Como o agente é montado, o que acontece em cada mensagem e por que cada peça existe. As escolhas e o que foi deixado de lado, uma a uma, estão em
[decisoes.md](decisoes.md). As opções que ficaram de fora estão em [alternativas.md](alternativas.md).

## A ideia em uma frase

O modelo conversa. O código decide o que custa dinheiro.

A Dona Maria pode perder dinheiro de dois jeitos: comprar ingredientes para um prato que ela não consegue fazer, ou vender abaixo do custo. Um
prompt bem escrito reduz esses erros, mas não os impede: sob pressa ou insistência, o modelo cede. Por isso as duas decisões passam por
ferramentas que recusam em código, e o modelo fica com o que ele faz bem: conversar, pesquisar e explicar.

## As peças

```mermaid
flowchart TD
    M[Dona Maria] -->|mensagem| H[Hermes Agent]
    H -->|pre_llm_call| E[Evidência: o que ela disse<br/>+ estado vivo na mensagem]
    E --> L[Modelo<br/>SOUL.md + skills + memória do Hermes]
    L -->|web_search / web_extract| W[Internet]
    W -->|post_tool_call| P[(pages.json<br/>páginas abertas)]
    L -->|14 ferramentas| C[Consultant<br/>regras em Python]
    C -->|prova da frase dela| E
    C -->|página aberta?| P
    C -->|grava| S[(state.json<br/>events.jsonl)]
    C -->|recusa| R[(refusals.jsonl)]
    C -->|recusa cautelosa| V[Segunda leitura<br/>modelo da conversa]
    V -->|só um sim levanta| C
    C -->|veredito| J[(verifier.jsonl)]
    L -->|resposta| T[transform_llm_output<br/>link não aberto sai<br/>valor sem origem ganha aviso]
    T --> M
```

| Peça | Arquivo | O que faz | Por que existe |
|---|---|---|---|
| Persona | `SOUL.md` | Quem é o agente, como fala e as seis coisas que nunca faz | Regra que não muda fica no prompt fixo, que o Hermes guarda em cache |
| Procedimentos | `skills/` | Quatro roteiros: conduzir, pesquisar, entrevistar, precificar. As 42 skills que o Hermes traz ficam de fora | Entram no contexto só quando são necessários, e podem evoluir com aprovação |
| Configuração | `config.yaml` | Modelo, lista fechada de ferramentas, memória, aprovação de skills | Tira do agente tudo o que ele não precisa: terminal, arquivos, navegador |
| Adaptador | `plugins/sabor-da-maria/__init__.py` | Liga as regras ao Hermes: ferramentas, três ganchos, `/cardapio` e a chamada ao modelo da segunda leitura | Só ele importa o Hermes. Trocar de agente é trocar este arquivo |
| Regras | `plugins/sabor-da-maria/sabor/` | Despensa, receita, cozinha, compras, preço e prova | Python puro, sem Hermes e sem pacote externo. É o que os 5.280 testes de unidade exercitam |
| Estado | `<perfil>/sabor-da-maria/` | `state.json`, `events.jsonl`, `pages.json`, `refusals.jsonl`, `repeats.jsonl`, `verifier.jsonl` | Fato que custa dinheiro fica em arquivo conferido, e não na memória do modelo |

### Dentro de `sabor/`

| Módulo | Responsabilidade |
|---|---|
| `xlsx.py` | Lê as duas abas da planilha com a biblioteca padrão |
| `pantry.py` | Estoque e custo unitário (`preço pago ÷ quantidade comprada`), e o casamento entre o nome da receita e o da despensa |
| `units.py`, `text.py` | Conversão de medidas, números e dinheiro no formato brasileiro |
| `recipe.py` | Confere cada linha registrada com o texto da página aberta, ou com o que ela contou da receita dela |
| `catalog.py` | O que uma receita pode exigir: equipamento, técnica e os cinco fatos operacionais |
| `evidence.py` | O que ela escreveu em cada conversa, e os valores em reais que têm origem conhecida |
| `proof.py` | Diz se a frase citada prova o que o modelo quer gravar |
| `weighed.py` | Diz se o preço é do quilo e se ela pode comprar menos que isso |
| `verifier.py` | A segunda leitura: monta a pergunta para o modelo da conversa em três recusas cautelosas, e só um "sim" levanta a recusa. Na compra por peso é o contrário: as regras já aceitaram, e ele só pode segurar. Lê também o sim aos gastos da cozinha que veio com mais texto |
| `checks.py` | A recusa com o motivo e o caminho para resolver, e a conferência dos números que o modelo envia |
| `ledger.py` | Lotes de estoque, compra por embalagem ou por peso, sobra e custo do prato |
| `purchases.py` | O que ela já comprou, como fato próprio, e as compras em dúvida |
| `shopping_talk.py` | O que as palavras dela dizem de uma compra: se comprou, quantas, e se é outra ou a mesma |
| `asides.py` | Separa da resposta dela o que não fala da compra, como “quanto sobra dos 80?” |
| `receipts.py` | O que cada compra contada muda na conta, e quando falta perguntar quantas |
| `agreement.py` | A pergunta com o total novo, que fica aberta até ela responder, e a leitura do sim: o que entra na conta sai da pergunta que ela leu |
| `feedback.py` | O que ela pede ou reclama do próprio agente, e o registro para quem mantém |
| `repeats.py` | Acha na resposta um preço perguntado de novo |
| `pricing.py` | Taxa de 10%, preço mínimo, lucro e as opções de preço |
| `overheads.py` | A segunda conta: embalagem, gás e luz por porção, e o consumo médio usado na estimativa |
| `confirm.py` | A pergunta pronta dos gastos da cozinha, e a leitura do sim: só vale para a pergunta inteira, e um sim com mais texto passa também pelo leitor |
| `consultant.py` | Os casos de uso por trás das ferramentas. Toda regra que protege a Dona Maria é aplicada aqui |
| `views.py` | A saída das ferramentas, com os valores já formatados para o modelo copiar |
| `store.py` | Gravação atômica do estado, histórico, páginas, recusas e vereditos da segunda leitura |

A dependência corre em um sentido só: `consultant` usa os outros, e nenhum deles conhece o Hermes.

## O que acontece em uma mensagem

1. **A mensagem chega.** Pelo terminal, Telegram ou WhatsApp. O Hermes monta o contexto: `SOUL.md`, a lista de skills, a memória e o histórico.
2. **`pre_llm_call`.** O plugin relê o histórico e separa o que é dela do que não é: o bloco de estado, o conteúdo de páginas e o resumo que o
   Hermes escreve quando compacta uma conversa longa ficam de fora. Em seguida anexa à mensagem o bloco `<estado_sabor_da_maria>`, com o
   orçamento livre, os pratos, o que se sabe da cozinha e os alertas.
3. **O modelo decide.** Conversa, pesquisa na internet ou chama uma ferramenta do plugin.
4. **`post_tool_call`.** Toda página aberta com `web_extract` é guardada em `pages.json`. Todo valor em reais visto em resultado de ferramenta
   entra na lista de valores conhecidos.
5. **A ferramenta responde.** Ela valida os campos, confere a prova, aplica a regra e grava. Quando recusa, devolve o motivo e o caminho para
   resolver, e anota a recusa. Quando aceita, devolve os valores prontos e as próximas perguntas.
6. **`transform_llm_output`.** O Hermes segura a resposta até esta conferência terminar. Link de página que nunca foi aberta sai do texto. Valor
   em reais que não veio de ferramenta, de página ou dela sai com um aviso visível, e na mensagem seguinte o modelo é instruído a recalcular.

## As quatro etapas do desafio

| Etapa | Como o agente resolve | Regra em código |
|---|---|---|
| 2.1 Receitas reais | `web_search` e `web_extract`, guiados pela skill `pesquisa-receitas` | `recipe_register` só aceita página aberta, e compara linha, quantidade e rendimento com o texto dela |
| 2.2 Restrições | Skill `entrevista-cozinha`: no máximo duas perguntas por mensagem, começando pelo que derruba o prato | `dish_check` lista cada pendência. O catálogo lê o modo de preparo: "asse por 20 minutos" vira "precisa de forno" |
| 2.3 Ingredientes | `dish_check` mostra o que ela tem, o que falta e quanto custa | Compra por embalagem inteira, sobra reaproveitada, orçamento de R$ 80,00 conferido a cada aceite |
| 2.4 CMV e preço | Skill `precificacao-delivery`: custo, taxa, mínimo, opções e a escolha dela | `price_scenarios` faz a conta. O custo sai em uma frase, com o que mais pesa, e a conta item por item vem se ela perguntar. `price_choose` só grava o preço que ela escreveu, ou que ela apontou entre os que viu, como "a do meio" |

## As três regras de desenho

**1. A trava fica no aceite, e não na conversa.** Um roteiro fixo garantiria a ordem das perguntas, mas o desafio pede uma conversa que se adapta.
O modelo pode ir e voltar como quiser. O que ele não consegue é aceitar um prato com pendência: `dish_decide` recusa, e a lista de compras só
existe depois do aceite. Antes de a cozinha estar confirmada, as ferramentas dizem quantos itens faltam, e não quais.

**2. A conta não é do modelo.** Custo, orçamento, preço mínimo e lucro saem de `Decimal` em Python, a partir da planilha. As ferramentas devolvem o
valor já escrito ("R$ 3,72") e a conta por extenso, para o modelo copiar e explicar. O arredondamento é sempre contra o prejuízo: custo por porção e
preço mínimo arredondam para cima.

**3. Ninguém responde por ela.** Confirmar a cozinha, aceitar um prato e escolher o preço exigem um trecho literal de uma mensagem dela. O trecho é
procurado no histórico, e depois `proof.py` confere se a frase inteira diz aquilo: recusa negação, dúvida, outro assunto, número que ela não disse e
fala que ela corrigiu depois. Em três recusas cautelosas, "disse mais do que um sim", "pôs um porém" e o número de bocas dito perto de um limite, o modelo da conversa relê a frase, e só um
"sim" claro levanta a recusa. Erro ou dúvida mantém. O porquê está na
[decisão 21](decisoes.md#21-segunda-leitura-por-modelo-só-onde-as-regras-já-acharam-o-sim).

## Contexto: o que entra no prompt e quando

| Conteúdo | Onde vai | Por quê |
|---|---|---|
| Persona e regras fixas | `SOUL.md`, no prompt de sistema | Não muda, então fica em cache |
| Procedimentos | Skills, carregadas quando o modelo pede | Não ocupam contexto quando não são usadas |
| Saldo, pratos, cozinha, alertas | Bloco de estado, anexado à mensagem dela a cada turno | Muda sempre. Como vai na mensagem, o histórico só cresce e o cache continua valendo |
| Gosto e jeito dela | Memória do Hermes | Texto livre, que não custa dinheiro se estiver errado |
| Conversas antigas | `session_search`, sob demanda | Só quando ela pergunta "o que eu disse aquele dia?" |

O bloco de estado tem no máximo 2.500 caracteres. O modelo é instruído a confiar nele mais do que na própria lembrança.

## O que o agente pode usar

Só cinco grupos de ferramentas, em todos os canais: `sabor` (as 11 do plugin), `web`, `skills`, `memory` e `session_search`. Terminal, arquivos,
navegador, execução de código, delegação, agenda e mensagens para terceiros ficam desligados por duas listas: uma do que pode em cada canal e outra
do que nunca pode em nenhum. O teste de contrato monta a lista final nos 25 canais do Hermes e confere.

O motivo é o risco de uma página maliciosa. O agente lê páginas que ninguém conferiu. Se uma delas trouxer ordens, não há ferramenta perigosa para
acionar, e as que gravam exigem a frase da Dona Maria.

## Limites desta arquitetura

- **Uma cozinha por perfil.** Duas pessoas no mesmo perfil dividem a despensa.
- **A prova é por regras de linguagem.** Elas erram para os dois lados, e a escolha foi errar para o lado de perguntar de novo. É o ponto mais
  frágil do projeto. Em três recusas, um modelo relê a frase e pode levantar a recusa. O que foi feito e o que ficou de fora está em
  [alternativas.md](alternativas.md#5-verificador-por-modelo-para-as-provas).
- **O Hermes muda.** O adaptador depende de três ganchos e do formato do resumo de compactação. O teste de contrato roda contra o Hermes instalado
  e aciona `pre_llm_call` e `transform_llm_output`. Ele não aciona `post_tool_call` nem confere o formato do resumo, que só tem teste de unidade,
  com as marcas copiadas do Hermes `e4daf7d`: se o Hermes mudar esse formato, nenhum teste avisa. A segunda leitura também depende do
  `ctx.llm.complete_structured` do Hermes, e o contrato não a testa.
