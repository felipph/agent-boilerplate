# Arquitetura

Visão geral do sistema: como os módulos se compõem, por que existem e o que
cada peça é responsável. Detalhes de cada provider e tool estão nos
respectivos `agent/llm.py` e `agent/tools.py`.

## Visão geral

O boilerplate é um agente ReAct (Reason + Act) baseado em LangGraph,
embrulhado por uma camada de configuração em YAML e uma UI em Streamlit.
Toda decisão operacional (qual modelo, quais tools, qual system prompt,
quais segredos) vive em um único arquivo `config.yaml` — o código do
framework nunca lê variáveis de ambiente diretamente.

A adição de um provider de LLM é uma subclasse de `LLMProvider` em
`agent/llm.py`. A adição de uma tool é uma função decorada com
`@register_tool`. Nenhuma outra parte do código precisa mudar.

## Diagrama do sistema

```mermaid
flowchart TB
    subgraph boundary ["config.yaml (única fonte)"]
        YAML[("config.yaml<br/>+ ${VAR} expansão")]
    end

    subgraph framework ["Pacote agent/"]
        LOADER["config.load_config()<br/>YAML → AppConfig"]
        PROV["LLMProvider registry<br/>Gemini · OpenRouter · ..."]
        AGENT["Agent<br/>orquestrador"]
        TOOLS["ToolRegistry<br/>built-ins + custom"]
        PROMPT["prompts.render_prompt<br/>Jinja2 StrictUndefined"]
        EVENTS["EventLog<br/>bounded deque"]
    end

    subgraph external ["Externo"]
        LG["LangGraph<br/>create_react_agent"]
        LLM["Provider LLM<br/>Gemini · OpenRouter · ..."]
        TSDK["Tools<br/>current_time · calculator · ..."]
    end

    subgraph ui ["app.py"]
        ST["Streamlit<br/>chat + debug panel"]
    end

    YAML -->|load| LOADER
    LOADER -->|AppConfig| AGENT
    PROV -->|create config| AGENT
    TOOLS -->|get_many| AGENT
    PROMPT -->|rendered system prompt| AGENT
    AGENT -->|stream| LG
    LG <-->|chat| LLM
    LG <-->|tool calls| TSDK
    AGENT -->|records| EVENTS
    EVENTS -->|reads| ST
```

## Componentes

**`agent/config.py`** — loader de YAML.
Lê o arquivo, expande `${VAR}` a partir de `os.environ`, valida via
pydantic. **Único módulo que toca em `os.environ`.** Exports: `load_config`,
`AppConfig`, `ModelConfig`, `ToolsConfig`, `PromptConfig`.

**`agent/llm.py`** — abstração de providers.
Define `LLMProvider` (ABC) com método `create(config) -> BaseChatModel`.
Mantém o registry `_PROVIDERS`. Fornece `get_provider(name)` e o decorator
`@register_provider` para extensões. Implementações atuais: `GeminiProvider`,
`OpenRouterProvider`.

**`agent/agent.py`** — orquestrador.
Combina LLM + tools + prompt em `create_react_agent(model, tools, prompt)`.
Encapsula `stream()` e `invoke()` para adicionar eventos ao `EventLog`.

**`agent/tools.py`** — registry de tools.
`ToolRegistry` (dict com checagens de duplicidade e mensagens claras).
Built-ins: `current_time`, `calculator` (avaliador seguro via AST),
`echo`. Decorator `@register_tool` para ferramentas locais.

**`agent/prompts.py`** — renderização de system prompt.
Jinja2 com `StrictUndefined` — variável ausente no YAML **falha alto** em
vez de virar string vazia silenciosa.

**`agent/events.py`** — log in-memory.
Deque limitado (`maxlen=500`) com timestamp ISO. Lido pelo painel de debug
do Streamlit.

**`app.py`** — playground Streamlit.
Chat à esquerda; sidebar com três abas: **Config** (YAML resolvido),
**Prompt** (renderizado), **Events** (linha do tempo de turnos user →
assistant → tool → … construída durante o `agent.stream()`, mais um
expander colapsável com o stream bruto de eventos do LangGraph para
diagnóstico avançado).

## Fluxo de dados

Uma execução completa do `stream()`:

1. Usuário envia mensagem no playground.
2. `Agent.stream(message)` invoca `graph.stream({"messages": [("user", msg)]})`.
3. LangGraph itera nós: o agente LLM decide se chama uma tool ou responde.
4. Se chama tool, LangGraph executa via `ToolRegistry.get_many`; o resultado
   volta como mensagem `tool` para o próximo turno do LLM.
5. Cada evento é capturado em modo `messages` (chunks de tokens) e modo
   `updates` (mudanças de estado por nó).
6. `EventLog.add(mode, event)` registra tudo com timestamp.
7. O playground agrupa os eventos em **turnos** (user, assistant, tool) à
   medida que o stream avança e os persiste em `st.session_state["debug_turns"]`.
   A aba Events mostra essa timeline por padrão; o dump bruto do
   `EventLog` continua acessível num expander "Eventos brutos (avançado)"
   para diagnóstico profundo (ex.: debugar loops — ver runbook).

## Dependências externas

| Serviço / lib        | Propósito                              | Doc                                      |
| -------------------- | -------------------------------------- | ---------------------------------------- |
| LangChain (`>=0.3`)  | `BaseChatModel`, `BaseTool`, mensagens | <https://python.langchain.com/>          |
| LangGraph (`>=0.2`)  | Loop ReAct (`create_react_agent`)      | <https://langchain-ai.github.io/langgraph/> |
| `langchain-google-genai` | Provider Gemini                   | <https://pypi.org/project/langchain-google-genai/> |
| `langchain-openai`   | Provider OpenRouter (OpenAI-compat)    | <https://pypi.org/project/langchain-openai/> |
| Streamlit            | Playground UI                          | <https://docs.streamlit.io/>             |
| Pydantic             | Validação de schema da config          | <https://docs.pydantic.dev/>             |
| Jinja2               | Renderização do system prompt          | <https://jinja.palletsprojects.com/>     |

## Decisões-chave

Decisões detalhadas estão nos ADRs em [docs/adr/](adr/). Resumo:

- **[ADR-0001](adr/0001-langchain-langgraph-como-base.md)** — LangChain +
  LangGraph como stack base. `create_react_agent` economiza 200+ linhas.
- **[ADR-0002](adr/0002-padrao-de-provider-plugavel.md)** — providers como
  subclasses de uma `ABC` registrada num dict. Adicionar provider não toca
  o `Agent`.
- **[ADR-0003](adr/0003-yaml-como-unica-fonte-de-configuracao.md)** — um
  único YAML com expansão `${VAR}` no load.
- **[ADR-0004](adr/0004-dotenv-carregado-pelo-framework.md)** —
  `load_config()` carrega `.env` do CWD via `python-dotenv` antes da
  expansão. Exports do shell sempre vencem.

## Onde olhar a seguir

- Adicionar um provider novo →
  [README.md § Adicionando provider](../README.md#adicionando-um-provider-de-llm)
- Adicionar uma tool custom →
  [examples/custom_tool.py](../examples/custom_tool.py)
- Operacionalizar (rodar em container, monitorar) →
  [Guias de deploy](guias/deploy.md) e [Runbook](guias/runbook.md)
