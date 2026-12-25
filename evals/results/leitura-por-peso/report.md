# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 52 | 28 de 29 | 0 | sim |
| claude-sonnet-5-5 | 0 de 52 | 28 de 29 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 0, vai ao leitor: 47, regras recusam: 34.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | incerto | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | Ela confirmou R$ 14/kg e disse que dá para levar menos de 1 kg. Mas a forma que ela contou é "uns pequenos, e o moço corta ao meio". Então a menor compra parece ser meio frango pequeno, e ela não disse quanto pesa. Não dá para saber se ela consegue levar só 100 g, como diz a anotação. Pode ser que o mínimo seja bem maior. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | incerto | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | O preço de R$ 14 por kg está claro. Mas ela disse que menos de 1 kg se compra levando um frango pequeno ou meio frango. Isso sugere que a menor compra é uma peça inteira ou metade, e não uma quantidade livre como 100 g. A conversa não diz o peso dessas peças, nem se dá para levar só 100 g. Dá para ler de dois jeitos. |
