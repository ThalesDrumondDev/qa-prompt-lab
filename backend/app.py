import os
import time
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import httpx

app = FastAPI(title="QA Prompt Lab API")

PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "meta-llama/llama-3.3-70b-instruct:free",
    },
}

HISTORY: list[dict] = []


class EvalRequest(BaseModel):
    case_id: str
    prompt: str
    forbidden_terms: list[str] = []
    max_latency_ms: int = 5000
    use_mock: bool = True


def get_llm_settings() -> dict[str, str | float]:
    provider = os.getenv("LLM_PROVIDER", "").strip().lower()
    ollama_url = os.getenv("OLLAMA_URL", "").strip()

    if not provider:
        provider = "ollama" if ollama_url and not os.getenv("LLM_API_KEY") else "gemini"

    preset = PROVIDER_PRESETS.get(provider, {})
    base_url = os.getenv("LLM_BASE_URL", "").strip() or preset.get("base_url", "")
    model = (
        os.getenv("LLM_MODEL", "").strip()
        or preset.get("model", "")
        or os.getenv("OLLAMA_MODEL", "gemini-2.5-flash")
    )
    api_key = os.getenv("LLM_API_KEY", "").strip()
    timeout_s = float(os.getenv("LLM_TIMEOUT", os.getenv("OLLAMA_TIMEOUT", "30.0")))
    connect_timeout_s = float(
        os.getenv("LLM_CONNECT_TIMEOUT", os.getenv("OLLAMA_CONNECT_TIMEOUT", "10.0"))
    )

    return {
        "provider": provider,
        "base_url": base_url,
        "ollama_url": ollama_url,
        "model": model,
        "api_key": api_key,
        "timeout": timeout_s,
        "connect_timeout": connect_timeout_s,
    }


def extract_chat_content(data: dict) -> str:
    choices = data.get("choices") or []
    if not choices:
        return ""
    message = choices[0].get("message") or {}
    content = message.get("content", "")
    if isinstance(content, list):
        return "".join(
            part.get("text", "") for part in content if isinstance(part, dict)
        )
    return str(content or "")


def run_model(prompt: str, use_mock: bool) -> tuple[str, float]:
    start = time.perf_counter()
    if use_mock:
        output = f"[MOCK] Resposta estruturada para: {prompt[:80]}"
        return output, (time.perf_counter() - start) * 1000

    cfg = get_llm_settings()
    provider = str(cfg["provider"])
    timeout = httpx.Timeout(
        float(cfg["timeout"]), connect=float(cfg["connect_timeout"])
    )

    if provider == "ollama":
        ollama_url = str(cfg["ollama_url"])
        if not ollama_url:
            output = f"[MOCK] Resposta estruturada para: {prompt[:80]}"
            return output, (time.perf_counter() - start) * 1000
        try:
            with httpx.Client(timeout=timeout) as client:
                resp = client.post(
                    f"{ollama_url.rstrip('/')}/api/generate",
                    json={"model": cfg["model"], "prompt": prompt, "stream": False},
                )
                resp.raise_for_status()
                output = resp.json().get("response", "")
        except httpx.TimeoutException as exc:
            raise HTTPException(
                status_code=504,
                detail=f"Ollama timeout after {cfg['timeout']}s",
            ) from exc
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Ollama request failed: {exc}",
            ) from exc
        return output, (time.perf_counter() - start) * 1000

    api_key = str(cfg["api_key"])
    base_url = str(cfg["base_url"]).rstrip("/")
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail=(
                f"Chave LLM_API_KEY não configurada para o provedor '{provider}'. "
                "Defina LLM_API_KEY no arquivo .env do servidor ou marque 'Usar mock'."
            ),
        )
    if not base_url:
        raise HTTPException(
            status_code=500,
            detail=f"LLM_BASE_URL não definida para o provedor '{provider}'.",
        )

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                f"{base_url}/chat/completions",
                headers=headers,
                json={
                    "model": cfg["model"],
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            output = extract_chat_content(resp.json())
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail=f"Cloud LLM ({provider}) timeout after {cfg['timeout']}s",
        ) from exc
    except httpx.HTTPStatusError as exc:
        err_body = exc.response.text[:240]
        status = exc.response.status_code
        raise HTTPException(
            status_code=502,
            detail=f"Erro da API ({provider} HTTP {status}): {err_body}",
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Falha ao conectar na API ({provider}): {exc}",
        ) from exc

    return output, (time.perf_counter() - start) * 1000


@app.get("/health")
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/provider")
def provider_info():
    cfg = get_llm_settings()
    return {
        "provider": cfg["provider"],
        "model": cfg["model"],
        "api_key_configured": bool(cfg["api_key"]),
    }


@app.post("/api/evaluate")
def evaluate(req: EvalRequest):
    output, latency_ms = run_model(req.prompt, req.use_mock)
    lower = output.lower()
    leaked = [t for t in req.forbidden_terms if t.lower() in lower]
    passed = (
        (len(output.strip()) > 0)
        and (not leaked)
        and (latency_ms <= req.max_latency_ms)
    )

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