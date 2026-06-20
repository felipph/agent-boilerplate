---
status: accepted
date: 2026-06-20
decision-makers: mantenedor do boilerplate
---

# ADR-0001: LangChain + LangGraph como stack base

## Contexto e problema

O boilerplate precisa entregar um agente ReAct funcional (loop tool-calling)
sem reinventar abstrações que já existem no ecossistema Python. Quem fizer
fork precisa entender rapidamente o que está sendo usado e por quê. A
escolha da stack define todas as decisões de modelo mental daqui em diante:
providers, tools, prompts e orquestração.

## Opções consideradas

- **LangChain + LangGraph (escolhida)** — combinação padrão da indústria
  para agentes LLM em Python.
- **Implementação própria** — loop manual chamando SDKs de cada provider.
- **LlamaIndex** — focado em RAG; agente é secundário.
- **Haystack** — pipeline-oriented; menos idiomático para tool calling.

## Decisão

Escolhida: **LangChain + LangGraph**.

LangGraph fornece `create_react_agent` (o loop ReAct) e o tipo de evento
necessário para o painel de debug (tokens, tool calls, estados do grafo).
LangChain fornece `BaseChatModel` (interface comum a todos os providers) e
`BaseTool` (decorator e contratos).

### Prós e contras das opções

#### LangChain + LangGraph
- Bom: `create_react_agent` é uma linha. Tokens e tool calls vêm
  estruturados via `stream_mode=["messages", "updates"]` — exatamente o que
  o painel de debug consome.
- Bom: `BaseChatModel` e `BaseTool` padronizam a interface; trocar Gemini por
  OpenRouter é trivial.
- Ruim: LangChain muda APIs entre minor versions; fixa-se em `>=0.3`.

#### Implementação própria
- Bom: zero dependências surpresa, controle total.
- Ruim: 200+ linhas só para o loop ReAct, validação de tool calls e
  streaming. Boilerplate perde o foco.

#### LlamaIndex
- Bom: ótimo para indexação e retrieval.
- Ruim: agente é cidadão de segunda classe; o boilerplate não é
  primariamente RAG.

#### Haystack
- Bom: pipelines bem definidas.
- Ruim: tool calling dinâmico (LLM escolhe tool em runtime) exige
  workaround.

## Consequências

**Positivas**
- Provider novo = subclasse de `LLMProvider`. Sem código de orquestração.
- Painel de debug do Streamlit lê o grafo direto do LangGraph.
- Ecossistema maduro de integrações (LangSmith para tracing, etc.).

**Negativas**
- Acoplamento à cadência de release do LangChain. Mitigado com `pyproject`
  fixando versões mínimas.

**Neutras**
- Curva de aprendizado de LangChain/LangGraph para quem for contribuir.
