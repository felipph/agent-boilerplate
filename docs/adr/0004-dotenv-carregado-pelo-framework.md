---
status: accepted
date: 2026-06-20
decision-makers: mantenedor do boilerplate
---

# ADR-0004: `.env` carregado pelo framework

## Contexto e problema

O ADR-0003 deixou explícito que `.env` era responsabilidade do shell do
desenvolvedor (direnv, `source .env`, etc.) — o framework apenas lia o
resultado via expansão `${VAR}`. A motivação era manter o framework
"magro". Na prática, isso significa que quem forkar o boilerplate precisa
configurar uma camada extra de tooling (direnv, dotenv-cli, ou exportar
manualmente) só para preencher variáveis locais — fricção que não agrega
valor. O framework continua a não conhecer segredos, mas pode popular
`os.environ` a partir de um arquivo convencional antes de expandir.

## Opções consideradas

- **`python-dotenv` no framework (escolhida)** — `load_dotenv()` chamado
  em `load_config()`, populando `os.environ` antes da expansão `${VAR}`.
- **Manter ADR-0003 como está** — exigir direnv/dotenv-cli/source manual.
  Funciona, mas adiciona uma camada obrigatória que varia entre
  ambientes (cada máquina / cada CI precisa ser configurada).
- **Carregar `.env` somente se uma flag explícita for passada** —
  `load_config(path, dotenv=True)`. Mais conservador, mas cria uma
  decisão a mais no caminho crítico (e o valor default seria confuso:
  "ligado em dev, desligado em CI" é arbitrário).

## Decisão

Escolhida: **`python-dotenv` carregado automaticamente em `load_config()`**.

`python-dotenv` vira dependência obrigatória do boilerplate
(`pyproject.toml`). `load_config()` chama `load_dotenv(dotenv_path=Path.cwd() / ".env")`
antes da expansão `${VAR}`. Comportamento:

- **Sem `.env`**: não é erro. `load_dotenv()` retorna `False` silenciosamente.
- **`.env` presente**: cada `KEY=VALUE` (com suporte a aspas, comentários e
  linhas em branco) vira `os.environ[KEY]`, desde que `KEY` ainda não
  esteja definida. **Shell exports sempre vencem** (sem `override=True`).
- **Opt-out**: `PYTHON_DOTENV_DISABLED=1` no ambiente desativa o
  carregamento (feature nativa do `python-dotenv`).

O caminho explícito (`dotenv_path=Path.cwd() / ".env"`) é deliberado em
vez de `load_dotenv()` sem argumentos: o segundo chama `find_dotenv()`
que anda pela stack de frames e falha em `python -c`, REPL, ou testes
que não tenham frame de chamada claro.

### Prós e contras das opções

#### `python-dotenv` no framework
- Bom: clone + `cp .env.example .env` + editar é o suficiente para
  começar. Sem dependência de tooling externo.
- Bom: regras de precedência claras e documentadas (shell > `.env` >
  erro de `${VAR}` obrigatório).
- Bom: `python-dotenv` é maduro, ~30 KB, e cobre casos (aspas, escape,
  multiline) que reimplementação manual erra.
- Ruim: mais uma dependência no `pyproject.toml`.
- Ruim: existe agora um arquivo `.env` "quase secreto" — precisa estar
  no `.gitignore` (já está, vide `.gitignore` linha final).

#### Manter ADR-0003
- Bom: zero deps novas.
- Ruim: depende de tooling externo. Em containers limpos (CI), exige
  passo extra antes de `pytest`. Em dev, exige direnv configurado.
- Ruim: descoberta ("por que minha env var não carrega?") vira problema
  de ambiente, não de framework.

#### Opt-in via flag
- Bom: explícito.
- Ruim: adiciona uma dimensão de configuração nova só para satisfazer o
  purismo de "framework não lê env". O default vira debate eterno.

## Consequências

**Positivas**
- Quem faz fork tem um caminho único de setup local: `cp
  config.example.yaml config.yaml` + criar `.env` + editar. Sem
  direnv, sem dotenv-cli, sem exportar manualmente.
- CI e dev compartilham o mesmo mecanismo — CI monta um `.env`
  efêmero e o framework lê. Mesma superfície.
- `PYTHON_DOTENV_DISABLED=1` dá uma válvula de escape para quem
  prefere gerenciar env vars por outro meio (Vault agent, K8s
  envFrom, etc.).

**Negativas**
- `.env` passa a ser arquivo "esperado" no projeto. `.gitignore`
  precisa garantir que ele nunca seja commitado (já está).
- O framework tem mais uma dependência; para forks que não queiram
  isso, basta remover `python-dotenv` do `pyproject.toml`, o `import`
  em `agent/config.py` e a chamada `load_dotenv(...)`. O ponto exato
  está marcado com comentário no código.

**Neutras**
- Quem já usa direnv pode continuar usando — `.env` carregado pelo
  framework apenas preenche o que falta; direnv ainda vence quando seta
  vars no shell.
- A documentação existente (README, primeiros-passos, configuracao)
  precisa ser atualizada para mencionar `.env` como caminho válido. Em
  andamento neste PR.
