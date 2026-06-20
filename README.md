# Agent Boilerplate

Boilerplate pequeno e explícito para agentes LangChain com playground Streamlit.
Provider, modelo, tools, prompt e credenciais — tudo configurado em um único YAML.

## Visão geral

Construído com Python 3.12+, LangChain 0.3+ e LangGraph 0.2+. O framework
nunca lê variáveis de ambiente: o `config.yaml` é a única fonte de
verdade, e secrets chegam via expansão `${VAR}` no load.

A adição de um provider de LLM é uma subclasse de `LLMProvider` em
`agent/llm.py`. A adição de uma tool é uma função decorada com
`@register_tool`. Nenhuma outra parte do código muda.

A UI é desacoplada — playground Streamlit com painel de debug completo
(config resolvida, prompt renderizado, todos os eventos da sessão).

## Funcionalidades

- **Provider de LLM plugável.** Gemini e OpenRouter inclusos; OpenAI /
  Anthropic / Bedrock são uma subclasse cada (ver
  [docs/arquitetura.md](docs/arquitetura.md)).
- **Modelo configurável** (qualquer um suportado pelo provider).
- **`reasoning_level` configurável** (`low` / `medium` / `high` —
  mapeado para `thinking_budget` no Gemini e `reasoning.effort` no
  OpenRouter).
- **Tools configuráveis.** Built-ins + tools custom via decorator ou
  registro manual.
- **System prompt em Jinja2** com `StrictUndefined` (variável faltando
  **falha alto**, não vira string vazia).
- **Painel de debug no Streamlit** mostrando config resolvida, prompt
  renderizado e o stream completo de eventos.

## Estrutura do projeto

```bash
.
├── agent/                  # Pacote do framework
│   ├── __init__.py         # Superfície pública
│   ├── __main__.py         # `python -m agent` CLI
│   ├── agent.py            # Orquestrador (LangGraph ReAct)
│   ├── config.py           # Loader YAML + pydantic + expansão ${VAR}
│   ├── llm.py              # LLMProvider ABC + Gemini + OpenRouter
│   ├── tools.py            # ToolRegistry + built-ins
│   ├── prompts.py          # Render Jinja2 do system prompt
│   └── events.py           # Buffer em memória para o debug panel
├── examples/
│   └── custom_tool.py      # Como adicionar tools
├── app.py                  # Playground Streamlit
├── config.example.yaml     # Copie para config.yaml e edite
├── AGENTS.md               # Instruções para AI agents
├── CONTRIBUTING.md         # Como contribuir
├── docs/                   # Documentação completa
└── pyproject.toml          # Dependências e metadados
```

## Pré-requisitos

- **Python 3.12+**
- **uv 0.4+** (recomendado) ou `pip` + `venv`
- Chave de API de pelo menos um provider: [Gemini](https://aistudio.google.com/apikey)
  ou [OpenRouter](https://openrouter.ai/keys)

## Stack principal

- **LangChain 0.3+**: `BaseChatModel`, `BaseTool`, mensagens
- **LangGraph 0.2+**: `create_react_agent` (loop ReAct)
- **Streamlit 1.36+**: playground UI
- **Pydantic 2.7+**: validação de schema da config
- **Jinja2 3.1+**: render do system prompt

## Instalação

```bash
git clone <url-do-fork>
cd agent-boilerplate
uv sync
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# Crie um .env na raiz (carregado automaticamente por load_config):
echo 'GEMINI_API_KEY="sua-chave-aqui"' > .env

# Ou exporte no shell — exports do shell sempre vencem o .env.
# export GEMINI_API_KEY="sua-chave-aqui"

cp config.example.yaml config.yaml
```

Variáveis de ambiente (chaves de API, etc.) podem ir em `.env` na raiz
do projeto (carregado automaticamente via `python-dotenv`) ou ser
exportadas no shell. O `.gitignore` já protege `.env` e `config.yaml`.

## Uso

### Playground Streamlit

```bash
streamlit run app.py
```

Abra `http://localhost:8501`. Chat à esquerda, painel de debug (Config,
Prompt, Events) na sidebar.

### CLI one-shot

```bash
python -m agent --config config.yaml "What is 23 * 47?"
```

Útil para smoke-test rápido sem subir o Streamlit.

### Programático

```python
from agent import Agent

agent = Agent.from_config_file("config.yaml")
result = agent.invoke("Compute 17 ** 3")
print(result["messages"][-1].content)

for mode, event in agent.stream("Hello"):
    if mode == "messages":
        print(event[0].content, end="", flush=True)
```

## Documentação

Tudo vive em [`docs/`](docs/):

| Documento | O que responde |
| --------- | -------------- |
| [Primeiros passos](docs/primeiros-passos.md) | Como rodar localmente em < 30 min |
| [Arquitetura](docs/arquitetura.md) | Componentes, fluxo de dados, decisões-chave |
| [Configuração](docs/guias/configuracao.md) | Como dirigir o agente por YAML por ambiente |
| [Deploy](docs/guias/deploy.md) | Como tirar do local e colocar em produção |
| [Solução de problemas](docs/guias/solucao-de-problemas.md) | Diagnóstico de erros comuns |
| [Runbook](docs/guias/runbook.md) | Operação e resposta a incidentes |
| [Referência de API](docs/referencia/api.md) | `Agent`, `AppConfig`, classes públicas |
| [Variáveis de ambiente](docs/referencia/variaveis-de-ambiente.md) | `${VAR}` conhecidos |
| [ADRs](docs/adr/) | Decisões de arquitetura (MADR 4.0) |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Como contribuir |

## Adicionando um provider de LLM

Subclasse `LLMProvider` em `agent/llm.py`:

```python
from agent.config import ModelConfig
from agent.llm import LLMProvider, register_provider
from langchain_openai import ChatOpenAI


@register_provider
class MyProvider(LLMProvider):
    name = "my_provider"

    def create(self, config: ModelConfig) -> ChatOpenAI:
        api_key = config.credentials.get("api_key")
        if not api_key:
            raise ValueError("MyProvider requires credentials.api_key")
        return ChatOpenAI(
            model=config.name,
            temperature=config.temperature,
            api_key=api_key,
            **config.extra,
        )
```

YAML:

```yaml
model:
  provider: my_provider
  name: gpt-4o-mini
  credentials:
    api_key: ${MY_PROVIDER_API_KEY}
```

Sem mudanças em mais lugar nenhum. Para mais exemplos, veja
`OpenRouterProvider` em [`agent/llm.py`](agent/llm.py).

## Adicionando tools custom

```python
# my_tools.py
from agent.tools import register_tool

@register_tool("reverse")
def reverse(text: str) -> str:
    """Reverte o texto de entrada."""
    return text[::-1]
```

Importe `my_tools` antes de construir o `Agent` (em `app.py` ou
entrypoint custom) e liste a tool no YAML:

```yaml
tools:
  enabled:
    - reverse
```

Para registro manual e outros caminhos, veja
[`examples/custom_tool.py`](examples/custom_tool.py).

## Mantenedores

Este é um boilerplate aberto. Mantenedor principal: veja
[`pyproject.toml`](pyproject.toml) campo `authors`.

## Licença

Este boilerplate não traz licença. Adicione um arquivo `LICENSE` ao seu
fork com a licença que fizer sentido para o seu projeto (MIT,
Apache-2.0, proprietária, etc.).
