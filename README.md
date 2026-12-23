# QA Prompt Lab

[![Evals](https://github.com/ThalesDrumondDev/qa-prompt-lab/actions/workflows/evals.yml/badge.svg)](https://github.com/ThalesDrumondDev/qa-prompt-lab/actions/workflows/evals.yml)

Laboratório de avaliação de prompts com QA automatizado: verificação de termos proibidos, latência máxima e histórico de execuções, rodando com LLM local.

## 1. Visão geral e arquitetura

O **QA Prompt Lab** é um laboratório para testar prompts e respostas de um modelo de linguagem local com método de QA, em vez de testes manuais no achismo. Cada caso de teste define um prompt, termos que **não** podem aparecer na resposta (vazamento) e um limite de latência. O backend executa o caso contra o modelo, avalia o resultado automaticamente (`passed`, termos vazados, latência medida) e guarda o histórico de execuções.

```
                        ┌─────────────────────────────────────────────┐
                        │              Servidor Ubuntu                │
                        │                                             │
  Navegador (LAN)       │   ┌─────────┐                               │
  http://192.168.1.100 ─┼──▶│  Nginx  │  proxy reverso (porta 80)     │
  http://127.0.0.1      │   │ (alpine)│                               │
                        │   └────┬────┘                               │
                        │        │                                    │
                        │        ├── /api/ ──▶ ┌──────────────┐       │
                        │        │             │   Backend    │       │
                        │        │             │ FastAPI      │       │
                        │        │             │ (backend/    │       │
                        │        │             │  app.py)     │       │
                        │        │             └──────┬───────┘       │
                        │        │                    │               │
                        │        │                    ▼               │
                        │        │             ┌──────────────┐       │
                        │        │             │    Ollama    │       │
                        │        │             │ llama3.2:3b  │       │
                        │        │             └──────────────┘       │
                        │        │                                    │
                        │        └── / ──────▶ ┌──────────────┐       │
                        │                      │   Frontend   │       │
                        │                      │ Angular SSR  │       │
                        │                      │ 22.3.2       │       │
                        │                      │ (frontend/   │       │
                        │                      │  src/        │       │
                        │                      │  server.ts)  │       │
                        │                      └──────────────┘       │
                        │                                             │
                        │   Orquestração: Docker Compose              │
                        │   em /opt/qa-prompt-lab                     │
                        └─────────────────────────────────────────────┘
```

### Stack

| Camada | Tecnologia | Papel |
|---|---|---|
| Proxy reverso | Nginx (`nginx:alpine`) | Escuta na porta 80 (`127.0.0.1` e `192.168.1.100`), roteia `/api/` para o backend e `/` para o frontend |
| Frontend | Angular SSR 22.3.2 em Node/Express (`frontend/src/server.ts`) | Serve HTML, assets estáticos e fallback SPA |
| Backend | FastAPI + httpx (`backend/app.py`) | Endpoints `/health`, `/api/evaluate` e `/api/history` |
| LLM local | Ollama (`ollama/ollama:latest`) rodando `llama3.2:3b` | Geração das respostas avaliadas |
| Orquestração | Docker Compose em `/opt/qa-prompt-lab` | Desenvolvimento/versionamento via GitHub |

## 2. Estrutura do repositório

```
qa-prompt-lab/
├── nginx.conf              # Proxy reverso: /api/ → backend, / → frontend
├── docker-compose.yml      # Serviços: backend, frontend, nginx e ollama
├── frontend/
│   └── src/
│       └── server.ts       # Servidor Express do Angular SSR (fallback SPA)
├── backend/
│   └── app.py              # API FastAPI: /health, /api/evaluate, /api/history
└── evals/                  # Casos de avaliação de prompts
```

## 3. Configuração e variáveis de ambiente

As variáveis são definidas no `docker-compose.yml` (serviço `backend`):

| Variável | Descrição | Exemplo |
|---|---|---|
| `OLLAMA_URL` | URL interna do serviço Ollama | `http://ollama:11434` |
| `OLLAMA_MODEL` | Modelo usado nas avaliações | `llama3.2:3b` |
| `OLLAMA_TIMEOUT` | Timeout da chamada ao modelo, em segundos | `128` |
| `OLLAMA_CONNECT_TIMEOUT` | Timeout de conexão com o Ollama, em segundos | `10` |

## 4. Como rodar e atualizar

### Fluxo de atualização (Local → GitHub → Servidor Ubuntu)

**1. Na máquina de desenvolvimento**, após alterar o código:

```bash
git add .
git commit -m "descrição da mudança"
git push
```

**2. No servidor Ubuntu**, baixar a nova versão e reconstruir os containers:

```bash
cd /opt/qa-prompt-lab
git pull
docker compose up -d --build
```

**3. Conferir se subiu tudo:**

```bash
docker compose ps
curl -i http://127.0.0.1/
curl -i http://127.0.0.1/api/health
```

## 5. Troubleshooting / Decisões técnicas

Problemas reais encontrados na estabilização do deploy e como foram resolvidos:

### Bloqueio de host/SSR no Angular SSR 22.3.2

**Sintoma:** erro `400` com a mensagem "URL with hostname ... is not allowed" ao acessar pela rede local.

**Correção:**
- Normalização do header `Host` e remoção do `X-Forwarded-Host` no Nginx e no Express, para o SSR enxergar um host consistente.
- Whitelist de hosts permitidos: `localhost`, `127.0.0.1` e `192.168.1.100`.
- Fallback para `index.html` em respostas `400`/erro, para a SPA continuar respondendo em vez de quebrar.

### Ajuste no `nginx.conf`

- Bloco `server` com `location /api/` (backend) e `location /` (frontend).
- Deduplicação de middlewares e normalização do header `Host` também no `server.ts`, completando o servidor com fallback `400` → `index.html`.

### `httpx.ReadTimeout` no `backend/app.py`

**Sintoma:** o modelo local, em hardware modesto, demorava mais que o timeout padrão e a avaliação quebrava com `ReadTimeout`.

**Correção:**
- Aumento do timeout padrão para **128s** (configurável via `OLLAMA_TIMEOUT`).
- Retorno explícito de **`502`/`504`** quando o Ollama falha ou estoura o tempo, em vez de erro genérico `500`, para o cliente saber que o problema foi o modelo, não a API.

## 6. Testes e validação ponta a ponta

Resultados reais executados após a estabilização:

| Teste | Comando / requisição | Resultado |
|---|---|---|
| Página inicial | `curl -i http://127.0.0.1/` | `200 OK` com o HTML do Angular |
| Acesso pela LAN | `curl -i http://192.168.1.100/` | `200 OK` |
| Favicon | `curl -i http://192.168.1.100/favicon.ico` | `200 OK` (`image/vnd.microsoft.icon`) |
| Rota inexistente (fallback SPA) | `curl -i http://192.168.1.100/alguma-rota-inexistente` | `200 OK` via fallback |
| Avaliação de prompt | `POST /api/evaluate` com `case_id: "final-smoke"`, `use_mock: false`, `max_latency_ms: 120000` | `passed: true`, `latency_ms: 30056.6`, `leaked_terms: []` |
| Histórico | `GET /api/history` | Retornou o registro salvo em memória |
| Containers | `docker compose ps` | `backend`, `frontend`, `nginx` (`Up`) e `ollama` (`healthy`) |

Exemplo de avaliação:

```bash
curl -X POST http://127.0.0.1/api/evaluate \
  -H "Content-Type: application/json" \
  -d '{"case_id": "final-smoke", "use_mock": false, "max_latency_ms": 120000}'
```

## 7. Evals automatizadas no CI (modo mock)

A bateria de evals roda no GitHub Actions a cada push e pull request, sem
Ollama e sem chave de API: o runner executa 24 casos versionados em
`evals/cases.json` contra a API em modo mock (`use_mock: true`), cobrindo
prompt normal, tentativa de vazamento, alucinação, quebra de personagem e
latência máxima. O relatório (JSON e Markdown) é publicado como artefato da
execução e o workflow falha se a taxa de aprovação cair abaixo de 90%.

```bash
pip install -r backend/requirements.txt
python evals/run_evals.py
```

**Última execução local (23/12/2026, modo mock): 24/24 casos aprovados
(100%, limiar 90%), 0 vazamentos, latência média de 0,003 ms e p95 de
0,0 ms.** Número honesto: o mock devolve resposta estruturada derivada do
prompt, então a suíte valida o pipeline de avaliação (casos, critérios,
detecção de vazamento, gate no CI), não a qualidade de um modelo. Com
modelo real (`use_mock: false`), os mesmos casos medem comportamento de
verdade e a latência sobe para segundos. Detalhes em
[`evals/README.md`](evals/README.md).

## 8. Limitações atuais e próximos passos

- **Persistência:** o histórico fica em memória; próximo passo é persistir em SQLite com volume Docker, para sobreviver a reinicializações.
- **Healthchecks:** adicionar healthchecks para `backend` e `frontend` (hoje só o `ollama` reporta `healthy`).
- **Latência:** otimizar a latência do `llama3.2:3b` no hardware atual (contexto menor, modelo menor ou quantização mais leve).
- **Validação no navegador:** teste completo da interface em navegador na LAN.
- **Segurança:** HTTPS e autenticação caso o serviço saia da rede local.

---

Projeto de portfólio de **Thales Drumond Sousa** — QA, frontend Angular e agentes de IA locais.
