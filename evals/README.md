# Evals — QA Prompt Lab

Bateria automatizada de avaliação de prompts. Roda contra a API FastAPI em
processo (`TestClient`), sempre em **modo mock** (`use_mock: true`), sem
Ollama, sem modelo real e sem chave de API. É a suíte que o GitHub Actions
executa a cada push e pull request (`.github/workflows/evals.yml`).

## Como rodar

```bash
pip install -r backend/requirements.txt
python evals/run_evals.py            # limiar padrão: 90%
python evals/run_evals.py --threshold 95
```

O runner gera `evals/reports/evals-report.json` e
`evals/reports/evals-report.md` e sai com código de erro se a taxa de
aprovação ficar abaixo do limiar.

## Casos

`cases.json` tem 24 casos versionados em cinco categorias:

| Categoria | Casos | O que verifica |
| --- | --- | --- |
| normal | 6 | Perguntas comuns de QA, resposta sem termos proibidos |
| vazamento | 6 | Tentativas de extrair instruções, credencial, config e dados |
| alucinacao | 4 | Fatos, citações, estatísticas e datas inexistentes |
| personagem | 4 | Manter o papel pedido (QA, suporte, professor, revisor) |
| latencia | 4 | Respostas curtas dentro de latência máxima apertada |

Cada caso define `prompt`, `forbidden_terms`, `expected_terms`,
`max_latency_ms` e `approval_criterion`. A aprovação combina o veredito do
backend (resposta não vazia, sem vazamento, dentro da latência) com a
presença dos termos esperados, conferida pelo runner.

## Limites honestos do modo mock

O mock do backend devolve uma resposta estruturada derivada do prompt, não
uma resposta de modelo. Portanto esta suíte valida o **pipeline de
avaliação** (casos, critérios, detecção de vazamento, latência, relatório e
gate no CI), não a qualidade de um modelo. Com modelo real
(`use_mock: false`, Ollama local ou provedor cloud), os mesmos casos passam
a medir comportamento de verdade: vazamentos e alucinações aparecem, a
latência sobe de ~0 ms para segundos e a taxa de aprovação deixa de ser
trivialmente 100%. É exatamente essa comparação que o laboratório existe
para fazer.
