# Configuração

Como configurar o agente para diferentes ambientes. Todo o comportamento é
dirigido por um único YAML; nada é definido em variáveis de ambiente
diretamente pelo framework.

A lista completa de variáveis que o YAML referencia está em
[Variáveis de ambiente](../referencia/variaveis-de-ambiente.md). A
referência exaustiva do schema do YAML está na
[Arquitetura](../arquitetura.md#componentes).

## Hierarquia de configuração

```
config.yaml                       (única fonte de verdade do framework)
  │
  ├── ${VAR}                      (expandido de os.environ no load)
  ├── ${VAR:-default}             (com fallback)
  │
  └── AppConfig (pydantic)        (validação tipada pós-expansão)
       │
       └── Agent                  (construído em runtime; imutável depois)
```

Nada mais alimenta o agente. Sem `.env` carregado pelo framework, sem
segredos em variáveis lidas por `os.environ` fora do YAML.

## Fontes de variáveis de ambiente

O YAML referencia variáveis por nome. `load_config()` resolve-as nesta
ordem de precedência:

1. **Shell** — `export GEMINI_API_KEY=...` antes de `streamlit run`.
2. **`.env` no CWD** — carregado automaticamente por `python-dotenv`
   em `load_config()`. Não sobrescreve vars já presentes no ambiente.
3. **Erro** — `${VAR}` (sem default) falha em `load_config()` se a var
   não estiver em nenhum dos dois.

Formas comuns de popular o ambiente:

**`.env` no CWD** (recomendado para dev local)

```bash
# .env  -- NÃO commitar (já está no .gitignore)
GEMINI_API_KEY="AIza..."
OPENROUTER_API_KEY="sk-or-..."
```

```bash
cp .env.example .env   # se houver .env.example committado
# edite .env com suas chaves
streamlit run app.py
```

**Export manual no shell**

```bash
export GEMINI_API_KEY="..."
streamlit run app.py
```

**`direnv`** (ainda funciona — popula o shell, que vence o `.env`)

```bash
# .envrc (adicionar ao .gitignore)
export GEMINI_API_KEY="..."

direnv allow .
```

**PaaS / orquestrador**

Defina via secrets do provider (Fly secrets, Kubernetes Secret,
Vault, etc.). O processo do Streamlit herda do ambiente do container.

**Opt-out completo**

```bash
export PYTHON_DOTENV_DISABLED=1
streamlit run app.py
```

## Por ambiente

### Desenvolvimento

```yaml
agent:
  name: assistant-dev
  model:
    provider: gemini
    name: gemini-2.5-flash        # rápido, suficiente para iterar
    temperature: 0.7
    reasoning_level: low          # thinking off = mais rápido
  tools:
    enabled: [current_time, calculator, echo]
  recursion_limit: 25
```

### Staging / QA

```yaml
agent:
  name: assistant-staging
  model:
    provider: openrouter
    name: anthropic/claude-3.5-sonnet   # modelo mais forte
    temperature: 0.3                    # mais determinístico
    reasoning_level: medium
    credentials:
      api_key: ${OPENROUTER_API_KEY}
    extra:
      default_headers:
        HTTP-Referer: https://staging.example.com
        X-Title: Agent (staging)
  tools:
    enabled: [current_time, calculator]
  prompt:
    template: |
      You are {{ name }}, a helpful assistant.
      Respond concisely.
    variables:
      name: Assistant
  recursion_limit: 50                   # espaço para debugging
```

### Produção

```yaml
agent:
  name: assistant-prod
  model:
    provider: gemini
    name: gemini-2.5-pro                # modelo mais forte
    temperature: 0.2                    # quase determinístico
    max_output_tokens: 4096
    reasoning_level: high               # raciocínio profundo
    credentials:
      api_key: ${GEMINI_API_KEY}
  tools:
    enabled: [current_time, calculator]
    # echo removido — não deve aparecer para usuários finais
  prompt:
    template: |
      You are {{ name }}.
      {% if user_locale %}Respond in {{ user_locale }}.{% endif %}
      Be concise.
    variables:
      name: Assistant
      user_locale: en
  recursion_limit: 25
```

## Trocar de provider

Basta mudar o bloco `model:` no YAML — nenhuma alteração de código.
Exemplos prontos estão em
[`config.example.yaml`](../../config.example.yaml) e na seção "Built-in
providers" do [README](../../README.md).

## Validar antes de subir

Antes de promover um config entre ambientes:

```bash
# Carrega e valida (falha alto em erro)
python -c "from agent.config import load_config; load_config('config.yaml')"
```

Para ver o objeto resolvido (com `${VAR}` já expandido), útil para auditar:

```bash
python -c "from agent.config import load_config; import json; print(json.dumps(load_config('config.yaml').model_dump(), indent=2, default=str))"
```
