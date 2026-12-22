import { isPlatformBrowser } from '@angular/common';
import { Component, inject, OnInit, PLATFORM_ID, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { finalize } from 'rxjs';
import {
  EvalRecord,
  EvalRequest,
  PromptApiService,
} from '../../core/prompt-api.service';

@Component({
  selector: 'app-evals-viewer',
  imports: [FormsModule],
  templateUrl: './evals-viewer.html',
  styleUrl: './evals-viewer.scss',
})
export class EvalsViewer implements OnInit {
  private readonly api = inject(PromptApiService);
  private readonly platformId = inject(PLATFORM_ID);

  caseId = 'http-status';
  prompt = 'Diferencie 401 e 403 de forma objetiva.';
  forbiddenTermsRaw = 'stacktrace, secret';
  maxLatencyMs = 5000;
  useMock = true;

  readonly loading = signal(false);
  readonly error = signal<string | null>(null);
  readonly latestResult = signal<EvalRecord | null>(null);
  readonly history = signal<EvalRecord[]>([]);

  ngOnInit(): void {
    if (isPlatformBrowser(this.platformId)) {
      this.loadHistory();
    }
  }

  runEvaluation(): void {
    if (!this.caseId.trim() || !this.prompt.trim()) {
      this.error.set('Preencha case_id e prompt antes de rodar.');
      return;
    }

    const payload: EvalRequest = {
      case_id: this.caseId.trim(),
      prompt: this.prompt.trim(),
      forbidden_terms: this.forbiddenTermsRaw
        .split(',')
        .map((term) => term.trim())
        .filter(Boolean),
      max_latency_ms: Number(this.maxLatencyMs) || 5000,
      use_mock: this.useMock,
    };

    this.loading.set(true);
    this.error.set(null);

    this.api
      .evaluate(payload)
      .pipe(finalize(() => this.loading.set(false)))
      .subscribe({
        next: (record) => {
          this.latestResult.set(record);
          this.loadHistory();
        },
        error: (err) => {
          const detail = err?.error?.detail;
          this.error.set(
            typeof detail === 'string' && detail.trim()
              ? detail
              : 'Não foi possível executar /api/evaluate. Confirme se o FastAPI está rodando.'
          );
        },
      });
  }

  loadHistory(): void {
    this.api.getHistory().subscribe({
      next: (res) => this.history.set(res.items ?? []),
      error: () => {
        this.history.set([]);
      },
    });
  }
}