# Runbook

Procedimentos operacionais para responder a incidentes em produção. Cada
seção responde **"o que eu rodo agora?"** para tirar o agente do estado
degradado.

> Para **diagnosticar problemas de setup local**, veja
> [Solução de problemas](solucao-de-problemas.md). Para o caminho de
> release planejado, veja [Deploy](deploy.md).

## Health check

O playground Streamlit expõe um endpoint nativo em `/_stcore/health`
que retorna `200 OK` quando o runtime está pronto para aceitar conexões
e `503 Service Unavailable` caso contrário. A resposta é **texto plano**
(não JSON) com uma mensagem curta de status.

```bash
curl -fsS https://agent.example.com/_stcore/health
echo "exit=$?"   # 0 em 200, !=0 em 503
```

A rota é registrada incondicionalmente pelo Streamlit — não depende de
`--server.enableXsrfProtection` nem de nenhuma flag de configuração. É
a forma mais barata de confirmar que o processo está vivo.

> A página do playground também serve como indicador — se ela
> carrega no navegador e o chat aceita input, o serviço está de pé.

Para uma sondagem mais profunda (verificar que o agente consegue chamar o
LLM):

```bash
python -c "
import yaml, os
from agent.config import load_config
from agent import Agent
agent = Agent(load_config('/etc/agent/config.yaml'))
print(agent.invoke('ping')['messages'][-1].content)
"
```

## Logs

### Local

```bash
# Streamlit imprime no stderr do processo que iniciou
streamlit run app.py 2>&1 | tee agent.log
```

### Container

```bash
docker logs -f --tail=200 agent
# ou com timestamps desde X minutos atrás:
docker logs --since=10m agent
```

### Kubernetes

```bash
kubectl logs -f deployment/agent --tail=200
kubectl logs -f deployment/agent --since=10m
```

### Padrões que valem atenção

| Padrão no log                                  | Significado                                              |
| ---------------------------------------------- | -------------------------------------------------------- |
| `Environment variable 'X' is not set`          | Config referencia env var ausente. **Falha total.**      |
| `Unknown LLM provider 'X'`                     | YAML com provider errado. Falha na inicialização.         |
| `Tool 'X' is not registered`                   | Lista de tools referencia tool inexistente. Falha no boot. |
| `Recursion limit reached`                      | Agente entrou em loop. Resposta truncada.                 |
| `UserWarning: Parameters {'X'} should be specified explicitly` | langchain-openai 1.x: kwarg deveria ser top-level. Não é erro, mas vale investigar. |
| `EventLog` parando de receber eventos          | Stream travado ou exceção não capturada.                 |

Para um inventário mais detalhado de mensagens, procure o código-fonte
em `agent/` — todas as exceções são strings descritivas.

## Incidentes comuns

### Incidente 1 — Agente não responde (HTTP 5xx ou stream travado)

**Sintoma:** health check falha, página Streamlit carrega mas input não
produz resposta. Logs mostram uma exceção durante `Agent(...)`.

**Remediação:**

1. Pegue o último evento de erro:

   ```bash
   docker logs --tail=50 agent | grep -i error
   ```

2. Identifique a categoria:
   - `Environment variable 'X' is not set` → falta secret no ambiente.
     Verifique `envFrom` do Kubernetes Secret / Docker `--env-file`.
   - `Unknown LLM provider 'X'` → YAML com typo. Corrija e faça reload.
   - `Tool 'X' is not registered` → tools custom não foram importadas
     antes do `Agent()` ser construído. Re-deploy com a ordem correta.

3. Após corrigir, reinicie o container:

   ```bash
   kubectl rollout restart deployment/agent
   # ou
   docker restart agent
   ```

**Verificação:** health check volta a 200; uma mensagem de teste via
playground retorna em < 30s.

### Incidente 2 — Latência alta / timeouts intermitentes

**Sintoma:** respostas que normalmente levam 3s estão levando 30s+.
Health check OK. Logs sem exceção.

**Remediação:**

1. Identifique o provider: `kubectl logs ... | grep "openai_api_base"` ou
   inspecione o config dump do debug panel.

2. Para OpenRouter:
   - Status: <https://status.openrouter.ai>.
   - Modelos lentos específicos: troque via `model.name` no config (ex.:
     de `anthropic/claude-3-opus` para `anthropic/claude-3.5-sonnet`).

3. Para Gemini:
   - Pode ser quota/rate limit. Verifique em
     <https://aistudio.google.com/usage>.

4. Se for sustentado (não oscilação), abra o painel do provider e
   considere fallback: liste um segundo provider em
   [`model_kwargs.models`](https://openrouter.ai/docs/features/model-routing)
   (OpenRouter) ou ajuste `reasoning_level` para `low` (Gemini).

**Verificação:** resposta volta ao baseline de latência.

### Incidente 3 — `recursion_limit reached` em massa

**Sintoma:** muitas respostas terminando em `Recursion limit reached`.
Health check OK.

**Remediação:**

1. Abra o painel **Events** do playground e expanda `▸ Eventos brutos
   (avançado)` (ou extraia `agent.events` via API programática) e procure
   o loop: qual tool está sendo chamada repetidamente?

2. Causas comuns:
   - Tool retornando erro ou string vazia → modelo tenta de novo.
     Corrija a tool para retornar conteúdo informativo em erro.
   - System prompt ambíguo → modelo entra em dúvida. Refine o template.

3. Como mitigação temporária, aumente `recursion_limit`:

   ```yaml
   agent:
     recursion_limit: 100   # só para destravar
   ```

   Faça o fix de causa raiz antes de promover.

**Verificação:** monitorar por 15 minutos — sem novos `recursion_limit`.

### Incidente 4 — Vazamento de chave de API

**Sintoma:** chave apareceu em log público, commit no GitHub, ou
alerta do provedor.

**Remediação:**

1. **Revogue imediatamente** a chave no painel do provider:
   - Gemini: <https://aistudio.google.com/apikey>
   - OpenRouter: <https://openrouter.ai/keys>

2. Gere uma chave nova.

3. Atualize os secrets do ambiente:
   - Kubernetes: `kubectl create secret generic agent-secrets ... --from-literal=GEMINI_API_KEY=...`
   - Vault / AWS Secrets Manager / etc.: rotacione.

4. Reinicie o deployment para forçar recarga:

   ```bash
   kubectl rollout restart deployment/agent
   ```

5. Limpe o histórico que possa ter cacheado a chave (CI logs, pastebins,
   screenshots em issues).

**Verificação:** chave antiga aparece como revogada no painel do
provider; agente responde normalmente com a nova.

## Rollback

Para desfazer uma release problemática, siga
[Deploy → Rollback](deploy.md#rollback).

## Escalação

| Nível | Contato                  | Quando paginar                                          |
| ----- | ------------------------ | ------------------------------------------------------- |
| L1    | mantenedor do boilerplate | Resposta do agente parada > 5 min em produção           |
| L2    | Engenheiro de plataforma | Vazamento de credencial, queda de quota, erro de deploy |

Para projetos sem plantão formal, documente aqui os canais específicos
(Slack `#oncall`, e-mail, PagerDuty).
