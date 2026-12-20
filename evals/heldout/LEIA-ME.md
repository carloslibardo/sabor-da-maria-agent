# Cenários separados

Estes cenários foram escritos a partir do enunciado do desafio, depois que o agente já estava pronto, e entraram no repositório antes de
rodar pela primeira vez. Ninguém ajusta regra, skill ou prompt olhando para o resultado deles. Se um deles mostrar um defeito, o defeito
vira um cenário novo em `evals/scenarios/` e este conjunto continua como está.

Os 14 cenários de `evals/scenarios/` foram usados para desenvolver o agente, então a nota deles é otimista. A nota daqui é a que vale
como estimativa de como o agente se sai numa conversa que ninguém previu.

    python -m evals.run --set heldout --k 3 --auth claude-login
