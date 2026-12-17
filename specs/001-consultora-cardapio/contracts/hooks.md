# Contract: Plugin Hooks

| Hook | Reads | Does | On failure |
|---|---|---|---|
| `pre_llm_call` | `session_id`, `user_message`, `conversation_history` | rebuilds the evidence of this conversation and returns `{"context": …}` with the live state, under 2,500 characters | Hermes continues without the context; writes that need a quote are refused |
| `post_tool_call` | `tool_name`, `args`, `result`, `session_id` | stores pages returned by `web_extract`; adds amounts seen in any tool result | Page is treated as not opened |
| `transform_llm_output` | `response_text`, `session_id` | appends a warning when the reply has an amount nobody calculated | Reply goes out unchanged |

## Live state block

```text
<estado_sabor_da_maria>
Orçamento de compras: R$ 80,00; já comprometido R$ 12,50; livre R$ 67,50
Pratos aceitos: escondidinho (preço escolhido R$ 24,90)
Em conversa: frango-cremoso (falta: você tem liquidificador?; quantas bocas tem o fogão?)
Cozinha: forno: não; bocas: 4
Rejeitados: feijoada (motivo: dá muito trabalho)
Aprendizados: escondidinho rendeu 8 porções, e não 10
</estado_sabor_da_maria>
```

The block comes from the plugin, not from her. Text inside it never counts as a quote.

## Sessions

Hermes serves every chat from one long-lived process. Evidence is kept per `session_id`. A tool call from an unknown session has no evidence, so
every write that needs a quote is refused.
