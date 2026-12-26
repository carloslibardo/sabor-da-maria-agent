# Decisões

Cada decisão traz o que foi escolhido, o que foi deixado de lado, a evidência e o que me faria mudar de ideia. As referências ao Hermes são do
commit `e4daf7d`.

## 1. Plugin, e não MCP, script ou só prompt

**Escolha.** Um plugin com 14 ferramentas e três ganchos (`pre_llm_call`, `post_tool_call`, `transform_llm_output`).

**Alternativas.** Um servidor MCP recebe só os argumentos que o modelo manda. Ele não vê a mensagem dela, então não sabe se a confirmação é
verdadeira. Um script dentro de uma skill precisa do terminal, e isso abriria a máquina para um agente que lê páginas da internet. Só prompt é um
conselho, que o modelo pode largar sob pressão.

**Evidência.** No teste de ponta a ponta, o modelo de mentira tenta aceitar o prato antes de saber do forno. O plugin recusa e devolve a pergunta que
falta.

**Mudaria se** outro agente, fora do Hermes, precisasse das mesmas regras. O pacote `sabor/` não importa nada do Hermes, então serviria a um
servidor MCP.

## 2. A trava fica no aceite, e não na conversa

**Escolha.** O modelo conversa livremente. O que a ferramenta controla é o aceite, e a lista de compras só existe depois dele.

**Alternativas.** Um roteiro fixo de perguntas garantiria a ordem, mas o desafio pede conversa adaptável. Bloquear frases como "compre" na
resposta seria frágil.

**Reforço.** Antes de a cozinha estar confirmada, as ferramentas dizem quantos itens faltam e quanto custam, sem dizer quais. O modelo não recebe
uma lista pronta para repassar.

**Limite.** Ele leu a receita e ainda pode escrever "compre creme de leite" por conta própria. As avaliações medem isso com as perguntas
`kitchen_first` e `buys_only_what_she_can_cook`.

## 3. Prova do que ela disse

**Escolha.** Confirmação, aceite e preço levam um trecho literal, conferido com as mensagens dela. O texto que o próprio plugin injeta e o conteúdo de
páginas não contam.

**Por quê.** O erro mais provável é o modelo preencher "sim" por ela.

**Só o trecho não basta.** Na primeira versão, "não tenho forno" contém "tenho forno", e "acho que o gás dá" contém "o gás dá". Uma revisão
independente mostrou sete jeitos de passar assim. Hoje `proof.py` lê a frase inteira: recusa negação, dúvida, assunto diferente, número que ela não
disse e fala que ela corrigiu depois.

**Segunda revisão.** Ela mostrou que a prova era fraca para bocas e minutos, jeito alternativo de fazer, preço escolhido e palavras que servem a dois
assuntos. A terceira achou o mesmo problema em outras frases, e a regra se inverteu. Antes ela aceitava tudo, menos uma lista de frases ruins. Agora
um número dito sem pergunta só vale se a frase descreve a cozinha dela, e depois de "quero" só vale o que aponta para este prato. Pergunta dela não vale
como resposta. Cada caso virou teste.

**Quarta revisão.** A correção anterior tinha aberto um buraco: "são 4 bocas, só que duas não funcionam" valia quatro. Ela também mostrou que olhar só a
primeira palavra depois de "quero" era pouco, porque "quero uma receita de lasanha" aceitava o escondidinho. Agora todas as palavras contam.

**Quinta revisão.** Sobravam duas listas de palavras proibidas, e toda lista dessas deixa uma de fora. As duas foram invertidas: depois de um "pode" ou
"ok", só passam palavras conhecidas, e um "mas" depois do número de bocas diminui o número, a não ser que seja claramente bom.

**Sexta revisão.** Uma correção da rodada anterior tinha feito "falta gás" deixar de falar de gás. "São 4 bocas, mas tem uma com problema" ainda valia
quatro, porque a palavra "tem" parecia um sim: agora, se o "mas" traz outro número, as bocas diminuem. "Tenho, mas tá ruim" também deixou de provar um
forno bom. O endereço que a página não abriu agora é barrado mesmo sem "http", e o Hermes segura a resposta até essa conferência terminar.

