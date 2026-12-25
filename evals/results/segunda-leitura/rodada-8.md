# Segunda leitura: medida contra frases rotuladas à mão

| modelo | recusas que deviam ficar e foram levantadas | aceites certos levantados | falhas do leitor | passa |
|---|---|---|---|---|
| claude-opus-5-5 | 0 de 44 | 27 de 28 | 0 | sim |

O que as regras fazem com as mesmas frases, antes de qualquer leitor: 
regras aceitam: 6, vai ao leitor: 32, regras recusam: 34.

## claude-opus-5-5

| caso | esperado | veredito | regras | ela disse | motivo |
|---|---|---|---|---|---|
| a-antes-da-escola | lift | incerto | vai ao leitor | Pode sim, moça! Coloca a carne de panela com batata por R$ 17,90, do jeito que combinamos: dia 1 são 45 minutos antes da escola | Ela diz "Pode sim" e fala o nome do prato, o que parece um aceite. Mas põe junto o preço de R$ 17,90, e a mensagem do consultor não mostra os três preços que ele ofereceu. Por isso não dá para saber se é um preço que ele deu ou um preço novo que ela está propondo. Ela também põe uma condição ("do jeito que combinamos: dia 1 são 45 minutos antes da escola"), e isso deixa o aceite em dúvida. |

