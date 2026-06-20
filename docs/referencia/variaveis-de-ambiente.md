# Variáveis de ambiente

O framework lê variáveis de ambiente em dois pontos, nesta ordem:

1. **`load_config()` chama `python-dotenv`** para popular `os.environ`
   a partir de `.env` no diretório de trabalho (CWD). Variáveis já
   presentes no ambiente **não são sobrescritas** — exports do shell
   sempre vencem. Veja [ADR-0004](../adr/0004-dotenv-carregado-pelo-framework.md).
2. **Expansão `${VAR}`** no YAML resolve o resto. O framework não lê
   env vars em nenhum outro lugar; toda config chega via `AppConfig`
   resolvido.

Este documento lista todas as variáveis que o `config.example.yaml` (ou
configs customizadas) referenciam.

## Como a expansão funciona

```yaml
# Erro se GEMINI_API_KEY não estiver em lugar nenhum (nem shell, nem .env)
credentials:
  api_key: ${GEMINI_API_KEY}

# Usa OPENROUTER_API_KEY se existir, senão string vazia
credentials:
  api_key: ${OPENROUTER_API_KEY:-}
```

`${VAR}` → obrigatório. Falha em `load_config()` se ausente.
`${VAR:-default}` → opcional. Usa `default` se `VAR` não existir (string
vazia `:-` é o caso comum de "ausente é aceitável").

## Como o `.env` é carregado

Coloque um arquivo `.env` na raiz do projeto (mesmo diretório onde roda
`streamlit run app.py` ou `python -m agent`):

```bash
# .env  (NÃO commitar — está no .gitignore)
GEMINI_API_KEY="AIza..."
OPENROUTER_API_KEY="sk-or-..."
```

Formato padrão `.env`:

```bash
# Comentários começam com #
KEY=value
KEY="valor com espaços"
KEY='aspas simples também funcionam'

KEY=${OTHER_VAR}    # interpolação de outra var (python-dotenv >= 0.10)
```

**Precedência** (da maior para a menor):

1. Export manual no shell: `export GEMINI_API_KEY=...`
2. `.env` no CWD (carregado automaticamente por `load_config()`)
3. Erro de `${VAR}` obrigatório, se nenhum dos dois tiver a variável

Para desabilitar completamente o carregamento de `.env`:

```bash
export PYTHON_DOTENV_DISABLED=1    # honoured por python-dotenv nativamente
streamlit run app.py
```

> **Segurança**: `.env` contém credenciais. O `.gitignore` na raiz do
> projeto já exclui `.env` e `config.yaml`. Para começar do zero, copie
> `.env.example` (committado, sem segredos) para `.env` e edite.

## Referência completa

### Credenciais de provider

| Variável              | Default | Obrigatória?     | Descrição                                              |
| --------------------- | ------- | ---------------- | ------------------------------------------------------ |
| `GEMINI_API_KEY`      | —       | Se usar Gemini   | Chave da API do Google Gemini. Obtenha em <https://aistudio.google.com/apikey>. |
| `OPENROUTER_API_KEY`  | —       | Se usar OpenRouter | Chave do gateway OpenRouter. Obtenha em <https://openrouter.ai/keys>. |

### Configuração de execução

| Variável              | Default | Descrição                                            |
| --------------------- | ------- | ---------------------------------------------------- |
| `STREAMLIT_SERVER_PORT` | `8501` | Porta do servidor Streamlit (se rodar via shell manager). |
| `STREAMLIT_SERVER_ADDRESS` | `localhost` | Endereço de bind. Use `0.0.0.0` em container.   |
| `PYTHONUNBUFFERED`    | `0`     | Setar `1` em container para logs em tempo real.     |

### Variáveis adicionadas pelo ecossistema

Estas não são lidas pelo framework, mas podem aparecer quando os SDKs
subjacentes são instanciados:

| Variável                    | Lida por                                | Descrição                                  |
| --------------------------- | --------------------------------------- | ------------------------------------------ |
| `LANGCHAIN_TRACING_V2`      | `langchain-core`                        | Habilita tracing para LangSmith.           |
| `LANGCHAIN_API_KEY`         | `langchain-core`                        | Chave do LangSmith (se tracing ativo).     |
| `LANGCHAIN_PROJECT`         | `langchain-core`                        | Nome do projeto no LangSmith.              |
| `GOOGLE_APPLICATION_CREDENTIALS` | `google-auth`                       | Caminho para service account (não usado; o boilerplate usa API key). |
| `OPENAI_API_KEY`            | `openai` SDK                            | Fallback automático do `ChatOpenAI` quando `api_key` não é passada explicitamente. O `OpenRouterProvider` passa `api_key` direto do YAML, então não usa este fallback em uso normal — mas se você esquecer `OPENROUTER_API_KEY` no YAML e tiver só `OPENAI_API_KEY` no ambiente, a chamada vai para o OpenAI real e falha com 401. |

## Exemplo de `.envrc` (com direnv)

```bash
# .envrc  -- adicione ao .gitignore
export GEMINI_API_KEY="AIza..."
export OPENROUTER_API_KEY="sk-or-..."
# Opcional: tracing
export LANGCHAIN_TRACING_V2=true
export LANGCHAIN_API_KEY="lsv2_..."
export LANGCHAIN_PROJECT="agent-boilerplate-dev"
```

Depois: `direnv allow .` na raiz do projeto. Cada `cd` recarrega.

## Exemplo de Kubernetes Secret

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: agent-secrets
type: Opaque
stringData:
  GEMINI_API_KEY: "AIza..."
  OPENROUTER_API_KEY: "sk-or-..."
```

```yaml
# deployment.yaml
spec:
  template:
    spec:
      containers:
        - name: agent
          envFrom:
            - secretRef:
                name: agent-secrets
```

## Verificando o que o config resolveu

Para auditar quais valores o YAML viu no load:

```bash
python -c "
from agent.config import load_config
import json
print(json.dumps(load_config('config.yaml').model_dump(), indent=2, default=str))
"
```

**Atenção:** isso imprime credenciais resolvidas. Não cole em logs
públicos, screenshots ou issues.
