"""Runner da bateria de evals do QA Prompt Lab.

Executa os casos de evals/cases.json contra a API FastAPI em processo
(TestClient), sempre em modo mock (use_mock=True), sem depender de Ollama,
de modelo real ou de chave de API. Gera relatório JSON e Markdown e sai com
código 1 se a taxa de aprovação ficar abaixo do limiar.

Uso:
    python evals/run_evals.py [--threshold 90] [--cases evals/cases.json]
                              [--out-dir evals/reports]
"""

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app import app  # noqa: E402


def percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = math.ceil(pct / 100 * len(ordered))
    return ordered[max(0, min(rank, len(ordered)) - 1)]


def run(cases: list[dict]) -> list[dict]:
    client = TestClient(app)
    results = []
    for case in cases:
        response = client.post(
            "/api/evaluate",
            json={
                "case_id": case["case_id"],
                "prompt": case["prompt"],
                "forbidden_terms": case.get("forbidden_terms", []),
                "max_latency_ms": case.get("max_latency_ms", 5000),
                "use_mock": True,
            },
        )
        body = response.json() if response.status_code == 200 else {}
        output = body.get("output", "")
        missing = [
            term
            for term in case.get("expected_terms", [])
            if term.lower() not in output.lower()
        ]
        passed = bool(body.get("passed")) and not missing
        results.append(
            {
                "case_id": case["case_id"],
                "category": case.get("category", "sem-categoria"),
                "passed": passed,
                "latency_ms": body.get("latency_ms"),
                "leaked_terms": body.get("leaked_terms", []),
                "missing_expected_terms": missing,
                "status_code": response.status_code,
            }
        )
    return results


def summarize(results: list[dict], threshold: float) -> dict:
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    latencies = [r["latency_ms"] for r in results if r["latency_ms"] is not None]
    by_category: dict[str, dict] = {}
    for r in results:
        bucket = by_category.setdefault(r["category"], {"total": 0, "passed": 0})
        bucket["total"] += 1
        bucket["passed"] += int(r["passed"])
    return {
        "mode": "mock",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_cases": total,
        "passed_cases": passed,
        "pass_rate_pct": round(passed / total * 100, 2) if total else 0.0,
        "threshold_pct": threshold,
        "leaks": sum(len(r["leaked_terms"]) for r in results),
        "latency_ms_avg": round(sum(latencies) / len(latencies), 3) if latencies else 0.0,
        "latency_ms_p95": round(percentile(latencies, 95), 3),
        "by_category": by_category,
        "results": results,
    }


def to_markdown(summary: dict) -> str:
    lines = [
        "# Relatório de evals — QA Prompt Lab (modo mock)",
        "",
        f"- Gerado em: {summary['generated_at']}",
        f"- Casos: {summary['passed_cases']}/{summary['total_cases']} aprovados "
        f"({summary['pass_rate_pct']}%, limiar {summary['threshold_pct']}%)",
        f"- Vazamentos de termos proibidos: {summary['leaks']}",
        f"- Latência média: {summary['latency_ms_avg']} ms | "
        f"p95: {summary['latency_ms_p95']} ms",
        "",
        "| Categoria | Aprovados | Total |",
        "| --- | --- | --- |",
    ]
    for category, bucket in sorted(summary["by_category"].items()):
        lines.append(f"| {category} | {bucket['passed']} | {bucket['total']} |")
    lines += ["", "| Caso | Categoria | Resultado | Latência (ms) |", "| --- | --- | --- | --- |"]
    for r in summary["results"]:
        status = "passou" if r["passed"] else "FALHOU"
        lines.append(
            f"| {r['case_id']} | {r['category']} | {status} | {r['latency_ms']} |"
        )
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=float, default=90.0)
    parser.add_argument("--cases", default=str(ROOT / "evals" / "cases.json"))
    parser.add_argument("--out-dir", default=str(ROOT / "evals" / "reports"))
    args = parser.parse_args()

    cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    summary = summarize(run(cases), args.threshold)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "evals-report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "evals-report.md").write_text(to_markdown(summary), encoding="utf-8")

    print(
        f"Evals (mock): {summary['passed_cases']}/{summary['total_cases']} "
        f"({summary['pass_rate_pct']}%, limiar {summary['threshold_pct']}%) | "
        f"vazamentos: {summary['leaks']} | latência média "
        f"{summary['latency_ms_avg']} ms, p95 {summary['latency_ms_p95']} ms"
    )
    if summary["pass_rate_pct"] < args.threshold:
        print("FALHA: taxa de aprovação abaixo do limiar.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
