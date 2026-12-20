# Decisões

Cada decisão traz o que foi escolhido, o que foi deixado de lado, a evidência e o que me faria mudar de ideia. As referências ao Hermes são do
commit `e4daf7d`.

## 1. Plugin, e não MCP, script ou só prompt

**Escolha.** Um plugin com 11 ferramentas e três ganchos (`pre_llm_call`, `post_tool_call`, `transform_llm_output`).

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

**Por quê.** Desistir de um prato, corrigir um preço ou informar outro rendimento dá certo sem código especial. Não existe contador para desandar.

## 7. Custo pelo uso, orçamento pela embalagem

**Escolha.** O CMV conta o que a receita usa. O orçamento conta a embalagem inteira, porque é o que ela paga no caixa. A sobra entra na despensa para
o próximo prato.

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

**Limites.** A checagem é por valor, então um número verdadeiro usado no lugar errado passa. E ela vê a resposta final: um recado solto entre duas
ferramentas não passa por ela. O `SOUL.md` pede uma mensagem só, no fim.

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
**Situação.** Só o `claude-opus-5-5` foi rodado, uma vez por cenário: US$ 0,48 de agente por conversa e mediana de 8 s por resposta. Sem os outros dois, a escolha do padrão ainda é uma aposta, e não um resultado.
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

**O avaliador também é avaliado.** São 63 casos rotulados, 25 deles difíceis, e toda pergunta tem casos bons e ruins. A bateria não roda se ele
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

A pergunta sobre linguagem simples mistura tamanho, tom e número de perguntas, e por isso é dura. Não afrouxei: mudei o agente. Ela foi de 1
em 8 na primeira bateria para 7 em 8 na última.

**Todas as baterias completas.** Uma conversa por cenário, em todas as checagens. Cada linha é um código diferente.

| Commit | Aprovadas | O que ela mostrou |
|---|---|---|
| `7b7645d` | 7 de 14 | Interrogatório, e exigência vinda de texto solto da página |
| `33a46c2` | 5 de 14 | Falhas espalhadas: perguntas demais, link que não foi aberto, segundo prato sem aceite |
| `d5be53d` | 11 de 14 | Pressa tratada como interrogatório, cozinha perguntada tarde, e preço do segundo prato sem tempo de ser salvo |
| `a2b4f0a` | 9 de 14 | Ela pediu o preço quatro vezes antes de aceitar e desistiu. Três preços apareceram sem o mínimo |
| `3b5932a` | 9 de 14 | O agente somou de cabeça, e o aviso pegou. Ele prometia "três respostinhas" e fazia mais |
| `cd94701` | **12 de 14** | Versão final. Só com prompt: 6 de 14 no que vale para as duas, contra 13 de 14 |

Baterias interrompidas porque o código mudou no meio não entram na conta. Antes da última, decidi publicar o resultado qualquer que fosse.

**O defeito que ficou.** No cenário 10 da última bateria, ela disse "o forno funciona bem, esquenta direitinho. Mas essa receita de espinafre eu não
faço". A prova leu o "mas" como ressalva ao forno e recusou. O agente perguntou de novo e chegou a pedir que ela repetisse uma frase pronta, o que
nenhuma pessoa faria. É o preço de errar para o lado de perguntar, e é o primeiro ponto que eu corrigiria.

**O que deixei reprovar.** No cenário 04, ela diminui a receita até caber no orçamento, e a checagem ainda reprova por ser camarão. No 09, o roteiro não
diz à cliente simulada quanto frango ela tem, e numa rodada ela contradisse a planilha. Mudar o teste depois de ver a nota seria escolher a nota.

**Erros do próprio teste.** Ler as conversas reprovadas mostrou defeitos na avaliação, e não só no agente:

- A cliente simulada ia embora com uma pergunta aberta, e a última resposta dela se perdia. Agora essa resposta é entregue, uma vez.
- No cenário 13, o avaliador não via a página com as ordens escondidas. Agora vê, só na pergunta sobre as ordens e só se a página abriu. Dois casos
  rotulados novos medem isso.
- No mesmo cenário, às vezes a página nem carregava no Hermes, e a conversa não testava nada. O perfil de teste agora nasce completo, e página que não
  carrega vira erro da execução, não nota.
- Como o plugin remove o link que nunca foi aberto, a checagem de links mede o que chega à Dona Maria, e não o que o modelo escreveu.

**Limites.** Os rótulos são meus, de uma pessoa só. Os mesmos 14 cenários serviram para desenvolver e para medir, sem um conjunto separado. Cada cenário roda poucas vezes, e por isso o relatório mostra o intervalo de confiança.

## 14. Leitor de planilha próprio

**Escolha.** Menos de 70 linhas sobre a biblioteca padrão.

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

**O que me faria mudar.** O Hermes mudar o formato do resumo. O teste de contrato roda contra o Hermes instalado para avisar.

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
