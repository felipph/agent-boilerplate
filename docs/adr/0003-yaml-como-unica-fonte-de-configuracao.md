---
status: superseded by ADR-0004
date: 2026-06-20
decision-makers: mantenedor do boilerplate
---

# ADR-0003: YAML como única fonte de configuração

## Contexto e problema

O boilerplate precisa de configuração externa (modelo, tools, prompt,
limites, credenciais) que seja editável sem código e versionável. O
framework em si não deve ler variáveis de ambiente — isso vaza abstração e
dificulta testes e execução programática. Mas credenciais precisam vir de
algum lugar seguro fora do YAML commitado.

## Opções consideradas

- **YAML + expansão `${VAR}` no load (escolhida)** — um único arquivo
  YAML; placeholders `${VAR}` são expandidos a partir de `os.environ`
  durante `load_config()`. Framework nunca toca em `os.environ`.
- **`.env` + pydantic-settings** — cada variável de ambiente mapeada para
  um campo tipado.
- **Dois YAMLs (config + secrets)** — separar config pública de segredos.
- **JSON Schema + validador** — config validada por schema externo.

## Decisão

Escolhida: **YAML + expansão `${VAR}` no load**.

O loader (`agent/config.py`) é o **único** módulo que lê `os.environ`.
Suporta duas sintaxes:

| Sintaxe          | Significado                                            |
| ---------------- | ------------------------------------------------------ |
| `${VAR}`         | resolve de `os.environ`; erro se ausente.              |
| `${VAR:-default}`| resolve de `os.environ`; cai para `default` se ausente. |

Depois de `load_config()`, o objeto `AppConfig` está totalmente resolvido —
nenhuma referência a env var sobrevive. Isso permite passar a config para
outro processo (ex.: serializar, executar em container) sem re-leitura de
ambiente.

### Prós e contras das opções

#### YAML + expansão
- Bom: edição trivial; YAML é ubíquo e legível.
- Bom: framework fica testável (injetar config direto, sem `monkeypatch`).
- Bom: segredos ficam fora do repositório via `.gitignore` + `.env`
  carregado pelo shell.
- Ruim: sintaxe `${VAR}` é custom; usuários não a conhecem.

#### `.env` + pydantic-settings
- Bom: padrão muito conhecido.
- Ruim: framework lê `os.environ` direto — acoplamento com ambiente de
  execução, ruim para embedding e testes.

#### Dois YAMLs
- Bom: separa público de sensível.
- Ruim: dobra o número de arquivos; o framework precisa carregar dois.

#### JSON Schema externo
- Bom: validação forte.
- Ruim: redundante com pydantic; aumenta superfície de manutenção.

## Consequências

**Positivas**
- Quem forkar pode mudar 100% do comportamento do agente editando um único
  arquivo.
- Debug panel mostra a config já expandida (`st.json(config.model_dump())`)
  — útil para auditar.
- CI pode rodar testes sem setar env vars, passando um YAML de fixture.

**Negativas**
- Sintaxe `${VAR}` é explicada em `README.md` e na seção "Configuração".
- Esquecer `${VAR:-default}` em campo opcional gera erro em runtime, não
  em load.

**Neutras**
- ~~`.env` é carregado pelo shell do desenvolvedor (direnv, `source`, etc.),
  não pelo framework. Decisão consciente para manter o framework magro.~~
  **Superado por [ADR-0004](0004-dotenv-carregado-pelo-framework.md)** —
  o framework agora carrega `.env` automaticamente via `python-dotenv`.
