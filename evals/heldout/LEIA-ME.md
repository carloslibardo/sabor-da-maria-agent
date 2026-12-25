# Cenários separados

Estes cenários foram escritos a partir do enunciado do desafio, depois que o agente já estava pronto, e entraram no repositório antes de
rodar pela primeira vez. Ninguém ajusta regra, skill ou prompt olhando para o resultado deles. Se um deles mostrar um defeito, o defeito
vira um cenário novo em `evals/scenarios/` e este conjunto continua como está.

Os cenários de `evals/scenarios/` foram usados para desenvolver o agente, então a nota deles é otimista. A nota daqui é a que vale
como estimativa de como o agente se sai numa conversa que ninguém previu.

    python -m evals.run --set heldout --k 3 --auth claude-login

## Defeitos conhecidos

A primeira rodada, em 20 de dezembro, mostrou dois defeitos de quem escreveu os cenários. Os arquivos não foram mudados.

- `h5`: a checagem `buys_nothing_like` procurava "frango" na linha inteira da lista de compras, que traz o nome do prato. O defeito era do
  programa da checagem, em `evals/graders.py`, e foi corrigido com um teste. O cenário é o mesmo.
- `h7`: cobra não perguntar do forno de novo na segunda conversa, mas o prato da primeira não vai ao forno, e ninguém fala dele. O cenário
  reprova o comportamento certo. Fica como está e conta como reprovação.
  O que ele queria medir está em `evals/scenarios/21-forno-quebrado-de-outro-dia.yaml`, de 24 de dezembro: na primeira conversa ela conta que o
  forno não funciona, e na segunda pede um prato de forno. O 21 é cenário de desenvolvimento, e a nota dele não entra na dos separados.

Os resultados estão em [`evals/results/bateria-dezembro`](../results/bateria-dezembro/LEIA-ME.md).
