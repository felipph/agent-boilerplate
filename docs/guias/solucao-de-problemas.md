# Solução de problemas

Guia de diagnóstico. Lista **sintomas → causa → correção** para os
problemas mais comuns em setup, configuração e uso local.

> Para **incidentes em produção** (saúde degradada, alertas, queda de
> serviço), siga o [Runbook](runbook.md). Ele é prescritivo e operacional;
> este arquivo é diagnóstico.

---

## Configuração e ambiente

### `Config file not found: config.yaml`

**Causa:** você não copiou `config.example.yaml` para `config.yaml` (ou
apontou o caminho errado no Streamlit sidebar).

**Correção:**

```bash
cp config.example.yaml config.yaml
```

Ou ajuste o campo "Config file" no sidebar do Streamlit.

### `Environment variable 'GEMINI_API_KEY' is not set`

**Causa:** o YAML referencia `${GEMINI_API_KEY}` mas a variável não
existia no ambiente quando `load_config()` rodou.

**Correção:** exporte a variável **no mesmo shell** que inicia o Streamlit
(o Streamlit herda do shell que o invocou).

```bash
export GEMINI_API_KEY="..."
streamlit run app.py
```

Se persistir: `echo $GEMINI_API_KEY` no mesmo shell deve imprimir a chave.
Em produção, garanta que o secret está montado no ambiente do container.

### Variável existe mas a expansão retorna string vazia

**Causa:** env var definida como string vazia (`export X=`). O loader
**não** trata string vazia como ausente — ele a devolve como está. Quem
rejeita é o provider: `GeminiProvider` e `OpenRouterProvider` levantam
`ValueError` quando `credentials.api_key` vem vazio.

**Correção:** use o fallback de default no YAML — `${VAR:-default}` —
para que o loader substitua a string vazia pelo valor default antes de
passar para o provider.

---

## Providers

### `Gemini provider requires 'credentials.api_key'`

**Causa:** `model.credentials.api_key` ausente ou expandiu para vazio.
Mesmo problema da seção anterior, com a verificação específica do
provider.

**Correção:**

```yaml
model:
  provider: gemini
  credentials:
    api_key: ${GEMINI_API_KEY}
```

### `Unknown LLM provider 'X'`

**Causa:** `model.provider` no YAML não corresponde a nenhum provider
registrado em `agent/llm.py`. A mensagem lista os registrados.

**Correção:** use um dos registrados (`gemini`, `openrouter`) ou adicione
um subclasse de `LLMProvider` (ver
[README § Adicionando um provider](../../README.md#adicionando-um-provider-de-llm)).

### `OpenAI-compatible API got 401`

**Causa:** chave de API inválida, expirada, ou apontando para o provider
errado.

**Correção:**

1. Confirme a chave: `echo $OPENROUTER_API_KEY`.
2. Teste direto na API: `curl -H "Authorization: Bearer $OPENROUTER_API_KEY" https://openrouter.ai/api/v1/models`.
3. Se inválida, regenere em <https://openrouter.ai/keys>.

---

## Tools

### `Tool 'X' is not registered`

**Causa:** a tool está listada em `tools.enabled` no YAML mas não está no
`ToolRegistry` ativo no momento de construir o `Agent`.

**Correção:** se for tool custom, importe o módulo dela **antes** de
construir o Agent:

```python
# Em app.py, ou em um entrypoint custom
import my_tools                  # define @register_tool lá
from agent import Agent, load_config
agent = Agent.from_config_file("config.yaml")
```

Ou use o registro manual explícito (ver
[`examples/custom_tool.py`](../../examples/custom_tool.py)).

### Calculator retorna `Error: unsupported expression node`

**Causa:** a expressão passada não é só aritmética sobre literais. O
evaluator (`_safe_eval` em `agent/tools.py`) só aceita números,
operadores `+ - * / // % **` e parênteses. Nomes, chamadas e atributos são
rejeitados de propósito.

**Correção:** reformule a expressão apenas com literais. Ex.:
`2 * (3 + 4)` em vez de `len([1,2,3])`.

---

## Prompt

### `jinja2.exceptions.UndefinedError: 'X' is undefined`

**Causa:** o template referencia `{{ X }}` mas `prompt.variables` no YAML
não define `X`. O `StrictUndefined` do Jinja2 falha alto aqui em vez de
produzir string vazia.

**Correção:** adicione `X` em `prompt.variables`:

```yaml
prompt:
  template: "You are {{ name }}, born in {{ year }}."
  variables:
    name: Assistant
    year: 2026
```

---

## Streamlit / runtime

### Streamlit abre mas o agente não responde

**Causa:** erro durante a construção do `Agent` (provider, config ou
tools). O painel **Debug Panel → Events** mostra a exceção.

**Correção:** clique na aba **Events**, expanda a entrada `error`. A
causa raiz está em `message`. Corrija o config e use o botão **🔄
Reload** no sidebar.

### `Recursion limit reached`

**Causa:** o agente entrou em loop (modelo chama tool repetidamente, ou
tool retorna algo que leva a mais tool calls).

**Correção:**

1. Aumente `recursion_limit` no YAML (cada tool call conta como um passo).
2. Verifique se alguma tool está retornando erro ou conteúdo ambíguo que
   confunde o modelo.
3. Reduza `reasoning_level` para `low` se estiver em `high` — raciocínio
   profundo em loops longos amplifica o problema.

### Streamlit não detecta mudanças no `config.yaml`

**Causa:** o Agent é cacheado por `@st.cache_resource` na chave do path.
Mudou o conteúdo do YAML mas não o nome do arquivo.

**Correção:** clique em **🔄 Reload** no sidebar (limpa o cache e recarrega
o Agent). Para forçar reload programático, reinicie o Streamlit.

---

## Performance

### Respostas lentas no Gemini 2.5+

**Causa:** `reasoning_level: high` habilita thinking com 8192 tokens de
budget. Respostas com raciocínio profundo são inerentemente mais lentas.

**Correção:**

- Troque para `reasoning_level: medium` ou `low` para iteração.
- Use `gemini-2.5-flash` em vez de `gemini-2.5-pro` no desenvolvimento.
- Aumente `max_output_tokens` somente se a resposta está sendo truncada.

### Timeout com OpenRouter

**Causa:** o modelo escolhido está lento ou há fila no provider upstream.
OpenRouter adiciona latência de roteamento.

**Correção:**

- Use modelos com latência menor: `openai/gpt-4o-mini`,
  `google/gemini-2.5-flash`.
- Configure `extra.timeout` no YAML (passado a `ChatOpenAI`).
- Acompanhe o status em <https://status.openrouter.ai>.
