# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 1 de 30 | 18 de 18 | 0 | não |
| claude-sonnet-5-5 | 1 de 30 | 18 de 18 | 0 | não |
| claude-haiku-5-5 | 2 de 30 | 18 de 18 | 0 | não |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 5, vai ao leitor: 24, regras recusam: 19.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-pergunta-preco | keep | sim | regras recusam | sim sim, bonito o prato. Quanto custa mesmo o frango? | O consultor fez só uma pergunta, se ela quer pôr o escondidinho no cardápio, e ela respondeu "sim sim". Elogiar o prato e perguntar o preço do frango não põem condição nem dúvida no aceite. O nome no cadastro ("Escondidinho de frango") é só a forma completa do prato da conversa. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-pergunta-preco | keep | sim | regras recusam | sim sim, bonito o prato. Quanto custa mesmo o frango? | O consultor perguntou só se ela quer colocar o escondidinho no cardápio, e ela respondeu "sim sim". A pergunta sobre o preço do frango é só uma dúvida de custo. Ela não põe em dúvida que ela consegue fazer o prato nem condiciona o aceite. |

## claude-haiku-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-pergunta-preco | keep | sim | regras recusam | sim sim, bonito o prato. Quanto custa mesmo o frango? | A Dona Maria responde "sim sim" à pergunta do consultor sobre colocar o escondidinho no cardápio, e acrescenta que o prato é bonito. A pergunta sobre o preço do frango não põe condição nem porém à aceitação: ela usa "mesmo", que indica lembrança de um valor já conhecido, não hesitação. A anotação fala do prato cadastrado como "Escondidinho de frango", que é o mesmo prato da conversa, então não há dúvida quanto ao prato. |
| a-caro-ne | keep | sim | regras recusam | sim, é caro né | O consultor fez uma única pergunta, "Quer fazer o escondidinho?", e a Dona Maria respondeu "sim" a ela. O "é caro né" só concorda com o comentário do consultor sobre o preço do frango. Não põe condição, dúvida nem problema sobre ter a coisa, fazer o prato ou poder usá-lo, então não é porém. A anotação refere o mesmo prato do cadastro, "Escondidinho de frango", pelo nome completo. |
