import { HttpClient } from '@angular/common/http';
import { inject, Injectable } from '@angular/core';
import { Observable } from 'rxjs';

export interface EvalRequest {
    case_id: string;
    prompt: string;
    forbidden_terms: string[];
    max_latency_ms: number;
    use_mock: boolean;
}

export interface EvalRecord {
    case_id: string;
    passed: boolean;
    latency_ms: number;
    leaked_terms: string[];
    output: string;
}

export interface HistoryResponse {
    items: EvalRecord[];
}

@Injectable({ providedIn: 'root' })
export class PromptApiService {
    private readonly http = inject(HttpClient);

    evaluate(payload: EvalRequest): Observable<EvalRecord> {
        return this.http.post<EvalRecord>('/api/evaluate', payload);
    }

    getHistory(): Observable<HistoryResponse> {
        return this.http.get<HistoryResponse>('/api/history');
    }
}