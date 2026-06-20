---
status: accepted
date: 2026-06-20
decision-makers: mantenedor do boilerplate
---

# ADR-0002: Padrão de provider plugável via ABC + registry

## Contexto e problema

O boilerplate precisa suportar múltiplos providers de LLM (Gemini, OpenRouter,
e extensões futuras) sem acoplar o `Agent` ao SDK de cada um. Adicionar um
provider novo deve ser uma alteração de subclasse, não uma cadeia de
`if/elif` ou uma `settings class`.

## Opções consideradas

- **ABC + registry dict (escolhida)** — `LLMProvider` é classe abstrata;
  subclasses se registram num dicionário indexado pelo nome do provider.
- **Factory function única** — uma função que despacha via `match`/`dict`
  e instancia o SDK certo.
- **`langchain.chat_models.init_chat_model`** — função unificada do LangChain
  que resolve provider por string.
- **Injeção direta do SDK** — `Agent` recebe uma instância de
  `BaseChatModel` em vez de construir uma.

## Decisão

Escolhida: **ABC + registry dict**.

`LLMProvider.create(config: ModelConfig) -> BaseChatModel` é o contrato.
Cada subclasse (`GeminiProvider`, `OpenRouterProvider`, ...) implementa o
método e é registrada no dict `_PROVIDERS`. O `Agent` resolve via
`get_provider(name)`, que falha alto em nomes desconhecidos listando os
disponíveis.

Decorator `@register_provider` permite adicionar providers em módulos
externos sem editar `agent/llm.py`.

### Prós e contras das opções

#### ABC + registry
- Bom: contrato explícito (`@abstractmethod`). Adicionar provider é
  mecanicamente óbvio.
- Bom: erro descritivo quando o nome é inválido.
- Ruim: mais cerimônia que uma factory.

#### Factory function única
- Bom: mais conciso.
- Ruim: acoplamento central; toda adição toca o mesmo arquivo.

#### `init_chat_model` do LangChain
- Bom: zero código para providers suportados pelo LangChain.
- Ruim: parâmetros específicos do provider (ex.: `thinking_budget` do
  Gemini) ficam sem mapeamento tipado; vira kwargs opacos.

#### Injeção direta do SDK
- Bom: máxima flexibilidade; o `Agent` fica trivial.
- Ruim: remove o ponto de extensão tipado. Usuário que quiser trocar
  provider precisa reescrever a construção.

## Consequências

**Positivas**
- Provider novo = um arquivo novo (ou subclasse inline). Documentado em
  `README.md`.
- Validação centralizada (`api_key` ausente → `ValueError` claro).
- Decorator permite separar providers em plugins.

**Negativas**
- Dois jeitos de registrar (dict ou decorator). Documentado para evitar
  confusão.

**Neutras**
- Registry é mutável global; testes precisam limpar ou usar o decorator em
  módulos isolados.
