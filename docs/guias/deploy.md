# Deploy

Como tirar uma versão do agente do estado local e colocá-la em um ambiente
executável. O boilerplate não impõe um runtime — escolha o que combina com
seu caso (container, PaaS, serverless, máquina virtual).

Conteúdo operacional (saúde, logs, incidentes) vive no
[Runbook](runbook.md). Este arquivo cobre apenas o caminho planejado de
release.

## Ambientes

| Ambiente | Branch  | Comando de execução                          | Quem usa          |
| -------- | ------- | -------------------------------------------- | ----------------- |
| dev      | local   | `streamlit run app.py`                       | você              |
| staging  | `main`  | container ou PaaS — ver abaixo               | time / QA         |
| prod     | tag `v*`| container ou PaaS — ver abaixo               | usuários finais   |

## Processo de release

### Opção A — Container (recomendado para produção)

`Dockerfile` mínimo sugerido (criar no fork; não vem no boilerplate):

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-dev

COPY agent/ app.py config.example.yaml ./
COPY examples/ ./examples/

ENV PYTHONUNBUFFERED=1
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

Build e push:

```bash
docker build -t agent-boilerplate:vX.Y.Z .
docker push registry.example.com/agent-boilerplate:vX.Y.Z
```

Deploy:

```bash
docker run -d --name agent \
  -p 8501:8501 \
  -v /etc/agent/config.yaml:/app/config.yaml:ro \
  -e GEMINI_API_KEY \
  -e OPENROUTER_API_KEY \
  registry.example.com/agent-boilerplate:vX.Y.Z
```

> **Importante:** as env vars (`GEMINI_API_KEY`, etc.) precisam estar
> definidas no ambiente do container. O framework não as lê — quem lê é o
> YAML via `${VAR}`. Em Kubernetes, use `Secret` + `envFrom`. Em Docker
> Swarm, use `--secret`. Em compose, use `secrets:`.

### Opção B — PaaS (Fly.io, Render, Railway)

1. Conecte o repositório do fork.
2. Configure o comando de start: `streamlit run app.py --server.port=$PORT --server.address=0.0.0.0`.
3. Defina as env vars de credenciais na interface do PaaS.
4. Monte `config.yaml` via volume ou inclua no repositório (sem segredos).

### Opção C — VM bare-metal

```bash
git clone <url-do-fork> /opt/agent
cd /opt/agent
uv sync
cp config.example.yaml config.yaml   # edite
# Systemd unit:
cat > /etc/systemd/system/agent.service <<'EOF'
[Unit]
Description=Agent Boilerplate
After=network.target

[Service]
WorkingDirectory=/opt/agent
EnvironmentFile=/etc/agent/env
ExecStart=/opt/agent/.venv/bin/streamlit run app.py --server.port=8501 --server.address=0.0.0.0
Restart=on-failure

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now agent
```

## Checklist pré-deploy

- [ ] Branch `main` está verde (CI, se houver).
- [ ] Versão bumpada e tag `vX.Y.Z` criada.
- [ ] `config.yaml` do ambiente revisado (modelo, tools, prompt).
- [ ] Credenciais rotacionadas se a anterior vazou.
- [ ] Limite de recursão revisado para o caso de uso (`recursion_limit`).
- [ ] Health check do Streamlit responde (ver [Runbook](runbook.md#health-check)).

## Rollback

Container:

```bash
docker pull registry.example.com/agent-boilerplate:vX.Y.(Z-1)
docker stop agent && docker rm agent
docker run -d --name agent \
  -p 8501:8501 \
  -v /etc/agent/config.yaml:/app/config.yaml:ro \
  -e GEMINI_API_KEY \
  registry.example.com/agent-boilerplate:vX.Y.(Z-1)
```

VM bare-metal:

```bash
cd /opt/agent
git fetch --tags
git checkout vX.Y.(Z-1)
uv sync
systemctl restart agent
```

Para diagnóstico de incidentes pós-deploy, siga o
[Runbook](runbook.md).
