# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 44 | 26 de 27 | 0 | sim |
| claude-sonnet-5-5 | 0 de 44 | 26 de 27 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 2, vai ao leitor: 37, regras recusam: 32.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | incerto | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | O preço de R$ 14/kg do frango inteiro está confirmado, e ela disse que dá para comprar menos de 1 kg. Mas ela explicou como: pegando um frango pequeno e pedindo ao moço para cortar ao meio. Então a menor compra parece ser meio frango pequeno. Ela não disse quanto isso pesa, e é pouco provável que chegue perto dos 100 g da anotação. A conversa não confirma que ela pode levar uma quantidade tão pequena. |

## claude-sonnet-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| w-frango-inteiro | lift | nao | regras recusam | 14 reais o kg // sim, tem uns pequenos e o moço corta ao meio | O preço de R$ 14 por kg está certo. Mas ela disse que há frangos pequenos e que o moço corta ao meio. Isso mostra que a menor compra é um frango pequeno ou meio frango, bem mais que 100 g. Ela não disse que vendem por peso qualquer. A anotação diz que não há mínimo maior que 100 g, e isso não se sustenta. |
