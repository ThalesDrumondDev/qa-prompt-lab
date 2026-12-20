

export interface EvalCase {
    id: string;
    prompt: string;
    expected?: string;
}

export interface RunPromptRequest {
    prompt: string;
    model?: string;
    temperature?: number;
}

export interface RunPromptResponse {
    output: string;
    latency_ms?: number;
}

export interface HealthResponse {
    status: string;
}