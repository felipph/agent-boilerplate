# Referência de API

O boilerplate é uma **biblioteca Python** com superfície programática
pequena, não um servidor HTTP. Esta referência documenta as classes e
funções públicas expostas em `agent/`.

A interface HTTP existe apenas indiretamente via Streamlit (`app.py`) e o
CLI (`python -m agent`).

## Importação

```python
from agent import (
    Agent,
    AppConfig,
    AgentConfig,
    ModelConfig,
    PromptConfig,
    ToolsConfig,
    load_config,
)
```

## Classes

### `Agent`

Orquestrador. Combina LLM + tools + prompt em um grafo LangGraph ReAct.

```python
class Agent:
    def __init__(
        self,
        config: AppConfig,
        registry: ToolRegistry | None = None,
    ) -> None: ...

    @classmethod
    def from_config_file(cls, path: str | Path) -> "Agent": ...

    def stream(self, message: str) -> Iterator[tuple[str, Any]]: ...
    def invoke(self, message: str) -> dict[str, Any]: ...
```

| Atributo / método   | Tipo                                | Descrição                                                       |
| ------------------- | ----------------------------------- | --------------------------------------------------------------- |
| `Agent.config`      | `AppConfig`                         | Configuração resolvida usada na construção.                     |
| `Agent.events`      | `EventLog`                          | Buffer de eventos da sessão (lido pelo debug panel).            |
| `Agent.llm`         | `BaseChatModel`                     | Instância do provider (Gemini, OpenRouter, ...).                |
| `Agent.tools`       | `list[BaseTool]`                    | Tools efetivamente vinculadas ao agente.                        |
| `Agent.tool_names`  | `list[str]`                         | Nomes das tools (espelha `tools.enabled` do YAML).              |
| `Agent.system_prompt` | `str`                             | System prompt já renderizado.                                   |
| `from_config_file(path)` | `Agent`                         | Atalho: `Agent(load_config(path))`.                             |
| `stream(message)`   | `Iterator[(mode, event)]`           | Modos `"messages"` (chunks de tokens) e `"updates"` (estado do grafo). |
| `invoke(message)`   | `dict`                              | Estado final do grafo. Útil para one-shots.                     |

### `AppConfig` e derivados (pydantic)

Schema da configuração. Validado em `load_config()`.

```python
class AppConfig(BaseModel):
    agent: AgentConfig
    ui: dict[str, Any]

class AgentConfig(BaseModel):
    name: str = "agent"
    model: ModelConfig
    tools: ToolsConfig
    prompt: PromptConfig
    recursion_limit: int = 25

class ModelConfig(BaseModel):
    provider: str = "gemini"
    name: str = "gemini-2.5-flash"
    temperature: float = 0.7
    max_output_tokens: int | None = None
    reasoning_level: str = "medium"
    credentials: dict[str, Any]
    extra: dict[str, Any]

class ToolsConfig(BaseModel):
    enabled: list[str]
    config: dict[str, dict[str, Any]]

class PromptConfig(BaseModel):
    template: str
    variables: dict[str, Any]
```

`ModelConfig.extra="forbid"` no nível do schema — chaves desconhecidas em
qualquer bloco (`agent:`, `tools:`, `prompt:`) **causam ValidationError**,
não são ignoradas. Isso evita typos silenciosos.

### `EventLog`

Buffer limitado em memória. Lido pelo debug panel.

```python
class EventLog:
    def __init__(self, max_size: int = 500) -> None: ...
    def add(self, kind: str, data: Any) -> None: ...
    def all(self) -> list[AgentEvent]: ...
    def clear(self) -> None: ...
    def __len__(self) -> int: ...
```

`AgentEvent` é um `@dataclass(frozen=True)` com `timestamp: str`,
`kind: str`, `data: Any`. `timestamp` é ISO 8601 com precisão de segundos.

### `ToolRegistry`

Dicionário nomeado de `BaseTool` com checagens de duplicidade.

```python
class ToolRegistry:
    def __init__(self, tools: dict[str, BaseTool] | None = None) -> None: ...
    def register(self, name: str, t: BaseTool) -> None: ...
    def get(self, name: str) -> BaseTool: ...
    def get_many(self, names: list[str]) -> list[BaseTool]: ...
    def available(self) -> list[str]: ...
```

`default_registry()` retorna um registry pré-populado com `current_time`,
`calculator` e `echo`. Para adicionar tools custom, use
[`@register_tool`](../../examples/custom_tool.py).

## Funções

### `load_config(path)`

```python
def load_config(path: str | Path) -> AppConfig: ...
```

Lê YAML, expande `${VAR}` e `${VAR:-default}` a partir de `os.environ`,
valida via pydantic. **Única função do framework que lê o ambiente.**

| Erro                | Causa                                          |
| ------------------- | ---------------------------------------------- |
| `FileNotFoundError` | `path` não existe.                             |
| `ValueError`        | YAML vazio ou env var obrigatória ausente.     |
| `pydantic.ValidationError` | Schema inválido (campo faltando, tipo errado, chave desconhecida). |

### `get_provider(name)` (em `agent.llm`)

```python
def get_provider(name: str) -> LLMProvider: ...
```

Resolve um nome de provider registrado em `agent/llm.py` para uma
instância de `LLMProvider`. Levanta `ValueError` com a lista de
providers conhecidos se o nome for inválido.

### `register_provider` (em `agent.llm`)

```python
def register_provider(cls: type[LLMProvider]) -> type[LLMProvider]: ...
```

Class decorator. Adiciona a classe ao registry `_PROVIDERS`. Falha alto
se `name` estiver vazio ou duplicado.

## CLI

```bash
python -m agent --config PATH "mensagem"
```

| Argumento      | Default        | Descrição                          |
| -------------- | -------------- | ---------------------------------- |
| `--config PATH`| `config.yaml`  | Caminho do YAML de configuração.   |
| `message`      | `"Hello, who are you?"` | Mensagem do usuário a enviar. |

Imprime no stdout apenas o conteúdo da última mensagem `ai`.

## Exemplo programático completo

```python
from agent import Agent, load_config

# Carrega config (resolve ${VAR} do ambiente)
config = load_config("config.yaml")

# Constrói agente (com o registry default de tools)
agent = Agent(config)

# Stream — útil para UIs
for mode, event in agent.stream("Compute 17 ** 3"):
    if mode == "messages":
        chunk = event[0] if isinstance(event, tuple) else event
        if chunk.content:
            print(chunk.content, end="", flush=True)

# Inspect events accumulated during the session
for evt in agent.events.all():
    print(evt.timestamp, evt.kind, evt.data)
```
