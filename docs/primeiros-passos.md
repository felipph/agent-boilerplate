# Primeiros passos

Tutorial para colocar o agente rodando localmente em menos de 30 minutos.
Cobre setup de ambiente, configuração mínima e verificação de funcionamento.

Para entender o **porquê** de cada peça, siga para
[Arquitetura](arquitetura.md). Para diagnosticar problemas comuns,
veja [Solução de problemas](guias/solucao-de-problemas.md).

## Pré-requisitos

| Ferramenta | Versão     | Para quê                                         |
| ---------- | ---------- | ------------------------------------------------ |
| Python     | `3.12+`    | Runtime do projeto                               |
| `uv`       | `0.4+`     | Gerenciador de dependências e virtualenv (recomendado) |
| Streamlit  | `1.36+`    | Servidor do playground                           |

Alternativas ao `uv` (se você não usa): `pip` + `venv`, `poetry`, ou
`pixi`. O projeto funciona com qualquer um — o `pyproject.toml` é o
contrato.

Você também precisa de uma chave de API de pelo menos um provider
suportado:

- **Gemini** — pegue em <https://aistudio.google.com/apikey>
- **OpenRouter** — pegue em <https://openrouter.ai/keys>

## Setup

### 1. Clone e entre no repositório

```bash
git clone <url-do-fork>
cd agent-boilerplate
```

### 2. Crie o ambiente virtual e instale dependências

Com `uv` (recomendado):

```bash
uv sync
source .venv/bin/activate          # Windows: .venv\Scripts\activate
```

Com `pip` puro:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 3. Configure a chave de API

Você tem duas opções equivalentes. O framework lê o `.env`
automaticamente antes da expansão `${VAR}` no YAML — vide
[Variáveis de ambiente](referencia/variaveis-de-ambiente.md).

**Opção A — arquivo `.env` (recomendado)**:

```bash
cp .env.example .env   # se houver .env.example; senão crie manualmente
# Edite .env com:
#   GEMINI_API_KEY="sua-chave-aqui"
#   OPENROUTER_API_KEY="sk-or-..."
```

**Opção B — export no shell**:

```bash
export GEMINI_API_KEY="sua-chave-aqui"
```

Para persistir entre sessões via shell manager, use `direnv`,
`~/.bashrc`, `~/.zshrc`, ou o próprio `.env` (carregado automaticamente).

### 4. Crie sua configuração

```bash
cp config.example.yaml config.yaml
```

Edite `config.yaml` se quiser trocar modelo, tools ou system prompt. O
default usa Gemini 2.5 Flash com as três ferramentas internas.

### 5. Suba o playground

```bash
streamlit run app.py
```

O Streamlit imprime uma URL local. Abra no navegador; o chat fica no
painel central e o debug panel (config, prompt, eventos) fica na barra
lateral.

## Verifique que está funcionando

### Via CLI (sem Streamlit)

```bash
python -m agent --config config.yaml "What is 23 * 47?"
```

Saída esperada (com a tool `calculator` habilitada):

```
1081
```

### Via playground

Abra a URL do Streamlit, digite uma mensagem. Você deve ver:

- Resposta do assistente aparecer progressivamente.
- Bloco expansível `🔧 calculator` mostrando input e output.
- Aba **Events** na sidebar preenchendo em tempo real.

## Rodando os testes

O boilerplate não embute uma suíte de testes própria — cada provider e
tool tem testes isolados em seus respectivos pacotes upstream
(`langchain-google-genai`, `langchain-openai`, etc.). Para smoke-test local
da sua config:

```bash
python -m agent --config config.yaml "Hello"
```

Para validação rápida de um provider novo, importe diretamente:

```python
from agent.llm import get_provider
from agent.config import ModelConfig

cfg = ModelConfig(
    provider="openrouter",
    name="openai/gpt-4o-mini",
    credentials={"api_key": "sk-or-..."},
)
llm = get_provider(cfg.provider).create(cfg)
print(llm.model_name, llm.openai_api_base)
```

## Problemas comuns de setup

Para uma lista maior, veja
[Solução de problemas](guias/solucao-de-problemas.md). Os três mais
frequentes:

**`Config file not found: config.yaml`**
Você pulou o passo 4. Rode `cp config.example.yaml config.yaml`.

**`Environment variable 'GEMINI_API_KEY' is not set`**
A env var não foi exportada neste shell, ou o shell do Streamlit não a
herdou. `echo $GEMINI_API_KEY` no mesmo terminal que vai rodar
`streamlit run`.

**`Gemini provider requires 'credentials.api_key'`**
O YAML não referencia `${GEMINI_API_KEY}`, ou a expansão retornou string
vazia. Confira `credentials.api_key:` em `config.yaml`.
