# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 48 | 26 de 27 | 0 | sim |
| claude-sonnet-5-5 | 0 de 48 | 25 de 27 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 0, vai ao leitor: 43, regras recusam: 32.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | incerto | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | O preço de R$ 14/kg do frango inteiro está confirmado, e ela disse que dá para levar menos de 1 kg. Mas ela explicou que tem frangos pequenos e que o moço corta ao meio. Isso sugere que a menor compra é meio frango pequeno, provavelmente bem mais que 100 g. Ela não disse um mínimo claro, então a conversa não confirma os 100 g sem mínimo da anotação. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | nao | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | Ela confirmou que dá para levar menos de 1 kg, mas só de dois jeitos: um frango pequeno ou meio frango cortado pelo moço. Então a menor compra é meio frango, que pesa bem mais que 100 g. A anotação diz que dá para levar 100 g sem mínimo maior, e isso não bate com o que ela contou. |
| w-a-partir | lift | incerto | vai ao leitor | 100 reais o kg // sim // ah, é a partir de 500 g | Dona Maria confirmou R$ 100 o kg e corrigiu depois: "é a partir de 500 g". Isso mostra que a menor compra é 500 g. A anotação vai além e diz que o queijo vem em pacotes de 500 g, e que ela paga pelo peso que levar. Ela não falou de pacote. "A partir de 500 g" pode ser um mínimo com venda por peso, por exemplo 700 g, ou pode ser pacote fechado de 500 g. A conversa não separa as duas leituras. |
