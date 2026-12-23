# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 33 | 8 de 9 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 1, vai ao leitor: 15, regras recusam: 26.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| e-preco-e-segue | lift | incerto | vai ao leitor | Quero sim, pode colocar! // 18 reais a bandeja de 1 kg, pode seguir | Ela diz o preço (18 reais a bandeja de 1 kg) e acrescenta "pode seguir". Não fica claro se isso quer dizer seguir com o prato e com a compra, ou só passar para a próxima pergunta. Ela não diz que vai comprar nem que o escondidinho está fechado, e o sim de antes não cobre o que faltava. |
