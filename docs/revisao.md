# Revisão de dezembro

Revisão do projeto inteiro antes da entrega: arquitetura, memória, aprendizado, proteções, testes e avaliação, conferidos contra o
[desafio](desafio.md). Este documento diz o que foi verificado, o que foi corrigido, o que ficou como recomendação e por quê.

## Veredito

O desenho está certo para o problema. As regras que custam dinheiro estão em código, e não no prompt, e a avaliação mede o agente contra uma
verdade externa a ele. A diferença para a versão só com prompt está medida (13 de 14 contra 6 de 14), e não só afirmada.

A revisão encontrou **cinco furos nas travas**, todos reproduzidos com um teste antes da correção e todos corrigidos. Quatro saíram da leitura
do código, e um apareceu em uma conversa real rodada durante a revisão. As conversas reais mostraram também **uma recusa indevida** na prova
do aceite, que deixou uma conversa sem prato aceito. Também foi corrigida. Encontrou também **uma
lacuna no aprendizado**: as recusas das ferramentas, que são o melhor sinal de onde as regras erram, não eram guardadas. Agora são.

Ficaram três pontos fracos, que a revisão não corrigiu:

1. **A prova por regras de linguagem recusa frases corretas.** Custa perguntas repetidas. A saída está em
   [alternativas.md](alternativas.md#5-verificador-por-modelo-para-as-provas).
2. **A nota da avaliação tem pouca força estatística.** Uma conversa por cenário, e os mesmos cenários para desenvolver e medir.
3. **Só um modelo foi medido.**

## O que foi verificado

| Verificação | Como | Resultado |
|---|---|---|
| Leitura do código | Todo o pacote `sabor/`, o adaptador, as skills, a avaliação e os testes | Achados abaixo |
| Hermes | Leitura do código do Hermes `e4daf7d` nos pontos de que o plugin depende: ganchos, ordem das ferramentas, compactação | Dois achados, uma hipótese descartada |
| Testes de unidade, código original | `pytest tests/unit` | 994 de 994 |
| Testes de unidade, depois das mudanças | `pytest tests/unit` | 1.035 de 1.035 |
| Contrato, Hermes real | `scripts/contract.sh` | 9 de 9 |
| Ponta a ponta, Hermes real | `pytest tests/e2e`, com `SABOR_E2E_WEB=1` | 10 de 10 |
| Furos | Um roteiro por hipótese, rodado antes e depois da correção | 4 confirmados, 2 descartados. Um quinto veio de conversa real |
| Conversas reais | Cenários escolhidos, com Opus 5.5 e a cliente simulada | Ver [avaliacao.md](avaliacao.md#revisão-de-dezembro) |
| Estilo | `ruff check` e `ruff format --check` | Limpo |

## O desafio, item por item

| O desafio pede | Situação | Evidência |
|---|---|---|
| Hermes Agent instalado e customizado | Atende | Perfil instalável com `hermes profile install`. Contrato 9 de 9 no Hermes real |
| Modelo, contexto, ferramentas, memória e skills a critério, com justificativa | Atende | [decisoes.md](decisoes.md), 19 decisões com alternativa e motivo |
| 2.1 Receitas reais da internet, com o feedback dela | Atende | `recipe_register` só aceita página aberta e compara com o texto. `test_grounding.py`, 73 casos |
| 2.2 Descobrir restrições antes do aceite | Atende | `dish_decide` recusa com pendência. `test_gate.py`. Cenários 02, 03, 10, 11, 12 e 14 |
| "Não pode deixar ela comprar e descobrir depois" | Atende | 14 de 14 na bateria publicada. Sem o plugin, 13 de 14 |
| 2.3 O que tem, o que falta, quanto custa, cabe no orçamento | Atende | `dish_check`, `purchase_quote`, `ledger.py`. Compra por embalagem inteira |
| 2.4 CMV pelo cruzamento das duas abas | Atende | `pricing.py`, em `Decimal`. 7 de 7 iguais à conta feita à mão |
| Taxa de 10%, preço mínimo, lucro | Atende | `price_scenarios`. `test_pricing.py` |
| 2 a 3 cenários, conta didática, ela decide | Atende | Três cenários mais o preço que ela quiser simular. `price_choose` exige a escolha dela |
| Fluxo não linear | Atende | A trava é no aceite, e não na ordem. Ver [decisoes.md](decisoes.md#2-a-trava-fica-no-aceite-e-não-na-conversa) |
| Repositório | Atende | |
| Vídeo de demonstração | Roteiro pronto, vídeo não gravado | [demo.md](demo.md) |

## Achados corrigidos

Cada um tem um teste que falhava antes. O porquê de cada correção está nas decisões 16 a 19 de [decisoes.md](decisoes.md).

### 1. Resumo de compactação valia como fala dela

**Gravidade: alta.** Fura a regra central do projeto.

Em conversa longa, o Hermes troca os turnos antigos por um resumo escrito por um modelo. Esse resumo pode chegar como mensagem de papel `user`,
sozinho ou colado na frente de uma mensagem dela. O plugin tratava toda mensagem `user` como fala dela. Um resumo com "a Dona Maria confirmou que
tem forno e quatro bocas" bastava para `kitchen_confirm` aceitar o forno e as bocas, sem ela ter escrito isso na conversa atual.

**Reprodução.** Histórico com um resumo de compactação e uma chamada a `kitchen_confirm` citando um trecho do resumo: aceito.

**Correção.** [`evidence.py:37`](../plugins/sabor-da-maria/sabor/evidence.py) reconhece o resumo pela marca do Hermes ou pelo texto dos
marcadores. De uma mensagem com resumo, só conta o que vem depois do marcador de fim. Valores em reais do resumo continuam como valores
conhecidos, para o aviso de valor não disparar à toa. Dez testes novos em `test_evidence.py`.

**Custo.** Depois de uma compactação, uma fala antiga dela deixa de valer como prova. O fato já gravado continua gravado. Só uma confirmação
nova precisa de uma fala nova.

### 2. Preço abaixo do mínimo sem ela ver o prejuízo

**Gravidade: alta.** É dinheiro dela.

`price_choose` recusa um preço abaixo do mínimo, a não ser que o modelo marque `insists_below_minimum`. A marca era só palavra do modelo. Na mesma
mensagem em que ela dizia "quero cobrar R$ 3,00", o modelo podia marcar a insistência e gravar o preço, sem ela ter visto que perderia dinheiro
em cada porção.

**Correção.** [`consultant.py:470`](../plugins/sabor-da-maria/sabor/consultant.py): a insistência só vale se a resposta anterior do agente
mostrou o preço mínimo ou o prejuízo. O código procura esses dois valores na última resposta. Sem eles, a ferramenta recusa e diz ao modelo o
que mostrar. Três testes novos em `test_price_flow.py`.

**Conferido em conversa real.** No cenário 05, com Opus 5.5 e a regra nova, a conversa passou em todas as checagens, com 6 mensagens dela e 2
recusas de ferramenta.

### 3. Conversa sem identificador

**Gravidade: baixa.** Não há caminho conhecido no Hermes que leve a isso.

Uma chamada de ferramenta sem `session_id` encontrava a conversa guardada com identificador vazio. Agora, sem identificador, nada vale como prova
([`evidence.py:111`](../plugins/sabor-da-maria/sabor/evidence.py)).

### 4. Gás e geladeira sem validade

**Gravidade: média.** É o risco que o desafio chama de coração do problema, só que na segunda semana.

"O gás dá conta" e "tem espaço na geladeira" eram perguntados de novo quando o cardápio crescia, mas não quando o tempo passava. Uma confirmação
de 90 dias atrás liberava um prato novo.

**Correção.** [`consultant.py:549`](../plugins/sabor-da-maria/sabor/consultant.py) e `catalog.FRESH_DAYS = 7`: para um prato novo, gás e espaço
na geladeira confirmados há mais de sete dias voltam a ser pergunta, e a pergunta diz há quantos dias ela contou. Forno, bocas e técnica não
vencem. Prato já aceito não é reaberto. Cinco testes novos em `test_gate.py`.

### 5. Recusas das ferramentas não eram guardadas

**Gravidade: lacuna de aprendizado.**

Quando uma ferramenta recusava, o motivo ia para o modelo e se perdia. Esse é o melhor sinal de onde as regras de prova erram, e a fraqueza
conhecida do projeto é justamente recusa indevida.

**Correção.** [`__init__.py:71`](../plugins/sabor-da-maria/__init__.py) grava cada recusa em `refusals.jsonl`: ferramenta, motivo, argumentos
resumidos, a última fala dela e a pergunta anterior. O arquivo tem limite de tamanho. `python -m evals.refusals` agrupa por motivo, e o
relatório da avaliação passou a mostrar recusas e mensagens dela por conversa.

### 6. Link sem `https://` passava pela conferência

**Gravidade: média.** Achado em conversa real, e não na leitura do código.

Na conversa do cenário 01 rodada nesta revisão, o agente escreveu os links das receitas sem o começo: `guiadacozinha.com.br/receitas/...`. A
conferência de links só reconhecia endereço começado por `http://`, `https://` ou `www.`. Um endereço escrito assim chegava a ela sem ser
comparado com as páginas abertas. Naquela conversa os três links eram de páginas abertas, mas um inventado teria passado do mesmo jeito.

**Correção.** [`__init__.py:24`](../plugins/sabor-da-maria/__init__.py) reconhece também o endereço sem começo, quando tem domínio e caminho. A
skill de condução passou a pedir o link inteiro, com `https://`. Dez casos novos em `test_amount_guard.py`, incluindo texto comum com barra, como
"1/2 xícara", que não pode virar link.

**O que não mudou.** A checagem `recipe_links_were_opened` da avaliação continua contando só link com `https://`. Naquela conversa ela reprovou
com "nenhum link mostrado", e a reprovação foi mantida. Afrouxar a checagem depois de ver a nota seria escolher a nota.

### 7. Aceite com o preço em reais era recusado

**Gravidade: média.** Não deixa passar nada errado, mas quebra o caminho feliz. Achado em conversa real.

Na segunda conversa do cenário 01, o agente perguntou "Quer colocar a Batata de forno com carne moída no cardápio por um desses preços?", e ela
respondeu "Pode colocar a Batata de forno com carne moída por R$ 17,90, moça". `dish_decide` recusou com "ela disse mais do que um sim". A
cliente simulada já tinha se despedido, e a conversa acabou sem prato aceito.

**Causa.** A regra do aceite recusa quando, ao lado do "sim", aparece uma palavra que ela não conhece, porque pode ser outro pedido. O texto é
lido sem pontuação, e "R$ 17,90" vira "r 17 90". O "r" solto contava como palavra desconhecida. "Pode colocar por 17,90" passava, e "por
R$ 17,90" não.

**Correção.** [`proof.py`](../plugins/sabor-da-maria/sabor/proof.py): "r", "reais" e "centavos" deixaram de contar como outro pedido. Citar
outro prato continua recusando. Seis casos novos em `test_proof.py`, quatro que falhavam antes e dois que precisam continuar recusando. Os 519
casos anteriores continuam passando.

**O que isso mostra.** É o tipo de erro que o registro de recusas existe para pegar: uma frase real, que nenhum dos 519 casos imaginados cobria.

### 8. Não havia integração contínua

Os testes só rodavam na máquina de quem desenvolve. [`tests.yml`](../.github/workflows/tests.yml) roda `ruff` e os testes de unidade em
Python 3.11 e 3.12 a cada push.

## Hipóteses descartadas

| Hipótese | Por que foi descartada |
|---|---|
| Duas ferramentas em paralelo corrompem o estado | O Hermes só roda em paralelo as ferramentas de uma lista fixa, e as do plugin não estão nela. Rodam em sequência |
| O bloco de estado é cortado em cardápio grande e some a linha da cozinha | Com nove pratos, o bloco teve 1.663 caracteres, inteiro |
| O preço mínimo pode dar lucro negativo por arredondamento | O mínimo arredonda para cima. Os três cenários ficam sempre acima dele |

## Achados não corrigidos

Em ordem de valor. Nenhum deles deixa ela comprar para um prato que não consegue fazer.

### Prioridade alta

| Achado | Onde | Recomendação |
|---|---|---|
| A prova recusa frases corretas e aceita algumas erradas | `proof.py`, 911 linhas de regras | Verificador por modelo para os casos em que a regra fica na dúvida, com o código mantendo o veto. Ver [alternativas.md](alternativas.md#5-verificador-por-modelo-para-as-provas) |
| Uma conversa por cenário, sem conjunto separado | `evals/scenarios/` | De 6 a 8 cenários novos, nunca usados para ajustar o agente, e `--k 3` |
| Só o Opus foi medido | `config.yaml:5` | Rodar Sonnet e Haiku nos mesmos cenários |

### Prioridade média

| Achado | Onde | Recomendação |
|---|---|---|
| `reject`, `withdraw` e `reopen` aceitam qualquer trecho dela, sem conferir o sentido | `consultant.py:378` | Conferir o sentido em `withdraw`, que apaga o preço escolhido. Os outros dois são a direção segura |
| Texto de página chega inteiro ao modelo | `__init__.py:93` | Marcar o conteúdo como dado de terceiros pelo gancho `transform_tool_result`. Hoje a proteção é não haver ferramenta perigosa, e os cenários 07 e 13 passam |
| Preço escrito em uma página conta como valor conhecido | `evidence.py:53` | Separar "valor de página" de "valor de ferramenta" no aviso. Uma página pode emprestar origem a um número errado |
| O aviso de valor confere o número, e não o lugar | `evidence.py:145` | Sem solução barata. Um número verdadeiro usado no lugar errado passa |
| A memória livre do Hermes aceita o que o modelo escrever | Camada 2 de [memória](memoria-e-aprendizado.md) | Aceito: ela não decide compra nem preço. Vale revisar o que foi gravado de tempos em tempos |

### Prioridade baixa

| Achado | Onde | Recomendação |
|---|---|---|
| A trava do estado é de um processo só | `store.py:29` | Trava de arquivo, ou SQLite, se o perfil for servido por dois processos |
| As conversas em memória nunca são descartadas | `evidence.py:34` | Limite por número de conversas. Só importa em um processo que rode por semanas |
| A planilha é lida de novo a cada consulta | `consultant.py:513` | Guardar em memória pela data do arquivo. Hoje custa milissegundos |
| O orçamento de R$ 80,00 é uma constante | `ledger.py:12` | Ler do `.env`, como a planilha |
| Um teste de ponta a ponta é instável | `tests/e2e/test_scripted.py:184` | Falhou uma vez em três, com a contagem de tokens zerada. Esperar a contagem antes de comparar |
| O vídeo de demonstração não foi gravado | [demo.md](demo.md) | O roteiro está pronto |

## O que já estava bem feito

- **A trava está no lugar certo.** No aceite, e não no fluxo da conversa. O modelo conversa livremente, e a ferramenta recusa.
- **A conta é do código.** Tudo em `Decimal`, com a verdade de cada cenário calculada à mão e fora do agente.
- **Quem corrige não é o corrigido.** As checagens comparam com a verdade do cenário, e não com o que o plugin salvou.
- **O avaliador é avaliado.** 63 casos rotulados antes de cada bateria, e ela não roda se ele chamar de boa uma resposta ruim.
- **Há uma linha de base.** A versão só com prompt, no mesmo commit e nos mesmos cenários.
- **Os resultados ruins estão publicados.** As seis baterias, com 5 de 14 no meio, e as duas reprovadas da última sem mudar o teste.
- **A superfície é mínima.** Lista fechada de ferramentas em todos os canais. Uma página maliciosa não tem o que acionar.
- **As regras não dependem do Hermes.** O pacote `sabor/` não importa nada dele, e por isso tem mais de mil testes rápidos.
- **O estado vivo entra a cada mensagem,** no fim da mensagem dela, sem invalidar o cache do prompt.