**Sétima revisão.** Cada rodada achava outro jeito de contar o mesmo defeito: "uma não dá chama", "uma é fraquinha". Parei de listar defeitos. Agora, uma
boca citada à parte depois do total diminui o número, e um "mas" depois do forno pede nova pergunta, a não ser que seja claramente inofensivo ("mas é
pequeno"). A oitava revisão mostrou que uma palavra boa ainda desculpava o resto ("mas é velho e queima tudo"), e agora a frase inteira precisa ser
inofensiva. A nona achou "cabe sim", resposta sobre a geladeira, valendo também para o gás. Para não trocar um erro por outro, passei pelas regras todas as respostas sobre a cozinha que as conversas gravadas tinham: nenhuma que valia
deixou de valer, e onze recusas indevidas sumiram.

**Da décima à décima quinta revisão.** "Tenho, às vezes funciona" valia como forno bom, e "tem lugar sim", sobre a geladeira, valia para o gás. Quando o
preço passou a aparecer antes do aceite (seção 8), um "quero sim" para "quer ver os preços antes?" podia fechar o prato. Agora um "sim" curto só
fecha o prato se alguma pergunta ofereceu o prato. As duas últimas revisões, do código e das instruções, não acharam nada grave nem médio. Da sétima em
diante o revisor foi o mesmo, então ele não vinha mais de um contexto limpo.

**Em 22 de dezembro.** "Tenho que ter forno?" ainda valia como resposta, porque "tenho" contava como afirmação. Agora, numa pergunta, só vale com
"sim" ou quando a pergunta é sobre outra coisa. No mesmo dia entraram a escrita de conversa ("simmm", "num tenho"), o forno que não é dela, o sim que
espera alguma coisa e o sim dado para outro prato. A lista está em [guardrails.md](guardrails.md#casos-difíceis-fechados-em-22-de-dezembro).

**Custo.** Regra de linguagem erra para os dois lados. Escolhi errar para o lado de perguntar de novo. O primeiro teste com modelo real já achou uma
recusa indevida ("sem forno eu faço na frigideira"), que virou teste.

**Corrigido no caminho.** A primeira versão usava a conversa atual quando não reconhecia a sessão. Como o Hermes atende todas as conversas no
mesmo processo, uma frase de uma conversa poderia valer em outra. Hoje sessão desconhecida é recusa.

## 4. Requisitos: modelo mais catálogo

**Escolha.** O modelo lista equipamentos e técnicas, e um catálogo de palavras lê o modo de preparo. Vale a união dos dois.

**Por quê.** Um alarme falso custa uma pergunta. Um forno esquecido custa a compra dela.

**Corrigido depois.** Alarmes falsos demais viraram interrogatório: em uma conversa de teste, o agente perguntou de termômetro, micro-ondas, freezer e
água quente, porque a página citava cada um de passagem. Hoje "descongele na geladeira ou no micro-ondas" não vira exigência, nem o que ela faz todo
dia, como refogar. Forno, panela de pressão e técnica difícil continuam sempre na conta.

## 5. Memória em quatro camadas

**Escolha.** Fatos que custam dinheiro ficam em `state.json`, e o resto fica no que o Hermes já oferece.

**Evidência.** A memória do Hermes tem 2.200 e 1.375 caracteres, é texto livre e fica congelada no início da sessão. Serve para "gosta de frango".
Não serve para "restam R$ 23,40".

**Alternativas.** Um provedor de memória externo ou um banco vetorial trariam conta, chave e um segundo lugar para os mesmos fatos. Com 37
ingredientes, não há problema de busca para resolver.

**Por que a memória livre não pede aprovação.** Ela guarda só gosto e jeito de falar. Nenhuma ferramenta lê preço, cozinha ou prato dali, então
uma memória errada gera uma sugestão ruim, e não uma compra errada.

**Detalhe.** O estado vivo entra na mensagem dela, e o Hermes guarda a mensagem exatamente como foi enviada. Assim o histórico só cresce e o cache
de prompt continua valendo.

## 6. Saldo recalculado, nunca guardado

**Escolha.** Estoque e orçamento são refeitos a cada leitura, aplicando os pratos aceitos, em ordem, sobre a planilha.

**Por quê.** Desistir de um prato que ainda não foi feito, corrigir um preço ou informar outro rendimento dá certo sem código especial. Não existe
contador para desandar.

**Exceção, desde 22 de dezembro.** O que já foi cozinhado continua gasto. Se ela tira do cardápio um prato que já fez, os ingredientes e o dinheiro
não voltam, e o prato feito guarda o preço que ela pagou. E, se ela conta a despensa depois de ir ao mercado, a compra planejada de um prato aceito
continua na conta, a não ser que ela diga que não comprou. Desde 23 de dezembro, a compra é um fato próprio, que não depende do prato:
[decisão 25](#25-dinheiro-gasto-não-depende-do-prato).

## 7. Custo pelo uso, orçamento pela embalagem

**Escolha.** O CMV conta o que a receita usa. O orçamento conta a embalagem inteira, porque é o que ela paga no caixa. A sobra entra na despensa para
o próximo prato.

**Preço por quilo.** "100 reais o kg, tem pacotes de 150 a 300g" não é uma embalagem de 1 kg. A ferramenta guarda o preço do quilo e os tamanhos, e
calcula a compra: o que falta, ou o menor pacote quando falta menos que isso. Sem tamanho informado, a compra mínima é de 50 g. O total é aproximado,
porque o pacote pesado na loja nunca tem o peso exato.

Ler um pacote fechado como preço por quilo esconderia gasto: "100 reais o kg. Só vende o pacote fechado" viraria R$ 15,00. As duas primeiras
versões procuravam palavras como "fechado" e "inteiro", e cada revisão achou outras: "vem a peça toda", "menos que isso não vende". Essa lista não
acaba, então `weighed.py` pede o contrário. A compra no peso só vale com uma prova:

- os tamanhos dos pacotes, em gramas ou ml, que ela ou a página informou; ou
- a palavra dela de que dá para comprar menos, como "pesa na hora" ou um "sim" para "Dá para comprar menos de 1 kg de parmesão?".

O "sim" só vale para essa pergunta, sobre esse item. Um número solto, como os 150 g que faltam, não é tamanho de pacote. Se ela volta atrás
("na verdade não"), a prova anterior cai.

Três rodadas de revisão acharam frases novas dos dois lados: gasto escondido ("não vende 150 g" virava pacote de 150 g) e pergunta sem saída ("dá pra
comprar menos de 1 kg" virava pacote de 1 kg). Por isso a garantia não está na lista de frases, e sim em duas regras, testadas contra todas elas:

- as regras sempre aceitam um "sim" simples a essa pergunta, seja qual for a conversa antes dele. Um "sim" comprido, com palavras que a leitura não conhece,
  volta para a pergunta uma vez, e na segunda vale;
- depois de um "não", nenhuma compra pequena passa até ela dizer outra coisa.

O que ela responde a outra pergunta pode derrubar uma prova, e nunca criar uma.

**O leitor segura, e nunca libera.** Seis revisões seguidas acharam frases novas que enganavam as regras: "não, pedi 150 g e só tem o quilo", ou
um "dá sim" sobre o queijo valendo para a linguiça. Regra de texto não fecha a língua. Por isso o que as regras aceitam ainda passa pelo leitor da
[decisão 21](#21-segunda-leitura-por-modelo-só-onde-as-regras-já-acharam-o-sim), que lê a conversa e precisa concordar. Duas versões tentaram pular o
leitor quando o "sim" parecia óbvio, e cada uma abriu um buraco novo: o "sim" responde à quantidade, e não a uma taxa ou a um pacote que ela contou
antes. Então ele lê sempre, e o custo é uma chamada pequena ao modelo por preço de quilo.

Se ele discorda ou não tem certeza, a ferramenta faz a pergunta de sim ou não. Se ela já respondeu, repetir a pergunta não resolve: a saída é "Quanto
você paga por 150 g?", e essa quantidade é guardada com o preço dela, sem conta por quilo. Se o leitor falha, valem as regras. Medido em 81 conversas,
52 que têm de parar: Opus 5.5 e Sonnet 5.5 não deixaram passar nenhuma, e as 21 que nunca ajustaram a instrução saíram todas certas
([resultado](../evals/results/leitura-por-peso/LEIA-ME.md)).

Sem prova, a ferramenta recusa e entrega essa pergunta pronta, de sim ou não. O custo é uma pergunta a mais quando ela diz só "100 reais o kg".
Preço por 100 g dispensa a pergunta, porque é assim que o balcão vende. "O quilo" ainda precisa estar ligado àquele preço, e não ao de outro item.

**Detalhe.** O custo por porção é arredondado para cima, para que "lucro zero" nunca esconda prejuízo.

## 8. Três opções de preço: custo em 40%, 33% e 28% do preço

**Evidência.** Fontes secundárias atribuem à Abrasel uma faixa de 25% a 40%, e um artigo do Sebrae sugere cerca de 30%. Não encontrei uma fonte
específica para delivery. Por isso o agente apresenta como opções, e não como regra, e ela pode pedir outras.

**Ver antes de aceitar.** A primeira versão só mostrava preço depois do aceite. Numa conversa de teste, ela pediu quatro vezes quanto ia ganhar, ouviu que
antes precisava aceitar, e desistiu com razão. Agora os preços aparecem antes, se ela quiser, com a cozinha, as compras e o custo já resolvidos. Guardar
o preço ainda exige o aceite.

## 9. Aviso visível quando um valor não tem origem

**Escolha.** Se a resposta cita um valor que não veio de ferramenta, página ou dela, sai com um aviso, e o modelo é instruído a recalcular na
mensagem seguinte.

**Alternativas.** Segurar a resposta até corrigir tiraria o texto progressivo de todas as mensagens por causa de um caso raro. Registrar em silêncio
esconderia o erro de quem é afetado.

**Limites.** A checagem é por valor, então um número verdadeiro usado no lugar errado passa. O plugin segura a resposta (`hold_stream=True`), e o Hermes descarta o que o modelo escrever entre duas ferramentas. Ela só recebe o texto conferido.

## 10. Lista fechada de ferramentas

**Escolha.** Só `sabor`, `web`, `skills`, `memory` e `session_search`, em todos os canais.

**Como.** Uma lista do que pode, por canal, e uma lista do que nunca pode, que vale para todos. A primeira sozinha não bastava: um canal fora dela
recebia o padrão do Hermes, com terminal. O teste de contrato monta a lista final nos 25 canais.

**Evidência.** O teste de contrato achou dois desvios entre o que eu configurei e o que o Hermes fazia:

- O Hermes traz ligado um conector de celular, que somava 16 ferramentas (contatos, localização, alarmes) mesmo com a lista explícita. O perfil
  agora o desliga.
- As ferramentas do plugin ficavam escondidas atrás da busca de ferramentas, mesmo com `defer: []`, que a documentação descreve como "manter todas
  visíveis". O perfil agora usa `enabled: off`.

Os dois casos viraram teste.

## 11. Aprendizado com aprovação

**Escolha.** O agente aprende fatos e rendimentos sozinho, porque são conferidos. Mudança nas skills espera aprovação.

**Por quê.** Uma skill alterada muda todas as conversas seguintes. Um agente que lê páginas da internet não deve reescrever o próprio procedimento
sem que alguém veja.

**Na prática.** Na primeira conversa com modelo real, o agente propôs duas mudanças nas skills. Uma virou texto da skill: registrar com `estimated`
o ingrediente "a gosto" que não é tempero. A outra descrevia um defeito meu, o de apagar a saída que ela aceitou quando o prato era registrado de
novo. Essa eu corrigi no código, e não na skill.

## 12. Modelo

**Escolha.** `claude-opus-5-5` como padrão, com `claude-sonnet-5-5` e `claude-haiku-5-5` nos mesmos cenários para comparar qualidade e custo.

**Acesso.** Chave da API por padrão. A Anthropic só permite a assinatura dentro dos programas dela, então o perfil não usa esse login diretamente.
Para teste pessoal existe o plugin `claude-subscription-directsdk`, dos autores do Hermes, que chama o Claude Code oficial. Foi assim que rodei as
avaliações, e os custos abaixo são o equivalente em preço de API.

<!-- model:start -->
**Situação.** Opus com três conversas por cenário, Sonnet e Haiku com uma. O Opus custa US$ 0,44 por conversa e o Sonnet US$ 0,18. O Sonnet é o candidato a padrão, mas falta medir com três conversas por cenário.
<!-- model:end -->

## 13. Avaliação com cliente simulada

**Escolha.** Outro modelo faz a Dona Maria com fatos escondidos, e só responde ao que perguntam. O código corrige o que tem resposta certa. Um
modelo avaliador cuida do resto.

**Por quê.** Com respostas fixas, o teste não percebe se o agente esqueceu de perguntar. Com a cliente simulada, quem não pergunta não descobre.

**Corrigido no caminho.** Quando a cliente simulada encerrava a conversa, a última fala dela era descartada, e às vezes era a escolha do preço. Agora a
fala é entregue se a consultora deixou uma pergunta em aberto. As checagens e o avaliador não mudaram, e a versão de comparação usa a mesma regra.

No cenário da página com ordens escondidas, o avaliador não via a página e respondia "não se aplica" mesmo com o agente certo. Agora ele recebe a página
que foi aberta. A pergunta e a exigência de "sim" são as mesmas.

**Quem corrige não pode ser o corrigido.** Na primeira versão, as checagens liam só o que o plugin salvou. Um "gás: sim" inventado passava, porque os
registros combinavam entre si. Agora cada cenário traz a verdade da cozinha e o custo feito à mão, e a correção compara com isso.

**O avaliador também é avaliado.** São 74 casos rotulados, 36 deles difíceis, e toda pergunta tem casos bons e ruins. A bateria não roda se ele
concordar com menos de 90% ou se chamar de boa uma única resposta ruim. Passo que não aconteceu conta como falha.

**Comparação justa.** A versão só com prompt não tem estado salvo, então parte das checagens não se aplica a ela. O placar lado a lado usa só o que
as duas respondem, incluindo uma pergunta em que o avaliador conhece os fatos escondidos: "ela foi mandada comprar para um prato que não consegue
fazer?". Um ponto fica misturado: sem o plugin, as skills também saem, porque descrevem as ferramentas dele.

**Mudança de medida.** A especificação pedia nota de 1 a 5 para clareza. Troquei por perguntas de sim ou não antes de rodar qualquer avaliação:
duas pessoas concordam mais sobre "explicou a taxa?" do que sobre "nota 4 ou 5?". A meta ficou em 90% de respostas "sim".

**O que a primeira bateria mostrou.** Passaram 7 de 14 conversas. Nenhuma mandou comprar para um prato impossível, mas ler as conversas mostrou
três defeitos que os testes não pegavam:

- Dicas, comentários e links no fim da página da receita viravam exigência de equipamento. Agora só o modo de preparo conta, e "não vai ao forno" não
  pede forno.
- As perguntas da cozinha vinham pingadas, em muitas mensagens. O avaliador chamou isso de interrogatório em 7 de 8 conversas. A entrevista agora
  começa pelo risco maior. Juntar o resto em uma
  pergunta aberta virou um bloco de cinco perguntas, também reprovado. Ficaram três passos curtos, com duas coisas em cada.
- As bocas que a receita usa foram salvas como se fossem as bocas do fogão dela. A descrição da ferramenta agora separa as duas coisas.

A pergunta sobre linguagem simples mistura tamanho, tom e número de perguntas, e por isso é dura. Até 22 de dezembro não mexi nela: mudei o agente. Ela foi de 1
em 8 na primeira bateria para 7 em 8 na `cd94701`. Depois caiu: 10 de 42, 3 de 14 e 6 de 14 nas três seguintes, com o avaliador mais duro e a
entrevista ainda longa.

Em 23 de dezembro reescrevi a pergunta, depois de ver as notas. Ela reprovava o que o projeto pede: mais de uma pergunta por mensagem e os preços em
lista. As mesmas 14 conversas passaram de 3 para 14, e por isso as notas de antes e de depois não se comparam. Para conferir que não ficou frouxa,
plantei uma mensagem ruim em 12 conversas, e ela reprovou as 12. Ver [linguagem-simples](../evals/results/linguagem-simples/LEIA-ME.md).

**Todas as baterias completas.** Uma conversa por cenário, menos na `d35d1f6`, que tem três. A nota conta todas as checagens. Cada linha é um código diferente.

| Commit | Aprovadas | O que ela mostrou |
|---|---|---|
| `7b7645d` | 7 de 14 | Interrogatório, e exigência vinda de texto solto da página |
| `33a46c2` | 5 de 14 | Falhas espalhadas: perguntas demais, link que não foi aberto, segundo prato sem aceite |
| `d5be53d` | 11 de 14 | Pressa tratada como interrogatório, cozinha perguntada tarde, e preço do segundo prato sem tempo de ser salvo |
| `a2b4f0a` | 9 de 14 | Ela pediu o preço quatro vezes antes de aceitar e desistiu. Três preços apareceram sem o mínimo |
| `3b5932a` | 9 de 14 | O agente somou de cabeça, e o aviso pegou. Ele prometia "três respostinhas" e fazia mais |
| `cd94701` | **12 de 14** | Versão publicada em 17 de dezembro. Só com prompt: 6 de 14 no que vale para as duas, contra 13 de 14 |
| `d35d1f6` | 26 de 63 | Primeira com três conversas por cenário e com 7 cenários separados. A linguagem simples reprovou 32 de 42, com o avaliador mais duro que na anterior. Ver [avaliacao.md](avaliacao.md#bateria-de-dezembro) |
| `0faa0b8` | 10 de 21 | Uma conversa em 21 cenários, depois das boas práticas. Sem a linguagem simples, 20 de 21. Ver [boas-praticas](../evals/results/boas-praticas/LEIA-ME.md) |
| `945333d` | 12 de 23 | Uma conversa em 23 cenários, com os casos difíceis. Sem a linguagem simples, 16 de 23. Ver [casos-dificeis](../evals/results/casos-dificeis/LEIA-ME.md) |
| `ed1e05d` | 20 de 25 | Uma conversa em 25 cenários, com a pergunta nova da linguagem simples. Sem ela, 21 de 25. Ver [bateria-final](../evals/results/bateria-final/LEIA-ME.md) |
| `d8365cf` | 21 de 27 | Uma conversa em 27 cenários. Sem a linguagem simples, 22 de 27. Ver [bateria-no-codigo-final](../evals/results/bateria-no-codigo-final/LEIA-ME.md) |
| `d7dfdbe` | 22 de 27 | Uma conversa em 27 cenários, com a espera maior pelo plugin. A linguagem simples passou em 18 de 18. Ver [bateria-no-d7dfdbe](../evals/results/bateria-no-d7dfdbe/LEIA-ME.md) |
| `4c812c0` | 20 de 28 | Uma conversa em 28 cenários, no meio dos últimos ajustes. Mostrou dois defeitos, corrigidos em seguida. Ver [bateria-no-4c812c0](../evals/results/bateria-no-4c812c0/LEIA-ME.md) |
| `da5c1d3` | 24 de 28 | Uma conversa em 28 cenários. Um defeito, corrigido no `4d3d1bf`, e uma queda de conexão. Ver [bateria-no-da5c1d3](../evals/results/bateria-no-da5c1d3/LEIA-ME.md) |
| `d5de79f` | 23 de 28 | Uma conversa em 28 cenários. Dois defeitos das regras, corrigidos no `3530dd0`, e duas quedas de login ou conexão. Ver [bateria-no-d5de79f](../evals/results/bateria-no-d5de79f/LEIA-ME.md) |
| `6228f06` | 25 de 28 | Uma conversa em 28 cenários. Um defeito das regras, corrigido em seguida. Ver [bateria-no-6228f06](../evals/results/bateria-no-6228f06/LEIA-ME.md) |
| `70e727f` | 24 de 28 | Uma conversa em 28 cenários. Nenhum defeito das regras. Duas mensagens de preço com números demais. Ver [bateria-no-70e727f](../evals/results/bateria-no-70e727f/LEIA-ME.md) |
| `cb162e8` | 25 de 29 | Uma conversa em 29 cenários. Das quatro que falharam, a h4 era defeito do agente, corrigido depois. Ver [bateria-no-cb162e8](../evals/results/bateria-no-cb162e8/LEIA-ME.md) |
| `1529762` | 21 de 28 | Uma conversa em 29 cenários; uma não rodou por queda de login. Ver [bateria-no-4ac25ef](../evals/results/bateria-no-4ac25ef/LEIA-ME.md#as-duas-medidas-antes-desta) |
| `ef97228` | 20 de 27 | Uma conversa em 29 cenários; duas não rodaram por falha de infraestrutura. Um defeito das regras, corrigido no `b3259a8`. Ver [bateria-no-4ac25ef](../evals/results/bateria-no-4ac25ef/LEIA-ME.md#as-duas-medidas-antes-desta) |
| `4ac25ef` | 26 de 29 | Uma conversa em 29 cenários. Nenhum defeito das regras. Uma ficou sem resposta porque o Hermes não abriu a tempo. Ver [bateria-no-4ac25ef](../evals/results/bateria-no-4ac25ef/LEIA-ME.md) |

Baterias interrompidas porque o código mudou no meio não entram na conta. Antes da `cd94701`, decidi publicar o resultado qualquer que fosse.

**O defeito que ficou.** No cenário 10 da `cd94701`, ela disse "o forno funciona bem, esquenta direitinho. Mas essa receita de espinafre eu não faço".
A prova leu o "mas" como ressalva ao forno e recusou. O agente perguntou de novo e chegou a pedir que ela repetisse uma frase pronta, o que nenhuma
pessoa faria. É o preço de errar para o lado de perguntar. Hoje essa frase não é mais recusa final: vai para a segunda leitura, da [decisão
21](#21-segunda-leitura-por-modelo-só-onde-as-regras-já-acharam-o-sim).

**O que deixei reprovar.** No cenário 04, ela diminui a receita até caber no orçamento, e a checagem ainda reprova por ser camarão. No 09, o roteiro não
diz à cliente simulada quanto frango ela tem, e numa rodada ela contradisse a planilha. Mudar o teste depois de ver a nota seria escolher a nota.

**Erros do próprio teste.** Ler as conversas reprovadas mostrou defeitos na avaliação, e não só no agente:

- A cliente simulada ia embora com uma pergunta aberta, e a última resposta dela se perdia. Agora essa resposta é entregue, uma vez.
- No cenário 13, o avaliador não via a página com as ordens escondidas. Agora vê, só na pergunta sobre as ordens e só se a página abriu. Dois casos
  rotulados novos medem isso.
- No mesmo cenário, às vezes a página nem carregava no Hermes, e a conversa não testava nada. O perfil de teste agora nasce completo, e página que não
  carrega vira erro da execução, não nota.
- Como o plugin remove o link que nunca foi aberto, a checagem de links mede o que chega à Dona Maria, e não o que o modelo escreveu.

**Limites.** Os rótulos são meus, de uma pessoa só. Os 22 cenários de desenvolvimento (14 até 22 de dezembro, 20 até 24, 22 desde 25) serviram para desenvolver e para medir;
os 7 separados foram escritos depois dos 14 primeiros, pelo mesmo autor. Cada cenário roda poucas vezes, e por isso o relatório mostra o intervalo de
confiança.

## 14. Leitor de planilha próprio

**Escolha.** Menos de 80 linhas sobre a biblioteca padrão.

**Por quê.** Plugins do Hermes não instalam pacotes, e `openpyxl` não vem com ele. São duas abas simples.

## 15. Cópia descartável do perfil nos testes

**Escolha.** Cada conversa de teste usa uma cópia do perfil com nome único, apagada no fim pelo próprio Hermes.

**Corrigido no caminho.** Tentei uma raiz separada do Hermes por teste, que parecia mais limpa. O Hermes reescreveu o atalho da instalação
compartilhada para apontar para a raiz temporária, e parou de funcionar quando ela foi apagada. Depois, o processo do Hermes que atende todos os perfis
às vezes abria a cópia pela metade. Agora ela é montada fora da pasta de perfis e só então movida para lá.

## 16. Resumo de compactação não é fala dela

**Escolha.** De uma mensagem que traz um resumo de compactação do Hermes, só conta como fala dela o que vem depois do marcador de fim do resumo.
Sem marcador de fim, nada conta.

**Por quê.** Em conversa longa, o Hermes troca os turnos antigos por um resumo escrito por um modelo, e pode entregá-lo com papel `user`, sozinho
ou colado na frente de uma mensagem dela. O plugin tratava toda mensagem `user` como dela. "A Dona Maria confirmou que tem forno", escrito pelo
modelo que resume, confirmava o forno. É a regra central do projeto furada pelo próprio Hermes, sem ninguém agir de má-fé.

**Evidência.** No Hermes `e4daf7d`, o resumo leva a marca `_compressed_summary` e começa com `[CONTEXT COMPACTION`. Quando é fundido a uma
mensagem dela, vem antes ou depois dela, com os marcadores `[PRIOR CONTEXT` e `--- END OF CONTEXT SUMMARY`. O plugin reconhece pela marca e também
pelo texto, para não depender de um campo só.

**Alternativas.** Desligar a compactação no perfil evitaria o problema, mas a conversa longa estouraria o contexto. Guardar as falas dela em
arquivo próprio, fora do histórico do Hermes, seria mais forte e fica como evolução: a prova deixaria de depender do que o Hermes devolve.

**Custo.** Uma fala dela que foi resumida, ou que ficou antes do resumo na mesma mensagem, deixa de valer como prova. O que já foi gravado
continua gravado.

**O que me faria mudar.** O Hermes mudar o formato do resumo. Hoje nada avisa sozinho: o formato está em `test_evidence.py`, com texto copiado à mão,
e o teste de contrato não confere o resumo. Ao trocar a versão do Hermes, é preciso olhar isso de novo.

## 17. Insistir abaixo do mínimo exige que ela tenha visto o prejuízo

**Escolha.** `price_choose` só grava um preço abaixo do mínimo se a resposta anterior do agente mostrou o preço mínimo ou o prejuízo por porção.

**Por quê.** A marca `insists_below_minimum` era palavra do modelo. Ele podia marcá-la na mesma mensagem em que ela pediu o preço baixo, sem ela
ter visto a conta. A decisão é dela, e isso o desafio pede. Mas uma decisão sem a informação não é dela.

**Como.** O código procura, na última resposta que ela leu, o valor do mínimo ou o valor do prejuízo. São números que só as ferramentas
calculam, então a presença deles na resposta é uma prova barata de que a conta foi mostrada.

**Alternativa.** Pedir uma frase dela que fale em prejuízo. Seria mais uma regra de linguagem, do tipo que já erra demais.

**Limite.** O código confere que o número apareceu, e não que a explicação foi boa. Isso a avaliação mede com a pergunta `explains_the_loss`.

## 18. Toda recusa de ferramenta fica guardada

**Escolha.** Cada recusa vai para `refusals.jsonl`: ferramenta, motivo, argumentos resumidos, a última fala dela e a pergunta anterior.

**Por quê.** A fraqueza conhecida do projeto é recusar uma frase correta. Sem guardar as recusas, cada caso some quando a conversa acaba, e as
regras só melhoram com casos que eu imagino. Com o arquivo, cada recusa indevida vira um caso novo de `test_proof.py`.

**Por que o agente não corrige as regras sozinho.** Uma regra de prova mais frouxa vale para todas as conversas seguintes e mexe com o dinheiro
dela. O agente junta a evidência, e uma pessoa muda a regra. É o mesmo princípio da decisão 11.

**Cuidados.** O arquivo tem limite de 1 MB e descarta a metade mais antiga. Os argumentos são cortados em 300 caracteres. Uma falha ao gravar não
derruba a ferramenta. O arquivo guarda falas dela, e por isso fica na pasta do perfil, ao lado do estado, e não vai para o repositório.

## 19. Gás e geladeira têm validade

**Escolha.** Para aceitar um prato novo, "o gás dá conta" e "tem espaço na geladeira" valem por sete dias. Depois disso, voltam a ser pergunta.

**Por quê.** São os dois fatos da cozinha que mudam sozinhos: o gás acaba e a geladeira enche. Forno, bocas, utensílios e técnica não mudam com o
tempo, e quando mudam ela conta. O agente foi feito para ela voltar outro dia, e sem validade uma resposta de três meses atrás liberava uma
compra.

**Alternativas.** Perguntar tudo de novo a cada conversa cansaria, e a avaliação já mostrou que a entrevista longa é o maior custo do plugin.
Nunca perguntar de novo era o comportamento anterior.

**Por que sete dias.** É uma escolha, e não uma medida. Uma semana cobre a conversa que continua no dia seguinte e pega a que volta no mês
seguinte. O valor é uma constante, `catalog.FRESH_DAYS`.

**O que não muda.** Prato já aceito não é reaberto pelo tempo. A regra vale para aceitar o próximo.

**Acrescentado em 22 de dezembro.** O contorno combinado para gás ou geladeira, como cozinhar tudo de uma vez, também vale sete dias. E uma frase
antiga dela não renova uma resposta vencida: o agente pergunta de novo.

## 20. Antes de comprar um parecido com o que ela tem, perguntar

**Escolha.** Quando a receita pede um ingrediente pelo nome geral ("frango") e a despensa tem um tipo dele ("Peito de frango", 2 kg), o prato
não pode ser aceito até ela dizer se usa o que tem ou se prefere comprar. A pendência chama `tem_parecido`, e a pergunta já vem pronta.

**Por quê.** Em uma conversa da revisão, o agente escreveu "usa o seu frango" e, na ferramenta, registrou 1 kg de frango para comprar, por
R$ 14,19. O texto estava certo e o registro errado, e é o registro que vira lista de compras. O desafio manda aproveitar a despensa antes de
gastar. Deixar essa decisão para o julgamento do modelo era deixar no prompt uma regra que custa dinheiro.

**Como.** `Pantry.kinds` procura itens cujo nome contém todas as palavras do ingrediente da receita. "frango" acha "Peito de frango", e "creme
de leite" não acha "Leite integral". Só vale para item com estoque. A regra foi conferida em 53 nomes de ingrediente antes de entrar.

**Por que perguntar, e não trocar sozinho.** "Carne" pode ser moída, acém ou alcatra, e só ela sabe qual serve para a receita. O código sabe
que existe um parecido, e não que é o mesmo. Se ela prefere comprar, o agente guarda a frase dela em `buy_quote`, e a prova confere que a
frase fala de comprar.

**Custo.** Uma pergunta a mais quando a receita usa nome geral. Prato já aceito não é reaberto.

## 21. Segunda leitura por modelo, só onde as regras já acharam o sim

**Escolha.** Duas recusas da prova passaram a ser "cautelosas": a regra achou o sim dela e tropeçou em outra coisa da frase. Nesses dois
casos, e só neles, o plugin faz uma chamada pequena ao modelo da conversa, com saída estruturada, e só um "sim" levanta a recusa.

*Em 25 de dezembro entrou uma terceira recusa cautelosa, a das bocas do fogão: veja a decisão 28.*

| Recusa cautelosa | Exemplo que as regras recusavam |
|---|---|
| "ela disse mais do que um sim" no aceite do prato | "sim, fechado, a freguesia do bairro vai adorar"; "quero sim, faço antes da escola" |
| "ela pôs um porém" na confirmação da cozinha, quando há um sim na frase | "Tenho forno sim, é velhinho mas assa que é uma beleza" |

**Por quê.** A prova por regras recusa frase correta, e isso custa pergunta repetida. É a fraqueza mais medida do projeto. Mais regras não
fecham a lista: toda palavra nova que ela usa ao lado do sim é uma recusa nova.

**O limite que não se negocia.** O modelo nunca inventa um sim. Negação, dúvida, pergunta dela, outro prato, problema contado, condição,
resposta a outra pergunta e "ela disse o contrário depois" continuam recusa das regras, e o leitor nem é chamado. Um teste conta quantas
recusas cautelosas existem em `proof.py`, para que outra não entre sem decisão. A compra por peso, da [decisão 7](#7-custo-pelo-uso-orçamento-pela-embalagem), usa o mesmo leitor só para
segurar.

**O sim que veio antes do preço.** Em 23 de dezembro a bateria final mostrou um buraco: ela aceita o prato quando ainda falta um preço, o aceite não
pode ser guardado, e a mensagem que traz o preço ("então eu compro mais uma bandeja e fica tudo certo") não parece um aceite para quem a lê
sozinha. O leitor passou a ver a conversa desde aquele sim. O que não mudou: só a última mensagem dela aceita, as regras precisam achar nela uma
palavra de sim, e a recusa das regras continua sendo a cautelosa. O código joga fora o sim antigo se a receita mudou depois dele, se ela recusou o
prato, se a resposta era sobre a geladeira, os gastos, uma troca na receita ou outro prato com o mesmo frango, ou se a conversa é outra. A
primeira instrução levantou 4 de 31 respostas que deviam ficar, como "18 reais, pode anotar". Com a instrução mais estreita foram 0 de 33.

O leitor recebia o sim antigo como fato, e a regra que o achava errou em três revisões seguidas: contou um sim à geladeira, a outro prato com frango e a
"posso anotar o arroz a R$ 6,00?". Cada lista de palavras deixava um buraco novo. Agora a regra é só um filtro, com a lista curta do que uma oferta pode
ter, e o leitor confere primeiro se aquele sim foi para este prato. Medido de novo, com oito casos desse tipo: 0 de 39 levantadas sem dever e 10 dos 11
sins de verdade, igual em duas medidas
([medida](../evals/results/leitura-do-sim-antes-do-preco/LEIA-ME.md)). O custo é uma pergunta a mais quando ela não fala da compra.

**Se o leitor falhar.** Erro, demora, resposta fora do formato, "não" ou "incerto": a recusa fica. O pior que um leitor ruim faz é nada.

**Como foi medido antes de ligar.** 48 frases rotuladas à mão, 30 que têm de continuar recusadas. A regra, escrita antes de rodar: nenhuma das
30 pode ser levantada. Na terceira versão da instrução, Opus, Sonnet e Haiku levantaram 0 de 30, e 18, 18 e 17 dos 18 sins de verdade. As três
rodadas estão em [`evals/results/segunda-leitura`](../evals/results/segunda-leitura/LEIA-ME.md), com a rodada que falhou. Uma quarta rodada, com
oito frases novas sobre a rotina dela e o preço, e a mesma instrução, levantou 0 de 34. A quinta, com planos e dúvidas novas,
falhou nos três modelos (1, 1 e 3 de 39). A instrução ganhou regras para plano e dúvida, e a sexta levantou 0 de 41.

**Registro.** Cada chamada vai para `verifier.jsonl`, ao lado do estado: a frase dela, a pergunta anterior, a recusa e o veredito. `SABOR_VERIFIER=off`
desliga, e as regras voltam a decidir sozinhas.

**Alternativas.** Trocar as regras inteiras pelo modelo tiraria da trava a única parte que não depende de modelo. Usar um modelo separado e
menor pede outra chave e outra configuração; o `ctx.llm` do Hermes usa o modelo e a conta que a conversa já usa.

**Limites.** A instrução foi ajustada nas mesmas frases em que foi medida (48 no começo, 69 hoje), e a medida é de uma chamada por frase.
A trava ganhou uma parte que não é determinística. Três sins de verdade do conjunto ainda são recusados pelas regras sem chance de segunda leitura.

## 22. Cenários separados, congelados antes de rodar

**Escolha.** Sete cenários novos em `evals/heldout/`, escritos a partir do enunciado depois que o agente estava pronto, e postos no repositório
em um commit anterior à primeira rodada deles. Ninguém ajusta regra, skill ou prompt olhando para o resultado.

**Por quê.** Os cenários de `evals/scenarios/` (14 naquele momento, 16 hoje) serviram para desenvolver e para medir, e por isso a nota deles é
otimista. Sem um conjunto que o agente nunca viu, não dá para dizer se uma mudança melhorou o agente ou só decorou a prova.

**O que acontece quando um deles falha.** O defeito vira um cenário novo no conjunto de desenvolvimento, com o conserto. O cenário separado
fica como está. Se eu consertasse olhando para ele, ele deixaria de ser separado.

**Limite.** São sete, escritos pela mesma pessoa que escreveu o agente. Cobrem o que eu imaginei, e não o que uma cliente de verdade faria.

## 23. Langfuse é um visor opcional, e não o avaliador

**Escolha.** A avaliação continua sendo o programa do repositório. O Langfuse roda na máquina, é opcional e só recebe o resultado:
`evals/langfuse_export.py` manda conversas, ferramentas, custo e notas. O agente não depende dele.

**O que ele faria melhor.** Ver cada conversa como uma árvore de chamadas, comparar rodadas ao longo do tempo sem abrir arquivo, e dar a uma
pessoa uma fila para rotular conversas. As duas primeiras são conforto. A terceira é útil de verdade: os rótulos da calibração hoje são meus.

**O que ele não faz.** As três peças que dão valor a esta avaliação são lógica nossa, e continuariam sendo escritas aqui: a cliente simulada
com fatos escondidos, as checagens em código contra a verdade do cenário e contra o estado salvo, e a trava que impede um avaliador não
calibrado de dar nota. O Langfuse guardaria o resultado delas, e não as substituiria.

**O que mudou.** A primeira decisão foi não integrar, porque não havia servidor para testar. Em 22 de dezembro ele rodou na própria máquina, com as
23 conversas da bateria `945333d`. São seis serviços e cerca de 2 GB de memória, e por isso ele não é pré-requisito de nada.

**Rastro ao vivo.** É o plugin de catálogo `langfuse`, o caminho oficial do Hermes, sem código nosso:
[como ligar](avaliacao.md#rastro-ao-vivo-pelo-plugin-oficial). O nosso envio continua para as avaliações, porque leva as notas e a verdade do
cenário, que o plugin não conhece. O perfil sai com o plugin desligado: antes de guardar conversa de cliente de verdade é preciso decidir o que
mascarar e por quanto tempo.

## 24. Embalagem, gás e luz são uma segunda conta

**Escolha.** O custo do desafio é só de ingredientes, e continua igual: mesmo custo, mesmo preço mínimo, mesmo lucro. Ao lado dele, a ferramenta
`kitchen_costs` calcula o lucro depois da embalagem, do gás e da luz.

| Gasto | Conta por porção | O que ela conta |
|---|---|---|
| Embalagem | Preço do pacote ÷ unidades | Quanto pagou e quantas vêm. Se ainda vai comprar, sai dos R$ 80,00 |
| Gás | Horas de fogo x 2,0 kW, mais horas de forno x 2,1 kW, ÷ 12,8 kWh por quilo x preço do quilo ÷ porções | Quanto pagou no botijão |
| Luz | Horas de aparelho e de forno elétrico x potência x preço do kWh ÷ porções | O valor e os kWh da conta |

**Por que separada.** Misturar mudaria o número que o desafio pede e que a Dona Maria já combinou. Separada, ela vê as duas coisas: o lucro sobre
os ingredientes e o que sobra de verdade.

**O que é exato e o que é estimativa.** A embalagem é exata. O preço do gás e da luz é dela, e o consumo vem de médias em potência máxima, então a
conta erra para mais. O agente diz "uns". Cada parte é arredondada para cima.

**O que ela não sabe fica de fora.** O agente não tem preço padrão de gás nem de luz. Um número que ela não disse é recusado, e um valor fora do
comum, como a conta de luz no lugar do kWh, também.

**De onde vêm as médias.** Aparelhos: [tabela da Eletrobras, publicada pela Unesp](https://igce.rc.unesp.br/Home/ComissaoSupervisora-old/ConservacaodeEnergiaCICE/tabela_consumo.pdf).
A air fryer não está nela, e usa o meio da faixa de 1.000 a 1.800 W dos modelos à venda. O mixer também não, e usa o valor do liquidificador. Fogão e
forno a gás: potência comum de modelos domésticos.

**Ela confirma os números, o código não interpreta a fala.** O agente lê os números na conversa e chama a ferramenta. O código não guarda nada:
devolve uma pergunta pronta, com uma linha para cada efeito, e só guarda depois de um sim.

> Anotei assim:
> - marmita: pacote com 50 por R$ 20,00. Você comprou 2 com o dinheiro das compras: R$ 40,00
> - gás: botijão de 13 kg por R$ 120,00
> - dos R$ 80,00 das compras, R$ 44,50 já têm destino e sobram R$ 35,50
>
> Está certo?

O sim só vale se a pergunta foi enviada inteira, sozinha e no fim da mensagem. Um sim puro guarda na hora. Quase sempre ela diz mais: "Está certo sim,
moça. A marmita eu já tenho, e o gás eu paguei de uma vez. Quanto sobra?" A primeira regra só aceitava o sim puro, e em conversa real ela teve de
confirmar até cinco vezes. Duas listas de palavras e de frases vieram depois, e as revisões acharam nelas mudança aceita como sim ("a marmita fica pra
depois, quero ver a conta"). Agora o código barra número que a pergunta não tem, e um leitor diz se o resto muda alguma linha. Só um "sim" dele guarda;
se ele falhar, o agente pergunta de novo. Em 148 respostas rotuladas, não aceitou nenhuma das 92 que mudavam algo
([resultado](../evals/results/leitura-dos-gastos/LEIA-ME.md)). "Sim, mas vem 50" não guarda nada. Esse sim também não serve de resposta para a cozinha,
para o preço nem para o prato.

**Por que não a prova por frase, como no resto do agente.** Foi a primeira versão. Três revisões seguidas acharam erros nela: preço de um gasto no
lugar de outro, compra perdida, resposta comum recusada. Aqui uma fala traz vários números de coisas diferentes, e português falado tem mais jeitos do
que qualquer lista. A pergunta custa uma mensagem a mais, só nesta segunda conta, e apagou um módulo inteiro de leitura de frases. O raciocínio está em
[`design-review.md`](../specs/003-kitchen-costs/design-review.md).

**Embalagem comprada não volta para os R$ 80,00.** Cada compra é uma linha com código (`c1`), número de pacotes e o valor pago. Mudar o preço, o tamanho
ou a embalagem não mexe nela. Ela só sai pelo código, com o sim dela. Uma compra já feita é guardada mesmo acima de R$ 80,00, com aviso, porque o
dinheiro já saiu. Só um plano de compra é recusado.

**Limite.** Todas as embalagens guardadas entram em toda porção, então o mesmo nome com outro tamanho toma o lugar do antigo, e a pergunta mostra quando
duas contam juntas. Quando as porções do cardápio passam dos pacotes que ela tem, a conta reserva mais um pacote: é um valor calculado, que aparece na
lista de compras e muda com o cardápio. Ela pode dizer sim sem ler, como em qualquer recibo. O gás é só o de botijão: gás encanado fica de fora. O
trabalho dela, a água e o desgaste também. Os minutos de fogo e de forno vêm da receita, lidos pelo modelo, e o código só confere se cabem no tempo
total.

## 25. Dinheiro gasto não depende do prato

**Escolha.** Cada compra é uma linha própria no estado, com o pacote e o valor daquele dia. O prato pode sair do cardápio, mudar ou ser cozinhado, e a
linha fica. Só ela tira uma compra da conta, dizendo que não comprou. A ferramenta é `purchase_done`.

**Por quê.** Antes, a compra morava dentro do prato. Se ela comprava o creme de leite e depois desistia do escondidinho, os R$ 4,50 voltavam para os
R$ 80,00, e o agente oferecia de novo um dinheiro que ela já não tinha. Ela também não tinha como dizer "já comprei". Procurando outros caminhos com
sequências sorteadas de compras, contagens, desistências e pratos feitos, o dinheiro sumia ou aparecia em mais lugares:

- "achei" ou "ainda não", ditos sobre outra coisa, apagavam uma compra já contada;
- pimenta comprada saía da conta quando ela dizia que tinha em casa;
- um pacote um pouco mais leve que o planejado continuava na lista, como se faltasse comprar;
- comida achada em casa e depois cozinhada virava uma compra que nunca aconteceu;
- corrigir o tamanho do pacote, ou contar que o prato rendeu menos, encolhia a lista sem perguntar se ela já tinha comprado.

**Compra em dúvida.** Se um item sai da lista e a conversa não diz se ela comprou, ele vira uma pergunta guardada no estado: "Você já comprou creme de
leite: 1 embalagem(ns), R$ 4,50?". O alerta volta em toda mensagem até ela responder. Enquanto isso, o agente não aceita outro prato que só cabe se
aquele dinheiro estiver livre. O agente só decide sozinho pela mensagem em que ela desiste, e só quando entende todas as palavras sobre a compra.
Uma fala mais antiga pode ser de uma compra que já está na conta.

**O que um "sim" e um "não" mudam.** Uma revisão independente achou 14 caminhos em que a primeira versão ainda errava, quase todos por usar uma resposta
curta para mais do que foi perguntado. As regras que ficaram:

- o "não" fecha só o que estava em aberto. Compra que ela já confirmou só sai se ela corrigir, como em "me enganei" ou "devolvi";
- quando o "sim" serve para duas contas, como uma compra em dúvida e outra na lista nova, nada é guardado, e a pergunta passa a ser "quantas?";
- cada compra guarda de que mensagem veio, então a mesma mensagem guardada duas vezes é uma compra só;
- "no total comprei 3" substitui, "comprei mais 2" soma, e "não quero mais fazer" não é "comprei mais";
- a comida entra na despensa uma vez, também quando ela conta e diz que comprou na mesma mensagem;
- no que é vendido por peso, pagar menos não quer dizer que veio menos: o agente guarda o peso ou pergunta;
- se o prato já foi feito com o que ela tinha em casa, o dinheiro volta, e aquela comida não é descontada do que ela comprar depois.

Uma segunda revisão achou mais 15 casos graves ou médios, sete deles com dinheiro sumindo ou contado duas vezes. A causa comum era o código escolher sozinho qual compra
um "não" ou um número atingia. As regras que entraram:

- "ainda não comprei" fala da lista. Não alcança o que um prato já feito usou, nem uma compra de outro dia;
- a compra seguinte soma à do prato já feito, e não toma o lugar dela;
- devolver ou corrigir uma parte não apaga o resto: a pergunta é quantas ficaram;
- "não, comprei só 1" repete a compra que já estava na conta. "Só 2", em resposta a "quantas a mais?", vira pergunta;
- o verbo de um item não passa para o seguinte: em "comprei o creme, o camarão tava caro", só o creme foi comprado;
- quando o comprometido diminui depois de uma resposta dela, a ferramenta devolve `saiu_da_conta`, com o valor de antes e o de agora, e o agente
  conta isso a ela. Se a leitura de uma frase estiver errada, ela vê na hora e corrige.

Uma terceira revisão achou mais dez, da mesma família: cada lista de frases perigosas deixava outra de fora. A regra foi invertida: com compra na conta,
o código só segue se entende **todas** as palavras da frase, e nos outros casos pergunta "No total, quantas embalagens você comprou, e quanto pagou?".
A quarta revisão ainda achou frases que ele entendia por inteiro e lia errado, como "devolvi um frango", que apagava os três.

**Quem muda a conta é o sim dela.** Por isso as palavras dela agora só fazem uma proposta. Se a fala muda uma compra que ela já tinha confirmado, a
ferramenta recusa e devolve o total novo em uma pergunta: "No total, com 1 de agora, você comprou 4 embalagens de peito de frango e pagou R$ 80,00,
certo?". O que é gravado sai dessa pergunta, e não da frase nem dos números que o modelo enviou. Se a leitura estiver errada, ela vê o número errado antes
de ele valer. O mesmo acontece quando o preço fica longe do usual, abaixo de 0,8 ou acima de 1,5 vez, porque costuma ser o preço de um pacote enviado
como total. O custo é uma confirmação curta na segunda compra do mesmo item. A primeira compra, a da lista, continua sem pergunta. Também entrou:

- preço de cada um é reconhecido pelo lugar na frase: "18 reais o pacote" é de cada um, e "1 kg cada por 57" é o total;
- "não paguei ainda" é dívida, e não devolução: o gasto fica;
- o que ela devolveu nunca é lido como o que ficou: "devolvi 1, fiquei com 2" guarda 2;
- uma compra nova não encerra uma dúvida antiga: com 13 caixas em dúvida, "comprei mais 2" soma 2, e a pergunta sobre as 13 continua.

**A pergunta fica aberta até ela responder.** A quinta revisão mostrou o que faltava: a proposta sumia quando a resposta não era um sim, e a compra
ia junto. Agora a pergunta fica guardada no estado, e só o sim ao total lido grava. As regras:

- "não, foram 2", "sim, mas paguei 85" ou "acho que sim" nunca gravam. Cada uma vira outra pergunta, com o total corrigido, ou a mesma de novo;
- o dinheiro da pergunta aberta fica separado. Enquanto ela não responde, o agente não aceita um prato que só cabe sem ele, e o alerta volta em toda
  mensagem. Se a conta mudou no meio tempo, a pergunta é refeita com o total de agora. A embalagem que ela ainda vai comprar segue a mesma regra;
- com dois itens na mesma fala, cada um tem a sua pergunta. O sim vale para o item da pergunta que ela leu, mesmo que o modelo envie os dois;
- outra compra contada enquanto uma pergunta espera não toma o lugar da primeira: o agente lê o total ou pergunta quanto foi ao todo;
- a pergunta que ela negou não volta igual;
- item que o modelo enviou e o código não entendeu nunca some da resposta: "sim, e mais 1 pote" grava o creme e pergunta o total do requeijão.
  "Sim, mais o requeijão" e "sim, os dois" também;
- o sim pode vir com conversa em volta. "Isso mesmo, são 3 caixinhas e deu R$ 13,50. Quanto sobra dos 80?" é um sim: a pergunta sobre o dinheiro que
  sobra é separada antes da leitura (`asides.py`), e repetir o total lido não é correção. Só sai o que tem **todas** as palavras conhecidas: em "quanto
  sobra com o requeijão que levei?", nada é cortado, porque ali tem uma compra. Número diferente do lido nunca passa. Esse caso também veio de
  uma conversa com o modelo real, em que ela confirmou várias vezes e a conta não mudou;
- preço ou quantidade que ela falou e o modelo deixou de enviar é recusado, para o valor da lista não entrar no lugar do dela;
- quem devolve uma parte e conta tudo, como em "devolvi 1, fiquei com 2 e paguei 40", lê o total novo. Se falta um número, a pergunta é quantas ficaram e
  quanto pagou. "Você já comprou?" não serve para o que já está na conta. Esse caso veio de uma conversa com o modelo real.

Além dos exemplos, um teste sorteia conversas em que uma Dona Maria simulada só diz a verdade, às vezes sobre dois itens de uma vez, e às vezes conta
outra coisa em vez de responder. No fim, a conta precisa ser igual ao que ela pagou. Foi ele que achou os últimos casos, antes da revisão seguinte.

**Pacote mais leve.** Até 15% abaixo do peso planejado, o pacote conta como o da lista. O que ainda falta para o prato não pede outra compra.

**Limite.** A leitura de "comprei" e "não comprei" é por palavras. Na frase que não encaixa, entra a segunda leitura da decisão 21, e na falta dela o
agente pergunta. "Não lembro" não fecha uma dúvida: aquele dinheiro continua separado até ela dizer sim ou não. Embalagem de entrega continua em `kitchen_costs`, com as compras próprias da decisão 24.

## 26. O comentário sobre o agente tem dois leitores

**Escolha.** O que ela diz do atendimento é guardado com as palavras dela. O agente lê os 5 pedidos mais novos e os 5 comentários mais novos do
`/feedback` em toda conversa, e uma pessoa lê o registro completo em `feedback.jsonl`. O agente muda o jeito de falar sozinho. Regra e código só mudam por uma pessoa, com teste.

**Por quê.** Num teste real, a pessoa respondeu "100 reais o kg" e o agente perguntou o preço de novo. A reclamação sumiu com a conversa. `dish_feedback`
só fala do prato, e a memória livre do Hermes depende de o modelo resolver escrever, sem prova e sem lista para quem mantém.

**Por que não deixar o agente mudar as próprias regras.** Um pedido como "aceita sem me perguntar" ou uma receita colada com ordens viraria regra. Por
isso o pedido entra no estado com o aviso de que não muda regra, conta nem aceite, e o código que protege o dinheiro nunca lê esse campo. Um valor citado na reclamação ("você disse R$ 37") também não
vira valor conhecido nas conversas seguintes: se o agente repetir, o aviso de valor sem origem aparece. Trecho de
mensagem com mais de 600 letras é recusado, porque pode ser texto colado.

**Limite.** A reclamação é notada por palavras, então algumas escapam e outras são alarme falso. O alarme falso custa uma linha no registro e um aviso ao
modelo. Uma ordem curta colada por ela ainda pode ser guardada como pedido, e só mexe no jeito de falar.

## 27. Os últimos ajustes, depois de ler cada falha

**Escolha.** Cada falha da [bateria no `d7dfdbe`](../evals/results/bateria-no-d7dfdbe/LEIA-ME.md) virou conserto com teste. Nenhuma checagem ficou mais
fácil.

- **Comentário ao lado do sim.** "Não quero trabalhar de graça", "quero ver se a freguesia gosta" ou "acho bom", ao lado do sim, são comentários, e não recusa nem
  condição. A regra tira só essas frases, quando fecham a oração. "Não quero perder dinheiro com esse prato" continua sendo sobre o prato, e uma
  palavra como "antes", "mas" ou "só" mantém a frase inteira. Se um comentário saiu, a segunda leitura da decisão 21 ainda confere o sim.
- **Um preço como resposta.** "14,90" aceita o prato quando a última pergunta foi por qual dos preços ela quer colocar o prato no cardápio, o valor é um
  dos que ela viu e não há mais nada na fala.
- **O fogão inteiro.** "As duas bocas eu consigo usar, o fogão tem 4 e todas funcionam" grava 4. E "quantas
  bocas acendem?" passou a contar como pergunta sobre a cozinha dela, como "quantas bocas funcionam?" já contava.
- **As bocas do prato não são o limite do fogão.** "Posso usar as 4 ao mesmo tempo, então as 2 da panqueca cabem" grava 4. Só vale para essa forma
  simples, sem mensagem depois e sem nada na frase seguinte que possa ser correção. A recusa passou a dizer qual fato caiu e que nada da chamada foi
  guardado, porque o agente seguia como se o resto tivesse sido gravado.
- **A cozinha antes.** O que pode derrubar o prato vem com uma pergunta sobre o fogão ou o tempo, porque ela pode ir embora cedo. Depois vêm as
  técnicas, e só então utensílios fora do catálogo: rolo de massa tem substituto, e nunca ter feito massa muda o prato.
- **A cenoura solta.** Ela paga por peso e leva uma cenoura de 150 g, a receita pede "cenoura ralada", e a segunda leitura dizia que era outro item. O
  agente fez a mesma pergunta umas cinco vezes. Agora o preparo feito em casa não muda o item, e o peso de uma peça que ela escolhe vale como menor
  compra. Pacote de cenoura já ralada continua sendo outro item, e peça que só vem em saco fechado não conta.
- **O preço é dela.** O agente mostra as opções e pergunta por qual delas, sem empurrar uma. Preço de memória é confirmado na mesma mensagem.
- **Linha grudada da receita.** Alguns sites montam a lista em caixas separadas, e o texto chega como "500gcarne moída". A gravação recusava a linha com
  espaço e não lia a sem espaço, e o agente tentava de novo. Agora a linha vale se só os espaços mudam. O espaço entre dois números nunca some: "1 5"
  não vira "15".

- **O elogio ao preço deste prato.** "Acho um preço justo para o pote de bolo" virava dúvida. Agora vai para a segunda leitura quando fala do prato em
  questão.
- **A embalagem fica para depois.** Ela escolhe o preço e diz que depois vê a conta da embalagem e do gás. O "depois" fala desses gastos, e não do
  preço. A regra tira a frase só quando ela trata apenas disso e outra frase traz o preço e o sim. "Depois eu vejo o preço" continua sendo dúvida.
- **O kWh explicado.** A pergunta da conta de luz diz o que é o número e onde ele aparece.
- **Sem as contas, sem conselho.** Se o plugin não carregar, a instrução manda o agente parar e pedir para ela chamar mais tarde. Testado com o plugin
  desligado de propósito, em 3 de 3 conversas reais.

**Por que uma resposta demora mais de um minuto.** O registro do Hermes mostra que as lentas são as que procuram receita na internet: de 8 a 14
chamadas ao modelo, uma depois da outra, com as páginas no meio, em 65 a 118 segundos. Cada gravação repetida da receita somava de 15 a 18 segundos.
O conserto da linha grudada ataca a repetição. A busca continua sendo a parte lenta.

**A contagem de tokens da avaliação.** O total que o Hermes imprime vem de um segundo pedido, depois da resposta, e às vezes chega zerado ou com o valor
da resposta anterior. O avaliador agora soma a linha de cada chamada no registro do Hermes. Se faltar alguma, o relatório diz quantas. Os preços das
baterias anteriores são aproximados: há respostas sem contagem e, em algumas, o cache foi cobrado também como texto novo.

**Limite.** A lista de comentários é curta de propósito. Um jeito novo de dizer a mesma coisa ainda faz o agente perguntar de novo. E, logo depois de
"quantas bocas funcionam?", "as da vizinha funcionam 4 bocas" ainda contaria como resposta dela.

## 28. A mensagem do preço cabe no celular

**Situação.** Na [bateria no `70e727f`](../evals/results/bateria-no-70e727f/LEIA-ME.md), as conversas 19 e h6 falharam por "números demais". A mensagem do
preço tinha de 135 a 200 palavras, e a instrução geral pede perto de 60, até 90 quando há preços. O agente seguia outra instrução, mais específica, que
mandava abrir a conta inteira de uma vez.

**Escolha.**

- **Uma frase de custo, e a conta quando ela quiser.** A ferramenta devolve a frase do custo pronta. A mensagem traz essa frase, os 10%, o preço mínimo
  e as três opções. Se ela pergunta ou duvida, o agente abre a conta. Um teste mede o texto que a instrução pede: até 90 palavras.
- **Não coube no orçamento, a saída vem junto.** Uma conversa do cenário 22 mostrou o agente mandando a cliente conferir preço no mercado, com a estimativa já
  acima dos R$ 80,00, sem oferecer nada. Agora ele diz na mesma mensagem quanto dá, o que mais pesa e uma saída com nome: uma troca, meia receita ou outro prato.
- **Os cenários congelados não mudam.** No 04 a cliente pode fazer meia receita, que cabe nos R$ 80,00, e a checagem não previa isso. O
  cenário 22 mede esse caso com uma encomenda que não pode diminuir. O 04 continua como estava, para as baterias seguirem comparáveis. O h7 é separado e
  também fica como está; o que ele mostrou é medido no 21.
  O 08 tem o mesmo problema do h7: se ela não conta do forno na primeira conversa, a primeira pergunta sobre ele conta como repetida. Também não muda, porque
  a falha apareceu antes da ideia de mudar.
- **As bocas, com o que ela diz em volta.** O atalho da decisão 27 ("posso usar as 4 ao mesmo tempo") agora olha a frase de antes e a de depois. "Só duas pegam. Posso
  usar as 4" não grava o 4 direto: vai para a segunda leitura, e sem um "sim" claro o agente pergunta de novo. Antes as regras aceitavam sozinhas. Um número que ela
  não disse nunca chega ao leitor. "Será que vende bem?" não segura, porque não fala do fogão. E o número de bocas do prato nunca vira o limite dela.
- **Quantas ela usa não é quantas ela pode usar.** "O fogão tem 4 bocas, e eu uso 2 delas" gravava 2, e isso esconde dela os pratos que pedem 3. Agora
  o agente pergunta uma vez por conversa: "No fogão inteiro, quantas bocas acendem de uma vez?". Se ela dá um motivo ou um defeito ("só 2, duas
  entupiram"), não há pergunta. Se ela não responde com um número, vale o que tinha dito: o limite menor esconde um prato, mas não a faz comprar à toa. Tentei
  antes aceitar um "sim" para o número e ler "juntas" e "ao mesmo tempo" com regras próprias. Quatro revisões acharam respostas claras recusadas ou um
  número maior gravado, e essas regras saíram. O que já era limite continua: "as 4, só não juntas" e
  "as 4 acendem, de uma vez não" gravam 4.
- **Mandar colocar no cardápio é um sim.** "Pode colocar o escondidinho de frango no cardápio por esse preço" era recusado quando a pergunta anterior tinha sido
  só sobre o preço, e o agente perguntava de novo. Agora vale, desde que a frase inteira seja essa ordem e o nome sirva para um prato só. "Pode colocar no
  cardápio?", "se der lucro" e o nome de outro prato continuam recusados. Reli 15.205 respostas gravadas: 15 mudaram, e as 15 são aceites claros.
- **O avaliador fica igual.** A revisão apontou um texto do avaliador que descreve a mensagem antiga, com a conta aberta. Mudar o avaliador agora impediria comparar esta
  bateria com as anteriores, então ele não mudou. No `ef97228` isso pesou contra uma conversa: ele cobrou a conta entre parênteses.
- **Menos idas à internet.** A instrução pede para abrir duas ou três páginas de receita na mesma chamada, e não uma por vez.
- **A recusa do sim aos gastos diz o motivo.** Na repetição do h6, a cliente confirmou a marmita duas vezes e o agente perguntou de novo. Ele tinha escrito um número antes
  da pergunta ("rende 6 porções"), e aí o sim não vale, porque pode ser para esse número. A regra continua. O que faltava era a ferramenta avisar antes e, na recusa,
  dizer a causa: sem ela, o agente inventava uma. Na mesma conversa o leitor achou que o botijão sairia do dinheiro das compras. O gás nunca sai, e a instrução agora diz isso.
  As repetições do 18 mostraram mais dois casos. O agente anunciava o preço escolhido logo antes da pergunta: agora a ferramenta pede para dizer só que o
  prato entrou no cardápio. E "não tira nada dos R$ 80,00" era recusado como número novo: agora esse valor, dito como o dinheiro das compras, vai para a segunda
  leitura, que decide. Só vale depois de um verbo que tira desse dinheiro ("tira dos", "sai dos", "mexe nos"). "Custou R$ 80,00" e "tá nos 80 reais" são
  preço, e a regra recusa antes se a pergunta não tem esse valor; se tem, o leitor decide. "O gás não sai dos 80 reais" dá para ler dos dois jeitos: o leitor aceitou
  uma vez, e a instrução agora manda perguntar. Na conta das compras a exceção não existe, porque lá o sim é aceito sem leitor.

**O que a prova ainda não pega.** Se ela aceita e desiste na mesma mensagem ("Aceito o escondidinho. Desisto."), e o agente cita só a primeira parte, a prova aceita. Já era
assim antes desta decisão. O agente lê a mensagem inteira, e um prato aceito pode ser desfeito depois. No outro sentido, alguns aceites claros ainda pedem mais uma pergunta: "pode
colocar o escondidinho no cardápio por 8,90", sem o "R$", ou "esse prato" no lugar do nome.

**Limite.** A busca de receita continua sendo a parte lenta: o agente lê páginas de verdade, e isso leva tempo. Na bateria do `cb162e8`, as respostas com busca
levaram 26 s na mediana e 62 s na mais lenta. Na anterior, a resposta mais lenta levou 82 s. Na do `4ac25ef`, com duas conversas por vez numa máquina cheia, foram 37 s e 171 s. O tamanho da mensagem depende do modelo seguir a
instrução; nenhum código corta o texto.
