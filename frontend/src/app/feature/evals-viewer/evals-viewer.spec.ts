import { ComponentFixture, TestBed } from '@angular/core/testing';
import { EvalsViewer } from './evals-viewer';

describe('EvalsViewer', () => {
  let component: EvalsViewer;
  let fixture: ComponentFixture<EvalsViewer>;

  beforeEach(async () => {
    await TestBed.configureTestingModule({
      imports: [EvalsViewer],
    }).compileComponents();

    fixture = TestBed.createComponent(EvalsViewer);
    component = fixture.componentInstance;
    await fixture.whenStable();
  });

  it('should create', () => {
    expect(component).toBeTruthy();
  });
});
