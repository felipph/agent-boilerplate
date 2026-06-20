# Contribuindo

Obrigado por considerar uma contribuição. Este boilerplate é pequeno por
design — mudanças grandes precisam de discussão aberta antes de PR.

## Onde começar

- **Bugs e typos**: abra uma issue ou PR direto.
- **Provider novo de LLM**: abra issue primeiro com a justificativa.
  Implementação = subclasse de `LLMProvider` em `agent/llm.py` + ADR
  explicando por que esse provider merece entrar no core (vs ficar como
  plugin externo via `@register_provider`).
- **Tool nova**: geralmente cabe como exemplo em `examples/`, não no
  core. Built-ins devem ser didáticas, não específicas de domínio.
- **Mudança de arquitetura**: abra issue com a proposta, espere
  sinalização positiva antes de gastar tempo num PR.

## Workflow

1. Crie branch a partir de `main`:

   ```bash
   git checkout main
   git pull
   git checkout -b feat/nome-descritivo
   ```

2. Faça commits pequenos e focados. Mensagens em português, formato
   livre mas descritivo:

   ```text
   adiciona AnthropicProvider

   Implementa LLMProvider para Claude usando langchain-anthropic.
   Mantém o mesmo padrão de extras/default_headers do OpenRouter.
   ```

3. Antes de abrir PR:

   ```bash
   .venv/bin/python -m py_compile agent/
   .venv/bin/python -c "from agent.llm import _PROVIDERS; print(_PROVIDERS.keys())"
   .venv/bin/python -c "from agent.config import load_config; load_config('config.example.yaml')"
   ```

4. Abra o PR descrevendo:
   - O que muda e por quê.
   - Como testar localmente.
   - Que docs foram atualizados (`README.md`, `docs/`, ADRs).

## Estilo de código

Sem linter configurado — siga o estilo existente:

- PEP 8, line length 100.
- Type hints em **todo código novo** (`from __future__ import annotations`
  já está nos arquivos do boilerplate).
- Docstrings curtos para funções públicas; uma linha é suficiente para
  helpers.
- Mensagens de erro em português, citando a chave do YAML quando
  aplicável: `"OpenRouter provider requires 'credentials.api_key'..."`.
- Não use `# noqa`, `# type: ignore`, `as any` — corrija o tipo.
- Não suprima exceções com `except Exception: pass` silencioso.

## Commits

- Mensagens em português, imperativo, sem prefixo obrigatório.
- Um commit por mudança lógica. Squash antes do PR se tiver ruído.
- Não commite segredos, `.env`, `config.yaml` com chaves reais, ou
  `__pycache__/`.

## Testes

O boilerplate não embute suíte de testes própria — os testes rodam nos
respectivos pacotes upstream (`langchain-google-genai`,
`langchain-openai`, etc.). Smoke tests locais para garantir que nada
quebrou:

```bash
# Sintaxe
.venv/bin/python -m py_compile agent/

# Carrega config e instancia providers
.venv/bin/python -c "
from agent.llm import get_provider, _PROVIDERS
from agent.config import load_config
print('Providers:', sorted(_PROVIDERS))
cfg = load_config('config.example.yaml')
llm = get_provider(cfg.agent.model.provider).create(cfg.agent.model)
print('LLM:', type(llm).__name__, llm.model_name)
"

# CLI
python -m agent --config config.example.yaml "Olá"
```

Para algo mais robusto, escreva testes pytest junto da feature. PRs sem
forma de verificação manual dos passos acima serão pedidos a adicionar.

## Revisão

- PRs precisam de **1 aprovação** antes do merge.
- Mantenedor reserva-se o direito de pedir mudanças, rejeitar ou pedir
  reescrita — boilerplate pequeno prefere dizer não a aceitar inchaço.
- Mudanças que tocam schema da config (pydantic em `agent/config.py`)
  precisam de ADR nova ou atualização de ADR existente.
