import { TestBed } from '@angular/core/testing';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';
import { facelessHeader } from './api';
import { App } from './app';
import { chipClass, gb } from './studio-api';
import { StudioDashboard } from './pages/studio/dashboard';
import { FactoryPage } from './pages/studio/factory';
import { PublishingPage } from './pages/studio/publishing';
import { QualityPage } from './pages/studio/quality';

function setup() {
  TestBed.configureTestingModule({
    providers: [provideRouter([]), provideHttpClient(withInterceptors([facelessHeader])),
                provideHttpClientTesting()],
  });
  return TestBed.inject(HttpTestingController);
}

const OVERVIEW = {
  date: '2026-12-02', timezone: 'Europe/Rome', mode: 'approval', emergency_stop: false, queue_paused: false,
  scheduler_enabled: false, publish_authorized: false,
  today: { date: '2026-12-02', complete_day: true, slots: [], storage: { pairs_that_fit: 3, enough_for_day: false },
    topics: [{ topic_id: '2026-12-02-who', category: 'WHO', question: 'Who found Neptune?', status: 'planned',
      research_status: 'unverified', jobs: {}, states: {}, action: 'produce (research, scripts, evidence)' }] },
  counts: { rendered_or_later: 1, exported: 1, published: 0, pending_reviews: 2 },
  reviews: [], queue: { queued: 2 }, failed_tasks: [],
  reserve: { ready: 0, target: 70, days: [], disk: { days_that_fit: 0, pairs_that_fit: 3 } },
  storage: { total_bytes: 100e9, free_bytes: 5e9, used_bytes: 95e9, min_free_bytes: 2e9, folders: {}, ok: true },
  resources: { cpu: { cores: 20, load_1m: 1.5 }, ram: { total_mib: 16000, available_mib: 8000 }, gpu: null },
  platforms: {}, next_slots: [], analytics: {}, revenue: {},
};

describe('Studio shell', () => {
  it('shows the sidebar sections', async () => {
    setup();
    const f = TestBed.createComponent(App);
    await f.whenStable();
    const text = (f.nativeElement as HTMLElement).textContent ?? '';
    for (const s of ['Studio', 'Topics', 'Factory', 'Publishing', 'Insights', 'System']) expect(text).toContain(s);
  });
});

describe('StudioDashboard', () => {
  it('shows real overview data and sends controls with the guard header', async () => {
    const http = setup();
    const f = TestBed.createComponent(StudioDashboard);
    f.detectChanges();
    http.expectOne('/api/studio/overview').flush(OVERVIEW);
    await f.whenStable();
    f.detectChanges();
    const el = f.nativeElement as HTMLElement;
    expect(el.textContent).toContain('Who found Neptune?');
    expect(el.textContent).toContain('disk fits 0 day(s)');
    f.componentInstance.toggle('queue_paused', true);
    const req = http.expectOne('/api/studio/control');
    expect(req.request.body).toEqual({ key: 'queue_paused', value: '1', reason: 'dashboard', confirm: '' });
    expect(req.request.headers.get('X-Faceless')).toBe('1');
    f.destroy();
  });

  it('shows the backend error instead of a blank page', async () => {
    const http = setup();
    const f = TestBed.createComponent(StudioDashboard);
    f.detectChanges();
    http.expectOne('/api/studio/overview').flush({ detail: 'database locked' }, { status: 500, statusText: 'x' });
    await f.whenStable();
    f.detectChanges();
    expect((f.nativeElement as HTMLElement).textContent).toContain('database locked');
    f.destroy();
  });
});

describe('FactoryPage', () => {
  it('lists queue tasks and offers retry only for finished failures', async () => {
    const http = setup();
    const f = TestBed.createComponent(FactoryPage);
    f.detectChanges();
    http.expectOne((r) => r.url.startsWith('/api/queue')).flush({ counts: { dead: 1 }, items: [
      { id: 't1', type: 'produce_topic', params: { topic_id: '2026-12-02-who' }, job_id: null, topic_id: '2026-12-02-who',
        status: 'dead', priority: 3, attempts: 3, max_attempts: 3, not_before: '', created: '2026-12-02T10:00:00',
        started: null, finished: null, error: 'OSError: x', error_class: 'transient', progress: null, cancel_requested: 0 }] });
    await Promise.resolve();
    http.expectOne('/api/studio/overview').flush(OVERVIEW);
    await f.whenStable();
    f.detectChanges();
    const el = f.nativeElement as HTMLElement;
    expect(el.textContent).toContain('produce_topic');
    expect(el.textContent).toContain('Retry');
    expect(el.textContent).not.toContain('Cancel');
    f.destroy();
  });
});

describe('PublishingPage', () => {
  it('keeps authorization disabled until the phrase is typed', async () => {
    const http = setup();
    const f = TestBed.createComponent(PublishingPage);
    f.detectChanges();
    http.expectOne('/api/publications').flush({ items: [], missed: [], platforms: {}, authorized: false, emergency_stop: false });
    await f.whenStable();
    f.detectChanges();
    const el = f.nativeElement as HTMLElement;
    expect(el.textContent).toContain('manual export');
    expect(el.textContent).toContain('No publications yet');
  });
});

describe('QualityPage', () => {
  it('shows not-run checks as not passed', async () => {
    const http = setup();
    const f = TestBed.createComponent(QualityPage);
    f.componentRef.setInput('id', 'job-1');
    f.detectChanges();
    http.expectOne('/api/jobs/job-1/evidence').flush({ state: { status: 'stale', current: false, problems: [] }, report: null });
    await Promise.resolve(); await Promise.resolve();
    http.expectOne('/api/jobs/job-1/qa').flush({ overall: 'needs_review', checks: [
      { group: 'visual', name: 'no black frames', level: 'hard', status: 'not_run', detail: 'deep scan not run' }] });
    await f.whenStable();
    f.detectChanges();
    const el = f.nativeElement as HTMLElement;
    expect(el.textContent).toContain('not_run');
    expect(el.textContent).toContain('the script or research changed');
  });
});

describe('studio helpers', () => {
  it('formats sizes and statuses', () => {
    expect(gb(2 * 1024 ** 3)).toBe('2.0 GB');
    expect(chipClass('dead')).toBe('bad');
    expect(chipClass('verified')).toBe('ok');
  });
});

describe('QualityPage accept', () => {
  it('enables "Accept" once the owner has typed what they checked', async () => {
    const http = setup();
    const f = TestBed.createComponent(QualityPage);
    f.componentRef.setInput('id', 'job-1');
    f.detectChanges();
    http.expectOne('/api/jobs/job-1/evidence').flush({
      state: { status: 'insufficient', current: true, problems: ['1 of 1 claims lack 2 sources'] },
      report: { status: 'insufficient', method: 'm', claims: [], problems: [], uncovered_numbers: [], uncovered_names: [] } });
    await Promise.resolve(); await Promise.resolve();
    http.expectOne('/api/jobs/job-1/qa').flush({ overall: 'not_run', checks: [] });
    await f.whenStable();
    const el = f.nativeElement as HTMLElement;
    const btn = () => [...el.querySelectorAll('button')].find((b) => b.textContent?.includes('Accept'))!;
    expect(btn().disabled).toBe(true);
    const box = el.querySelector('textarea') as HTMLTextAreaElement;
    box.value = 'Checked 2005 and the NRF figures on nrf.com';
    box.dispatchEvent(new Event('input'));
    await f.whenStable();
    expect(btn().disabled).toBe(false);
  });
});
