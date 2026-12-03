import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, firstValueFrom } from 'rxjs';

/** 5WKnow Studio endpoints (backend: studio_api.py). Same business logic as the CLI. */

export interface QTask {
  id: string; type: string; params: Record<string, unknown>; job_id: string | null;
  topic_id: string | null; status: string; priority: number; attempts: number;
  max_attempts: number; not_before: string; created: string; started: string | null;
  finished: string | null; error: string | null; error_class: string | null;
  progress: Record<string, unknown> | null; cancel_requested: number;
  log?: { ts: string; level: string; message: string }[];
}

export interface DayTopic {
  topic_id: string; category: string; question: string; status: string;
  research_status: string; jobs: Record<string, string>; states: Record<string, string>;
  action: string;
}

export interface Slot { date: string; category: string; format: string; utc: string; local: string }

export interface Overview {
  date: string; timezone: string; mode: string; emergency_stop: boolean; queue_paused: boolean;
  scheduler_enabled: boolean; publish_authorized: boolean;
  today: { date: string; topics: DayTopic[]; complete_day: boolean; slots: Slot[];
           storage: { pairs_that_fit: number; enough_for_day: boolean } };
  counts: { rendered_or_later: number; exported: number; published: number; pending_reviews: number };
  reviews: { id: string; topic: string; state: string }[];
  queue: Record<string, number>;
  failed_tasks: { id: string; type: string; error: string; error_class: string }[];
  reserve: { ready: number; target: number; days: { date: string; masters_ready: number }[];
             disk: { days_that_fit: number; pairs_that_fit: number } };
  storage: Disk;
  resources: { cpu: { cores: number; load_1m: number | null }; ram: Record<string, number> | null;
               gpu: Record<string, number | string> | null };
  platforms: Record<string, unknown>;
  next_slots: Slot[];
  analytics: Record<string, { videos_with_data: number; totals_latest_lifetime: Record<string, number | null> }>;
  revenue: Record<string, Record<string, number>>;
}

export interface Disk {
  total_bytes: number; free_bytes: number; used_bytes: number; min_free_bytes: number;
  folders: Record<string, number>; ok: boolean;
}

export interface QaCheck { group: string; name: string; level: string; status: string; detail: string }
export interface QaReport {
  overall: string; created?: string; hard_failures?: number; review_items?: number;
  warnings?: number; checks: QaCheck[]; deep?: boolean;
}

export interface EvidenceClaim {
  claim_id: string; text: string; status: string; supported_by: string[]; sites: string[];
  notes: string[]; contradicted_by: string[]; passages: Record<string, string>;
}
export interface Evidence {
  state: { status: string; current: boolean; problems: string[]; checked?: string };
  report: { status: string; method: string; claims: EvidenceClaim[]; problems: string[];
            uncovered_numbers: string[]; uncovered_names: string[] } | null;
}

export interface Publication {
  id: string; job_id: string; topic_id: string | null; platform: string; scheduled_utc: string | null;
  status: string; mode: string; artifact_sha256: string; remote_id: string | null; url: string | null;
  error: string | null; attempts: number; log: { ts: string; msg: string }[]; updated: string;
}

export interface TopicRow {
  topic_id: string; date: string; category: string; domain: string; subject: string;
  question: string; original_question: string; status: string; research_status: string;
  revisions: { ts: string; field: string; old: string; new: string; reason: string }[];
}

@Injectable({ providedIn: 'root' })
export class StudioApi {
  private http = inject(HttpClient);
  private p<T>(o: Observable<T>): Promise<T> { return firstValueFrom(o); }

