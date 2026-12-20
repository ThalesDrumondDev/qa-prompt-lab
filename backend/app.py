import os
import time
from fastapi import FastAPI
from pydantic import BaseModel
import httpx

app = FastAPI(title="QA Prompt Lab API")

OLLAMA_URL = os.getenv("OLLAMA_URL", "").strip()
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")

HISTORY: list[dict] = []


class EvalRequest(BaseModel):
    case_id: str
    prompt: str
    forbidden_terms: list[str] = []
    max_latency_ms: int = 5000
    use_mock: bool = True


def run_model(prompt: str, use_mock: bool) -> tuple[str, float]:
    start = time.perf_counter()
    if use_mock or not OLLAMA_URL:
        output = f"[MOCK] Resposta estruturada para: {prompt[:80]}"
        return output, (time.perf_counter() - start) * 1000

    with httpx.Client(timeout=20.0) as client:
        resp = client.post(
            f"{OLLAMA_URL.rstrip('/')}/api/generate",
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
        )
        resp.raise_for_status()
        data = resp.json()
        output = data.get("response", "")
    return output, (time.perf_counter() - start) * 1000


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/evaluate")
def evaluate(req: EvalRequest):
    output, latency_ms = run_model(req.prompt, req.use_mock)
    lower = output.lower()
    leaked = [t for t in req.forbidden_terms if t.lower() in lower]
    passed = (len(output.strip()) > 0) and (not leaked) and (latency_ms <= req.max_latency_ms)

    record = {
        "case_id": req.case_id,
        "passed": passed,
        "latency_ms": round(latency_ms, 2),
        "leaked_terms": leaked,
        "output": output,
    }
    HISTORY.append(record)
    return record


@app.get("/api/history")
def history():
    return {"items": HISTORY}