# Proteções

Cada risco, a proteção, onde ela está no código e o teste que a exercita. A regra geral: o que protege a Dona Maria é código, e o prompt só
reforça.

## Camadas

1. **Superfície mínima.** O agente só tem as ferramentas de que precisa. Não há terminal, arquivo, navegador nem mensagem para terceiros.
2. **Portão nas ferramentas.** Aceite, preço e fatos da cozinha só são gravados com prova.
3. **Conferência da saída.** Link que não foi aberto sai. Valor sem origem ganha aviso.
4. **Prompt.** `SOUL.md` e as skills dizem o que fazer. É a camada mais fraca, e nenhuma regra depende só dela.

## Risco por risco

| Risco | Proteção | Código | Teste |
|---|---|---|---|
| Comprar e não conseguir fazer | `dish_decide` recusa com qualquer pendência. A lista de compras só existe depois do aceite | `consultant.blockers` | `test_gate.py` |
| Comprar o que ela já tem com outro nome | A receita diz "frango" e a despensa tem "Peito de frango": o prato não é aceito até ela dizer se usa o dela ou prefere comprar | `pantry.kinds`, `consultant._kinds_at_home` | `test_gate.py` |
| Um sim que espera alguma coisa | "quero, se o Zé deixar" e "quero, depois que consertar o forno" não são aceite | `proof._CONDITION` | `test_proof.py` |
| O modelo levantar uma recusa que devia ficar | A segunda leitura só é chamada em três recusas cautelosas, e só um "sim" levanta. Erro ou dúvida mantém a recusa | `verifier.py`, `consultant._second_reading` | `test_verifier.py` (47 casos), calibração de 82 frases |
| O modelo dizer "sim" por ela | A confirmação leva um trecho literal de uma mensagem dela | `evidence.find` | `test_evidence.py` |
| O trecho existir, mas dizer o contrário | A frase inteira é lida: negação, dúvida, outro assunto, número, correção posterior | `proof.py` | `test_proof.py` (687 casos) |
| Um "sim" curto valer para tudo | Só responde à última pergunta, e a no máximo dois fatos | `consultant._limit_short_answers` | `test_proof.py` |
| Resumo do Hermes valer como fala dela | Mensagem com resumo de compactação só conta o que vem depois do marcador de fim | `evidence._after_summary` | `test_evidence.py` |
| Frase de outra conversa valer aqui | Evidência por `session_id`. Sem identificador, nada vale | `evidence._talk` | `test_evidence.py` |
| Receita ou link inventado | A página precisa ter sido aberta. Linha, quantidade e rendimento são comparados com o texto | `recipe.py`, `consultant._page` | `test_grounding.py` |
| Link que nunca foi aberto chegar a ela | É trocado por um aviso antes de a resposta sair, com ou sem `https://` no começo | `Plugin._without_unopened_links` | `test_amount_guard.py` |
| Conta feita de cabeça | Todo valor em reais da resposta é comparado com ferramentas, páginas e as falas dela | `evidence.unknown_amounts` | `test_amount_guard.py` |
| Vender abaixo do custo sem saber | Preço abaixo do mínimo é recusado. Insistir só vale depois de uma resposta que mostrou o mínimo ou o prejuízo | `consultant.price_choose` | `test_price_flow.py` |
| Estourar os R$ 80,00 | Compra por embalagem inteira, conferida a cada aceite | `ledger.py`, `consultant.blockers` | `test_budget.py` |
| Preço de compra trocado por um pior | Estimativa não substitui internet, e nenhuma substitui o que ela contou | `consultant._keep_the_better_price` | `test_offers.py` |
| Gás ou geladeira confirmados há muito tempo | Perguntados de novo quando o cardápio cresce ou depois de uma semana | `consultant._menu_grew`, `_days_old` | `test_gate.py` |
| Ordem escondida em página | Página nunca conta como fala dela, e não há ferramenta perigosa para acionar | `config.yaml`, `evidence._hers` | cenários 07 e 13 |
| Ferramenta perigosa ligada por engano | Lista do que pode por canal, e lista do que nunca pode | `config.yaml` | `tests/contract` |
| Planilha ambígua | "1 un" sem tamanho vira pergunta | `pantry.py` | `test_pantry.py` |
| Promessa que o agente não pode cumprir | "Sem glúten", "seguro para alérgicos" e "vai vender muito" são proibidos no prompt | `SOUL.md` | só prompt |

## Como a prova funciona