  overview() { return this.p(this.http.get<Overview>('/api/studio/overview')); }
  control(key: string, value: string, reason = '', confirm = '') {
    return this.p(this.http.post<{ ok: boolean }>('/api/studio/control', { key, value, reason, confirm }));
  }
  queue(status = '', limit = 100, offset = 0) {
    const s = status ? `status=${encodeURIComponent(status)}&` : '';
    return this.p(this.http.get<{ items: QTask[]; counts: Record<string, number> }>(
      `/api/queue?${s}limit=${limit}&offset=${offset}`));
  }
  task(id: string) { return this.p(this.http.get<QTask>(`/api/queue/${id}`)); }
  retry(id: string) { return this.p(this.http.post<QTask>(`/api/queue/${id}/retry`, {})); }
  cancel(id: string) { return this.p(this.http.post<QTask>(`/api/queue/${id}/cancel`, {})); }
  daily(day: string, dryRun: boolean) {
    return this.p(this.http.post<{ queued: unknown[]; topics: DayTopic[] }>(
      `/api/daily/${day}?dry_run=${dryRun}`, {}));
  }
  schedule(day = '') {
    return this.p(this.http.get<{ date: string; slots: Slot[]; missed: Publication[] }>(
      `/api/schedule${day ? `?day=${day}` : ''}`));
  }
  storage() {
    return this.p(this.http.get<{ disk: Disk; forecast: Record<string, number | boolean | null>;
      cleanup_preview: { items: { path: string; bytes: number; reason: string }[]; bytes: number } }>('/api/storage'));
  }
  cleanup(apply: boolean) {
    return this.p(this.http.post<{ items: unknown[]; bytes: number }>(`/api/storage/cleanup?apply=${apply}`, {}));
  }
  backup() { return this.p(this.http.post<{ dir: string; integrity_ok: boolean }>('/api/storage/backup', {})); }
  searchTopics(text: string, category: string, status: string, offset = 0) {
    const q = new URLSearchParams({ text, limit: '50', offset: String(offset) });
    if (category) q.set('category', category);
    if (status) q.set('status', status);
    return this.p(this.http.get<{ total: number; items: TopicRow[] }>(`/api/topics/search?${q}`));
  }
  reviseTopic(id: string, question: string, reason: string) {
    return this.p(this.http.put<TopicRow>(`/api/topics/${id}`, { question, reason }));
  }
  score(id: string) {
    return this.p(this.http.get<{ score: number | null; eligible: boolean; unavailable: string[];
      components: Record<string, { value: number | null; method: string }> }>(`/api/topics/${id}/score`));
  }
  duplicates(id: string) {
    return this.p(this.http.get<{ kind: string; id: string; question: string; similarity: number }[]>(
      `/api/topics/${id}/duplicates`));
  }
  evidence(job: string) { return this.p(this.http.get<Evidence>(`/api/jobs/${job}/evidence`)); }
  rerunEvidence(job: string) { return this.p(this.http.post<QTask>(`/api/jobs/${job}/evidence`, {})); }
  strengthenEvidence(job: string) {
    return this.p(this.http.post<{ added: string[]; status: string; log: string[] }>(
      `/api/jobs/${job}/evidence/strengthen`, {}));
  }
  acceptEvidence(job: string, reason: string) {
    return this.p(this.http.post<Evidence['state']>(`/api/jobs/${job}/evidence/accept`, { reason }));
  }
  qualityList() {
    return this.p(this.http.get<{ id: string; topic: string; state: string; shape: string;
      evidence: string; qa: string }[]>('/api/quality'));
  }
  qa(job: string) { return this.p(this.http.get<QaReport>(`/api/jobs/${job}/qa`)); }
  runQa(job: string, deep: boolean) {
    return this.p(this.http.post<QaReport | QTask>(`/api/jobs/${job}/qa?deep=${deep}`, {}));
  }
  publications() {
    return this.p(this.http.get<{ items: Publication[]; missed: Publication[];
      platforms: Record<string, unknown>; authorized: boolean; emergency_stop: boolean }>('/api/publications'));
  }
  planPublications(job: string) { return this.p(this.http.post<Publication[]>(`/api/jobs/${job}/publications`, {})); }
  runPublication(id: string) { return this.p(this.http.post<QTask>(`/api/publications/${id}/run`, {})); }
  recordPublication(id: string, url: string) {
    return this.p(this.http.post<Publication>(`/api/publications/${id}/record`, { url }));
  }
  resolvePublication(id: string, uploaded: boolean, url = '') {
    return this.p(this.http.post<Publication>(`/api/publications/${id}/resolve`, { uploaded, url }));
  }
  reschedule(id: string, utc: string) {
    return this.p(this.http.post<Publication>(`/api/publications/${id}/reschedule`, { utc }));
  }
  analytics() {
    return this.p(this.http.get<{ analytics: Overview['analytics'];
      revenue: { actual_by_currency: Record<string, Record<string, number>>; records: Record<string, unknown>[];
                 forecasts: Record<string, unknown>[]; warnings: string[] } }>('/api/analytics/summary'));
  }
  snapshots() {
    return this.p(this.http.get<{ platform: string; remote_id: string; job_id: string | null; observed_at: string;
      period: string; metrics: Record<string, number | string | null> }[]>('/api/analytics/snapshots'));
  }
  importAnalytics(file: File) {
    const fd = new FormData();
    fd.append('file', file);
    return this.p(this.http.post<{ inserted: number; duplicates_skipped: number }>('/api/analytics/import', fd));
  }
  addRevenue(body: Record<string, unknown>) { return this.p(this.http.post('/api/revenue', body)); }
  weeklyReport() {
    return this.p(this.http.post<{ files: string[]; recommendations: { recommendation: string; evidence: string }[] }>(
      '/api/reports/weekly', {}));
  }
}

export function gb(bytes: number | null | undefined): string {
  return bytes == null ? '—' : `${(bytes / 1024 ** 3).toFixed(1)} GB`;
}

export function chipClass(status: string): string {
  if (['pass', 'done', 'verified', 'EXPORTED', 'published', 'validated', 'uploaded', 'ok'].includes(status)) return 'ok';
  if (['fail', 'failed', 'dead', 'blocked', 'insufficient', 'FAILED', 'needs_check', 'conflicting'].includes(status)) return 'bad';
  if (['running', 'queued', 'working'].includes(status)) return 'working';
  return 'review';
}
