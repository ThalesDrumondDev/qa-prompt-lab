import { provideHttpClient } from '@angular/common/http';
import {
  HttpTestingController,
  provideHttpClientTesting,
} from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { EvalsViewer } from './evals-viewer';

describe('EvalsViewer', () => {
  let httpMock: HttpTestingController;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EvalsViewer],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();

    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
  });

  it('should create and load initial history', () => {
    const fixture = TestBed.createComponent(EvalsViewer);
    fixture.detectChanges();

    const req = httpMock.expectOne('/api/history');
    expect(req.request.method).toBe('GET');
    req.flush({ items: [] });

    fixture.detectChanges();
    expect(fixture.componentInstance).toBeTruthy();
  });
});