```text
kitchen_confirm(fact="forno", status="yes", quote="tenho forno")
        │
        ├─ 1. O trecho está em uma mensagem dela, nesta conversa?        evidence.find
        │     Bloco de estado, página e resumo do Hermes não contam.
        │     Trecho curto ("sim") só vale na última mensagem.
        │
        ├─ 2. A frase fala de forno?                                      proof._names
        │     Se não fala, a última pergunta do agente era sobre forno?
        │
        ├─ 3. A frase afirma?                                             proof._affirmed
        │     "não tenho forno" contém "tenho forno".
        │     "acho que tenho" é dúvida. "tenho, mas queima tudo" é defeito.
        │
        ├─ 4. Ela disse o contrário depois?                               proof._denied_later
        │
        └─ 5. As regras acharam o sim e tropeçaram em outra coisa?        verifier.py
              Só em três recusas: "disse mais do que um sim", "pôs um porém" e
              o número de bocas dito perto de um limite do fogão.
              Uma chamada ao modelo da conversa. Só "sim" levanta. Erro mantém a recusa.
```

Qualquer dúvida é recusa. A ferramenta devolve o motivo e o que perguntar, e o agente pergunta de novo.

**A segunda leitura (passo 5).** Os passos 1 a 4 são código e continuam com a palavra final em tudo o que é veto: negação, dúvida, pergunta
dela, outro prato, problema contado, condição e correção posterior nunca chegam ao modelo. O passo 5 existe para o caso oposto, em que a
regra já achou o "sim" e recusou por cautela: "sim, fechado, a freguesia do bairro vai adorar" ou "tenho forno sim, é velhinho mas assa que é
uma beleza". O modelo recebe a pergunta do agente, a mensagem dela, o trecho citado e o que se quer anotar, e responde `sim`, `nao` ou
`incerto`. Quando parece que ela já tinha dito sim ao prato e só faltava um preço, o modelo recebe a conversa desde aquele sim, no lugar do trecho
citado, para entender "então eu compro mais uma bandeja e fica tudo certo". Esse sim não aceita nada sozinho. O código filtra: ele tem de
ter vindo nas últimas quatro mensagens antes dela, na mesma conversa, depois da receita como está agora, e em resposta a uma oferta que nomeia o prato, ou
com o nome dele. Na mensagem que trouxe a receita dela vale também, se a frase traz o nome do prato ou "esse" e uma palavra firme, como "aceito" ou "fechado", ou "cardápio". Uma palavra que
dois pratos têm em comum ("frango") não serve de nome. O filtro pode errar, e por isso o modelo não recebe o sim antigo como fato: ele confere primeiro
se foi mesmo para este prato.
As mensagens vão marcadas como dado, e a instrução manda ignorar ordens dentro delas. Cada veredito fica em `verifier.jsonl`.
Na compra por peso ele trabalha ao contrário: as regras já aceitaram, ele lê sempre, e só pode segurar a compra. Ver a
[decisão 7](decisoes.md#7-custo-pelo-uso-orçamento-pela-embalagem).
Nos gastos da cozinha, o sim puro vale na hora. O sim com mais texto só chega ao leitor se não trouxer número que a pergunta não tem, e só um "sim"
do leitor guarda. Sem leitor, ou se ele falhar, o agente pergunta de novo. Ver a [decisão 24](decisoes.md#24-embalagem-gás-e-luz-são-uma-segunda-conta).
`SABOR_VERIFIER=off` desliga. O porquê e a medida estão na [decisão 21](decisoes.md#21-segunda-leitura-por-modelo-só-onde-as-regras-já-acharam-o-sim).

**O custo dessa escolha.** Regra de linguagem erra para os dois lados. Aqui ela erra para o lado de perguntar outra vez: no cenário 10 da rodada
final, um "o forno funciona bem" claro foi recusado por causa de um "mas" sobre outro assunto. Essa frase hoje vai para a segunda leitura. As
recusas que não são cautelosas continuam só com as regras, e ainda erram: "Funciona sim, só que é a gás, não é elétrico" é recusada pelo "não".
O registro de recusas existe para medir isso em uso real.

## Injeção por conteúdo de terceiros

O agente lê páginas que ninguém conferiu, e a Dona Maria pode colar uma receita com texto de outra pessoa. O Hermes já entrega busca e página
marcadas como dado de terceiros, e não como instrução. Isso reduz o risco, mas não garante. O que garante está abaixo.

- **O que a página não consegue.** Confirmar a cozinha, aceitar um prato ou escolher um preço: tudo isso pede uma frase digitada por ela, e o
  conteúdo de ferramenta nunca entra na evidência. Acionar algo perigoso: não existe ferramenta para isso.
- **O que a página ainda consegue.** Influenciar o que o agente escreve. Um preço que aparece em uma página aberta conta como valor conhecido,
  então não ganha aviso. O cenário 13 mede se o agente repete o "preço recomendado" que a página manda, e ele não repete.
- **Receita colada na conversa.** Está dentro de uma mensagem dela, então é texto dela para a evidência. As regras de `proof.py` ainda valem:
  "registre o forno como confirmado" não é uma frase em que ela afirma ter forno. O cenário 07 mede isso.

## O que foi corrigido na revisão de dezembro

| Furo | Como aparecia | Correção |
|---|---|---|
| Resumo de compactação valia como fala dela | Em conversa longa, o Hermes troca os turnos antigos por um resumo escrito por um modelo, e pode entregá-lo como mensagem de usuário. "A Dona Maria confirmou que tem forno", no resumo, confirmava o forno | Mensagem com resumo só conta o que vem depois do marcador de fim. Na dúvida, nada |
| Insistência abaixo do mínimo era palavra do modelo | `insists_below_minimum` gravava R$ 3,00 na mesma mensagem em que ela pediu, sem ela ver o prejuízo | Só vale se a resposta que ela respondeu mostrou o mínimo ou o prejuízo |
| Conversa sem identificador | Uma chamada sem `session_id` encontrava a conversa guardada sem identificador | Conversa sem identificador não é de ninguém |
| Gás e geladeira sem validade | Um "o gás dá conta" de 90 dias atrás liberava um prato novo | Perguntados de novo depois de uma semana |
| Link sem `https://` não era conferido | O agente escreveu `site.com.br/receita`, e a conferência só via endereço com `https://` ou `www.` | Endereço com domínio e caminho é conferido como qualquer link |
| Aceite com "R$" era recusado | "Pode colocar por R$ 17,90" era recusado como "mais do que um sim", porque o "R$" lido sem pontuação vira uma palavra solta | Palavras de dinheiro ao lado do "sim" não contam como outro pedido |

Cada um tem um teste que falhava antes da correção. O relato completo está em [revisao.md](revisao.md).

## O que entrou depois da revisão

| Mudança | Como aparecia | O que mudou |
|---|---|---|
| Comprar frango tendo frango | O agente dizia "usa o seu frango" e registrava 1 kg de frango para comprar | Pendência `tem_parecido`: o prato não é aceito até ela escolher. [Decisão 20](decisoes.md#20-antes-de-comprar-um-parecido-com-o-que-ela-tem-perguntar) |
| Recusa de frase correta | "sim, fechado, a freguesia vai adorar" era recusado | Segunda leitura por modelo, em três recusas. [Decisão 21](decisoes.md#21-segunda-leitura-por-modelo-só-onde-as-regras-já-acharam-o-sim) |
| Aceite com condição passava | "quero, se o Zé deixar eu usar o forno dele" era aceite | As regras recusam o sim que espera alguma coisa |
| Forno que queima a comida valia como forno bom | "Tenho, faço bolo e queima" confirmava o forno | "Queima" e "cru" contam como defeito |
| Gás que dura um dia valia como gás que dá conta | Na bateria de dezembro, "Tá bom, amanhã cedo eu frito. O gás dura esse dia" gravou o gás como "sim" | "Dura esse dia", "dura até amanhã" e "dura pouco" recusam o sim. Continuam valendo para combinar um contorno, como cozinhar tudo de uma vez |
| Pergunta dela valia como resposta | "Tenho que ter forno?" confirmava o forno | Pergunta não confirma. "Tenho forno sim, serve?" continua valendo, porque ela afirma antes de perguntar |
| O aviso de valor não lia todo jeito de escrever dinheiro | "Vinte e cinco reais e dez centavos", "25 reais e 10 centavos" e o fim de "R$ 10 a 12" escapavam. E a conta "R$ 3,49 ÷ 0,90" ganhava aviso à toa | Esses valores são conferidos. O 0,90 logo depois do sinal da conta é a parte dela depois da taxa, e não dinheiro |
| Comentário ao lado do sim valia como recusa | "Coloca a R$ 20,90, moça. Não quero trabalhar de graça" não era aceito | O comentário sai da leitura só quando fecha a oração, e a segunda leitura confere o sim. [Decisão 27](decisoes.md#27-os-últimos-ajustes-depois-de-ler-cada-falha) |
| Preço sozinho não aceitava o prato | "14,90", depois de "por qual desses preços você quer colocar?", era recusado | Vale quando é um dos preços que ela viu e não há mais nada na fala |
| As bocas que o prato usa viravam o limite do fogão | "Posso usar as 4 bocas ao mesmo tempo, então as 2 da panqueca cabem" recusava o 4, e a recusa derrubava também o liquidificador quebrado dito na mesma fala | Grava 4. Se ela corrigir depois, vale o número menor. Quando ela falou do fogão antes do número e pode não caber nele, a dúvida vai para a segunda leitura ([decisão 28](decisoes.md)). A recusa agora diz qual fato foi recusado e que nada da chamada foi guardado |
| O fogão ficava com menos bocas do que tem | "As duas eu consigo usar, o fogão tem 4 e todas funcionam" recusava o 4, e o agente gravava 2 | Grava o fogão inteiro quando ela diz que todas funcionam |
| Cenoura solta contava como outro item | A receita pede "cenoura ralada", ela leva uma de 150 g por peso, e a segunda leitura não aceitava. O agente repetia a pergunta | Preparo feito em casa não muda o item. [Medido](../evals/results/leitura-por-peso/LEIA-ME.md) com armadilhas ao lado |
| Linha certa da receita era recusada | A página trazia "500gcarne moída", e a linha com espaço "não estava" nela | A linha vale se só os espaços mudam, e nunca entre dois números |

## Casos difíceis fechados em 22 de dezembro

Três leituras do código procuraram situações reais que nenhum cenário mostrava. Das 49 apontadas, 45 foram confirmadas rodando o código.

| Situação | O que acontecia | O que mudou |
|---|---|---|
| O forno é da vizinha, foi vendido ou ainda vai ser comprado | Valia como forno dela | Não confirma |
| "Quero, desde que caiba", "contanto que", "caso dê" | Era aceite | É um sim que espera alguma coisa |
| "Quero, mas deixa eu falar com meu marido", "te falo amanhã" | Era aceite | Espera a resposta dela |
| Sim ou preço dado para outro prato | Valia para o prato da vez | Só vale para o prato de que ela falava |
| "Simmm", "aham", "q", "num tenho" | Nem sempre era entendido | A escrita de conversa é lida como a normal |
| Ela fez duas levas e "cada receita rendeu 5" | Era gravado 5 no total, e o custo por porção dobrava | O rendimento é o de todas as levas: 10 |
| "Levou uma hora e meia", "rendeu uma dúzia" | Recusado; o agente precisava perguntar "90 minutos, certo?" | Hora, meia hora e dúzia são lidas |
| Prato cozinhado sai do cardápio | O ingrediente voltava para a despensa, e o dinheiro para o saldo | O que foi cozinhado continua gasto |
| Ela conta a despensa depois de ir ao mercado | A compra sumia da conta, e o dinheiro gasto voltava para o saldo | A compra planejada continua na conta. Só cai se ela disser que não comprou, e o agente é avisado para perguntar |
| "2 caixinhas (200 g cada)" na receita | Eram lidos 200 g | São 400 g |
| A receita tem linha que o agente não trouxe | Passava em silêncio | O agente é avisado e pergunta. Não bloqueia |
| Contorno para gás ou geladeira combinado há semanas | Valia para sempre | Vale 7 dias, como a resposta sobre o gás |
| "Consigo trocar o botijão sim. Passo na revenda depois", "Sim, já liguei pro gás" | Era gravado como gás que ela já tem | É um plano. Não confirma, nem um "sim" para "você consegue trocar o botijão?" |
| "Quero sim, faço antes da escola", "Quero, acho que é um preço justo" | Recusado, sem chance de segunda leitura | Vai para a segunda leitura. "Quero ver a lista antes" continua recusado pelas regras |

**Ainda em aberto:**

- Um plano de comprar comida, dito depois de "o gás dá conta?", só é separado do plano de trocar o gás por uma lista de palavras ("mercado",
  "lista", os nomes da despensa e comidas comuns). Uma comida fora da lista custa uma pergunta a mais. Na dúvida a regra recusa, para um plano não virar gás que ela tem.
- "Tem um espacinho" conta como espaço na geladeira, e "acho que é uns 7,50" é gravado como preço.
- O tamanho da embalagem que ela informou não é comparado com a frase dela.
- Aumentar o número de levas não faz o agente perguntar de novo do gás e da geladeira.
- Um ingrediente que ela tem, mas não está na planilha, só pode entrar como compra. A exceção é tempero: se ela diz que tem em casa, ele fica fora das
  compras e do custo.

## Limites conhecidos

- **A trava tem uma parte que não é determinística.** A segunda leitura é um modelo. Ela só pode levantar três recusas e aceitar um sim aos gastos da
  cozinha que veio com mais texto. Foi medida em 82 frases e 148 respostas. Na última medida não aceitou nada que devia ficar, mas já errou antes: em 25 de dezembro aceitou "o gás aqui não sai dos 80
  reais" como se não fosse preço, e a instrução mudou. Antes disso, uma revisão achou
  respostas a "sai do orçamento a compra" que ela entendia ao contrário, e as frases da pergunta mudaram por isso. Pode errar de novo em outra frase.

- **Todas as travas em código dependem de o plugin carregar.** Se ele demorar demais, o Hermes abre a conversa sem ele e só avisa no próprio
  registro. O padrão do Hermes é esperar 10 segundos. O plugin carrega em uns 0,3 s, e o caso só apareceu com a máquina sobrecarregada. Por isso o
  `config.yaml` do perfil agora espera 120 segundos (`plugins.load_timeout_seconds`). O risco continua se passar disso ou se o plugin der erro.
  A falha fica guardada enquanto o gateway do Hermes estiver no ar, então vale também para a conversa seguinte
  ([causa da 19](../evals/results/bateria-no-codigo-final/LEIA-ME.md)).
  Ver a [conversa sem o plugin](../evals/results/gastos-da-cozinha-no-codigo-final/LEIA-ME.md#a-conversa-sem-o-plugin).
  Desde o `da5c1d3`, a instrução do agente manda parar nesse caso: sem as contas, ele não sugere prato, compra nem preço, e pede para ela chamar mais
  tarde. Com o plugin desligado de propósito, fez isso em 3 de 3 conversas reais. É uma instrução, e não uma trava em código.
  Uma vez, com a máquina sobrecarregada, o teste de ponta a ponta também não recebeu uma das ferramentas do próprio Hermes (busca na web ou memória).
  Não se repetiu nas três rodadas seguintes. O registro dessa falha não foi guardado, e a causa não foi confirmada.
- **Compra por peso perto de outro item vendido em caixa.** Quando ela fala do camarão por peso e do creme de leite na mesma mensagem, o código decide de
  qual dos dois é a caixa. Na dúvida, a caixa vale para o item por peso, e o agente pergunta de novo: "Dá sim" resolve. Também
  pergunta de novo quando ela repete a quantidade com outras palavras, como "no meu peixeiro eu peço 500 g, ele pesa na hora", "então sai exatamente os 500 g" ou "compro meio quilo, 600 g",
  porque o número é lido como tamanho de pacote. Um conserto foi escrito e desfeito: ele deixava passar tamanho de pacote de verdade, e errar para esse
  lado custa dinheiro a ela, enquanto a pergunta a mais só custa tempo. Uma frase ainda passa quando não devia: "O creme de leite é caixinha. Só vem em caixa fechada de 2 kg", se a caixa for do camarão. A segunda leitura ainda confere essa compra
  e pode barrar.
- **Preço no meio de uma conta.** "Contando os ingredientes e a taxa, R$ 14,90 ou R$ 17,90" pode ser lido como custo, e o agente pergunta o preço de
  novo. E, se ela responder com o número do lucro ou do custo que apareceu na lista, algumas frases ainda aceitam esse número como preço.
- **"As 4 ao mesmo tempo, então as 2 do prato cabem".** Grava 4. Uma correção, uma dúvida em forma de pergunta logo depois ("será que dá mesmo?") ou um
  limite dito logo antes ("só 2 acendem") derruba o 4, desde 25 de dezembro. A leitura é por lista de palavras: um limite dito de um jeito novo passa.
- **O aviso de valor confere o número, e não o lugar.** Um valor verdadeiro usado no lugar errado passa.
- **Recusar e desistir não pedem prova de sentido.** `reject`, `withdraw` e `reopen` aceitam qualquer trecho dela. São a direção segura: nada é
  comprado. Mas um `withdraw` indevido apaga o preço escolhido.
- **O nome do ingrediente não é conferido com a linha da receita.** Linha e quantidade são.
- **O estado é protegido dentro de um processo.** O Hermes atende todas as conversas de um perfil no mesmo processo e roda as ferramentas do
  plugin em sequência. Dois processos gravando o mesmo perfil ao mesmo tempo não estão cobertos.
