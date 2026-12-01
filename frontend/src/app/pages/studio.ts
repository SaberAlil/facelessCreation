import { Component, inject, signal, OnDestroy } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { FormsModule } from '@angular/forms';
import { firstValueFrom } from 'rxjs';
import { errorText } from '../api';

@Component({
  selector: 'app-studio',
  imports: [FormsModule],
  template: `
    <h1>5WKnow Studio</h1>
    <p>Five Questions. Five Answers. Every Day.</p>
    @if (error()) { <div class="banner error">{{ error() }}</div> }
    <div class="card">
      <h2>Daily production</h2>
      <p>Prepare five short/long pairs. Existing evidence and approval gates remain active.</p>
      <input type="date" [(ngModel)]="day" aria-label="Production date" />
      <button class="primary" [disabled]="busy() || !day" (click)="prepare()">Prepare day</button>
      <button (click)="refresh()">Refresh</button>
      @if (state(); as s) {
        <p>Free disk: {{ (s.free_bytes / 1e9).toFixed(2) }} GB</p>
        <p>YouTube and TikTok: manual export only. Live publishing unavailable.</p>
        <table><thead><tr><th>Topic</th><th>Status</th><th>Attempts</th></tr></thead><tbody>
          @for (t of s.daily; track t.topic_id) {
            <tr><td>{{t.topic_id}}</td><td>{{t.status}}</td><td>{{t.attempts}}</td></tr>
          }
        </tbody></table>
      }
    </div>
    <div class="card">
      <h2>Analytics and monetization records</h2>
      <p>Import actual platform observations. Missing metrics remain unknown; snapshots are not summed as revenue.</p>
      <select [(ngModel)]="platform" aria-label="Platform"><option>youtube</option><option>tiktok</option></select>
      <input [(ngModel)]="remoteId" placeholder="Platform video ID" />
      <label>Views <input type="number" min="0" [(ngModel)]="views" /></label>
      <label>Watch hours <input type="number" min="0" [(ngModel)]="hours" /></label>
      <label>Revenue EUR <input type="number" [(ngModel)]="revenue" /></label>
      <button [disabled]="busy() || !remoteId.trim()" (click)="save()">Save observation</button>
      @if (state(); as s) {
        <table><thead><tr><th>Video</th><th>Observed</th><th>Views</th><th>Hours</th><th>Revenue EUR</th></tr></thead><tbody>
        @for (m of s.metrics; track m.platform + m.remote_id + m.observed_at) {
          <tr><td>{{m.platform}} / {{m.remote_id}}</td><td>{{m.observed_at}}</td><td>{{m.views ?? '—'}}</td><td>{{m.watch_hours ?? '—'}}</td><td>{{m.revenue_eur ?? '—'}}</td></tr>
        }
        </tbody></table>
      }
    </div>
  `,
  styles: `table {width:100%;text-align:left} td,th {padding:.5rem} input,select,button {margin:.3rem} .card {overflow:auto}`
})
export class StudioPage implements OnDestroy {
  private http = inject(HttpClient);
  state = signal<any>(null);
  error = signal('');
  busy = signal(false);
  day = '';
  platform = 'youtube';
  remoteId = '';
  views: number | null = null;
  hours: number | null = null;
  revenue: number | null = null;
  private timer = setInterval(() => this.refresh(), 5000);
  constructor() { void this.refresh(); }
  ngOnDestroy() { clearInterval(this.timer); }
  async refresh() {
    try { const s = await firstValueFrom(this.http.get<any>('/api/studio')); this.state.set(s); if (!this.day) this.day = s.date; }
    catch (e) { this.error.set(errorText(e)); }
  }
  async prepare() {
    this.busy.set(true); this.error.set('');
    try { await firstValueFrom(this.http.post('/api/studio/daily/' + this.day, {})); await this.refresh(); }
    catch (e) { this.error.set(errorText(e)); }
    finally { this.busy.set(false); }
  }
  async save() {
    this.busy.set(true); this.error.set('');
    try { await firstValueFrom(this.http.post('/api/studio/metrics', {platform:this.platform, remote_id:this.remoteId, observed_at:new Date().toISOString(), views:this.views, watch_hours:this.hours, revenue_eur:this.revenue})); await this.refresh(); }
    catch (e) { this.error.set(errorText(e)); }
    finally { this.busy.set(false); }
  }
}
