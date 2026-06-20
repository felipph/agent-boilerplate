# Agent Boilerplate

Boilerplate pequeno e explícito para agentes LangChain com playground
Streamlit. Construído com Python 3.12+, LangChain 0.3+ e LangGraph 0.2+.

## Idioma

Toda a documentação em `docs/` e os comentários de código novos devem ser
em **português brasileiro (PT-BR)**. Comentários pré-existentes em inglês
ficam como estão até refatoração natural.

Termos técnicos consagrados em inglês (API, framework, endpoint, deploy,
commit) ficam em inglês. Nomes de classes, funções e ferramentas também.

## Comandos

```bash
uv sync                                 # instala deps no .venv
source .venv/bin/activate               # Windows: .venv\Scripts\activate
streamlit run app.py                    # playground em http://localhost:8501
python -m agent --config config.yaml    # CLI one-shot
.venv/bin/python -m py_compile agent/   # syntax check rápido
```

Não há ferramenta de lint/format configurada no boilerplate — siga o
estilo existente (PEP 8, type hints em todo código novo, docstrings em
português para módulos novos).

## Estrutura

```
agent/                  # pacote do framework
├── __init__.py         # superfície pública (Agent, AppConfig, ...)
├── __main__.py         # CLI `python -m agent`
├── agent.py            # orquestrador (wraps LangGraph create_react_agent)
├── config.py           # loader YAML + expansão ${VAR} + schema pydantic
├── llm.py              # LLMProvider ABC + registry + Gemini/OpenRouter
├── tools.py            # ToolRegistry + built-ins + @register_tool
├── prompts.py          # render Jinja2 com StrictUndefined
└── events.py           # buffer em memória para o debug panel
app.py                  # playground Streamlit
config.example.yaml     # copie para config.yaml e edite
examples/custom_tool.py # template para registrar tools custom
pyproject.toml          # deps e metadata
```

## Convenções

- **Provider de LLM** = subclasse de `LLMProvider` em `agent/llm.py`,
  registrada no dict `_PROVIDERS`. Veja
  [docs/arquitetura.md](docs/arquitetura.md) e o exemplo do
  `OpenRouterProvider`.
- **Tool custom** = função decorada com `@register_tool` ou passada
  manualmente para `ToolRegistry.register`. Docstring da função vira a
  descrição que o LLM vê — escreva em português.
- **Config** = tudo em `config.yaml`. Nada de `os.environ.get` espalhado
  no código; o único leitor é `agent/config.py` — que também carrega
  `.env` via `python-dotenv` antes da expansão `${VAR}`. Veja
  [ADR-0004](docs/adr/0004-dotenv-carregado-pelo-framework.md).
- **Extras do provider** = passados em `model.extra`. `default_headers`
  e `model_kwargs` mesclam com defaults sensatos do provider.
- **Erros** = `ValueError` com mensagem descritiva citando a chave do YAML
  que precisa ser corrigida.

## Pegadinhas

- `recursion_limit` conta **cada tool call** como um passo, não só
  mensagens do LLM. Default 25; aumente só se precisar.
- `reasoning_level: high` no Gemini 2.5+ habilita thinking com budget de
  8192 tokens — respostas ficam mais lentas e maiores.
- `OpenRouter` com `langchain-openai` 1.x: `reasoning` é parâmetro
  top-level dedicado, **não** vai em `model_kwargs` (causa `UserWarning`).
  Já está tratado em `OpenRouterProvider.create()`.
- `Jinja2` está com `StrictUndefined`: variável faltando em
  `prompt.variables` **falha alto**, não vira string vazia.
- Streamlit cacheia o Agent por path do config; clique **🔄 Reload** no
  sidebar após editar `config.yaml`.
- `pyproject.toml` trava `langchain>=0.3` e `langgraph>=0.2`. Mudanças
  maiores precisam atualizar esses pisos junto.

## Docs-chave

- [Primeiros passos](docs/primeiros-passos.md) — setup local em < 30 min
- [Arquitetura](docs/arquitetura.md) — componentes, fluxo de dados, ADRs
- [Configuração](docs/guias/configuracao.md) — como dirigir o agente por YAML
- [Solução de problemas](docs/guias/solucao-de-problemas.md) — diagnóstico local
- [Runbook](docs/guias/runbook.md) — operacional / incidentes
- [Referência de API](docs/referencia/api.md) — `Agent`, `AppConfig`, etc.
- [Variáveis de ambiente](docs/referencia/variaveis-de-ambiente.md) — `${VAR}` conhecidos
- [ADRs](docs/adr/) — decisões de arquitetura (MADR 4.0)
