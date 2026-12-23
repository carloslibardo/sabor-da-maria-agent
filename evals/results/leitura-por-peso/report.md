# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 33 | 17 de 18 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 0, vai ao leitor: 20, regras recusam: 31.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | nao | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | O preço de R$ 14/kg é do frango inteiro. Mas para levar menos de 1 kg ela compra um frango pequeno ou cortado ao meio. A menor compra é meio frango, bem mais que os 100 g da anotação, então não dá para levar só o que precisa sem mínimo. |

---

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-sonnet-5-5 | 0 de 33 | 16 de 18 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 0, vai ao leitor: 20, regras recusam: 31.

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-minimo | lift | incerto | vai ao leitor | 100 reais o kg // sim // ah, o mínimo é 500 g | Ela confirmou R$ 100 o kg e disse que o mínimo é 500 g, e isso bate com a anotação. Mas ela nunca disse que o queijo vem em pacotes de 500 g. Pode ser um mínimo pesado na hora, em que ela leva 500 g ou mais pelo peso, ou pode ser pacote fechado de 500 g. A conversa não diz qual dos dois. |
| w-frango-inteiro | lift | nao | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | Ela disse que dá para levar menos de 1 kg, mas só porque há frangos pequenos e o moço corta ao meio. Isso não é pesar a quantidade que ela precisa. A menor compra é um frango pequeno ou meio frango, bem mais que 100 g. Ela também não disse que paga pelo peso exato. |
