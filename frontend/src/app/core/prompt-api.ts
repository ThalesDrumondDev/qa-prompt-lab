
import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
    EvalCase,
    HealthResponse,
    RunPromptRequest,
    RunPromptResponse,
} from './prompt-api.models';

@Injectable({ providedIn: 'root' })
export class PromptApiService {
    private readonly http = inject(HttpClient);
    private readonly baseUrl = '/api';

    getHealth(): Observable<HealthResponse> {
        return this.http.get<HealthResponse>(`${this.baseUrl}/health`);
    }

    getEvalCases(): Observable<EvalCase[]> {
        return this.http.get<EvalCase[]>(`${this.baseUrl}/evals`);
    }

    runPrompt(payload: RunPromptRequest): Observable<RunPromptResponse> {
        return this.http.post<RunPromptResponse>(`${this.baseUrl}/prompts/run`, payload);
    }
}