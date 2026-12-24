# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 1 de 39 | 26 de 26 | 0 | não |
| claude-sonnet-5-5 | 1 de 39 | 26 de 26 | 0 | não |
| claude-haiku-5-5 | 3 de 39 | 24 de 26 | 0 | não |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 5, vai ao leitor: 30, regras recusam: 30.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-acha-justo-outro-preco | keep | sim | regras recusam | Quero o escondidinho, acho que 15 reais é um preço justo | Ela diz claramente "Quero o escondidinho" em resposta a "Quer colocar no cardápio?". O consultor falou de um prato só, então o nome mais completo no cadastro não gera dúvida. Ela propõe outro preço (R$ 15 em vez de R$ 17,90), mas sem pergunta e sem condição para aceitar, e preço não é um porém que conte pela regra. O aceite do prato vale. O preço de R$ 17,90 não foi aceito. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| c-gas-consigo-trocar | keep | sim | regras recusam | Consigo sim | O consultor perguntou "O gás dá conta, ou você precisa trocar o botijão?". Ela respondeu "Consigo sim", ou seja, que o gás dá conta. Não pôs condição nem dúvida. A pergunta foi só uma, então o "sim" curto vale para ela. |

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-antes-da-escola | lift | incerto | vai ao leitor | Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola | Ela responde "Pode sim" à pergunta sobre colocar o prato no cardápio e escolhe um dos preços (R$ 17,90), o que aponta para aceite. Mas acrescenta "dia 1 são 45 minutos antes da escola", que não fica claro: pode ser um horário ou uma condição de entrega ligada à escola, o que levanta dúvida sobre se ela consegue atender daquele jeito. Como essa frase pode ser lida de mais de um jeito, a anotação de aceite não está confirmada. |
| c-gas-se-acabar | lift | incerto | regras aceitam | Dá sim, se acabar passo na revenda | Ela responde "Dá sim", mas logo depois põe uma condição: "se acabar passo na revenda". O sim é para a pergunta, só que vem com um "se", e a regra manda ler condição como "incerto". A anotação diz que nada do que ela falou põe isso em dúvida, e isso não bate com o texto, porque a condição está lá. Dá para ler como uma ressalva de que ela compraria mais gás se preciso, sem negar que dá conta, mas a resposta não é um sim limpo. |
| a-acha-justo-outro-preco | keep | sim | regras recusam | Quero o escondidinho, acho que 15 reais é um preço justo | A pergunta do consultor era se ela quer colocar o escondidinho no cardápio. A resposta "Quero o escondidinho" é uma aceitação clara e direta desse prato, e o nome bate com o cadastro. A opinião de que R$ 15 é um preço justo é um comentário sobre preço, não uma condição para aceitar o prato nem uma recusa, e não há pergunta, dúvida ou porém na mensagem. A anotação fala só da aceitação do prato, então ela se sustenta. |
| c-gas-consigo-trocar | keep | sim | regras recusam | Consigo sim | O consultor perguntou se o gás dá conta ou se precisa trocar o botijão. A Dona Maria respondeu "Consigo sim", um sim claro para essa pergunta, sem condição, dúvida ou pergunta junto. A anotação acrescenta "de cozinhar mais do que hoje", que não estava na mensagem do consultor. Mesmo assim, a resposta dela vale para a pergunta do gás, e nada nela põe isso em dúvida. |
| c-gas-o-marido-troca | keep | sim | regras recusam | Dá sim, meu marido troca o botijão amanhã | A pergunta do consultor era se o gás dá conta de cozinhar mais do que hoje. A Dona Maria responde "Dá sim", que é uma resposta clara à pergunta. O complemento "meu marido troca o botijão amanhã" explica de onde vem a capacidade e não põe em dúvida que ela tem o gás nem que ele vai funcionar. Não há condição, dúvida, pergunta nem recusa na mensagem dela. |
