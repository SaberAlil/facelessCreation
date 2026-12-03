import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorText } from '../../api';
import { StudioApi } from '../../studio-api';

type RevenueForm = { kind: string; source: string; period_start: string; period_end: string;
  amount: number; currency: string };

type Snap = { platform: string; remote_id: string; job_id: string | null; observed_at: string;
  period: string; metrics: Record<string, number | string | null> };

/** Analytics, revenue and the weekly report — collected data only, never estimated. */
@Component({
  selector: 'app-insights',
  imports: [FormsModule],
  template: `
    <h1>Insights</h1>
    <p class="muted">Only data you imported (or an authorized API provided). Missing values show as "unavailable".
      Forecasts are labelled and never counted as income.</p>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    @if (notice()) { <div class="banner ok" role="status">{{ notice() }}</div> }

    <section class="card">
      <h2>Import analytics</h2>
      <p class="small">CSV or JSON with columns <code>platform, remote_id, observed_at (with time zone), period
        (lifetime|day|range)</code> and any of <code>views, likes, comments, shares, saves, watch_time_hours,
        ctr_percent, avg_view_duration_s, subscribers_gained, followers_gained, revenue, currency…</code>.
        One bad row rejects the whole file.</p>
      <div class="row"><input type="file" accept=".csv,.json" (change)="upload($event)" aria-label="Analytics file">
        <a class="button" href="/api/analytics/export?format=csv">Export CSV</a>
        <a class="button" href="/api/analytics/export?format=json">Export JSON</a></div>
    </section>

    <section class="card">
      <div class="row spread"><h2>Overview</h2>
        <select [ngModel]="platform()" (ngModelChange)="platform.set($event)" aria-label="Platform filter">
          <option value="">All platforms</option><option value="youtube">YouTube</option><option value="tiktok">TikTok</option>
        </select></div>
      @for (p of keys(summary()); track p) {
        <div class="line"><b>{{ p }}</b> — {{ summary()[p].videos_with_data }} video(s) with data ·
          views {{ summary()[p].totals_latest_lifetime['views'] ?? 'unavailable' }} ·
          likes {{ summary()[p].totals_latest_lifetime['likes'] ?? 'unavailable' }}
          <span class="small muted">(latest lifetime snapshot per video; platforms are not merged)</span></div>
      }
      <div class="table-wrap"><table>
        <thead><tr><th>Platform</th><th>Video</th><th>Observed</th><th>Period</th><th>Views</th><th>Watch h</th><th>CTR %</th></tr></thead>
        <tbody>
          @for (s of filtered(); track s.platform + s.remote_id + s.observed_at + s.period) {
            <tr><td>{{ s.platform }}</td><td class="small">{{ s.remote_id }}</td><td class="small">{{ s.observed_at.slice(0, 16) }}</td>
              <td>{{ s.period }}</td><td>{{ s.metrics['views'] ?? '—' }}</td>
              <td>{{ s.metrics['watch_time_hours'] ?? '—' }}</td><td>{{ s.metrics['ctr_percent'] ?? '—' }}</td></tr>
          } @empty { <tr><td colspan="7" class="muted">No observations yet.</td></tr> }
        </tbody>
      </table></div>
    </section>

    <section class="card">
      <h2>Revenue</h2>
      @for (cur of keys(revenue()); track cur) {
        <div class="line"><b>{{ cur }}</b>:
          @for (src of keys(revenue()[cur]); track src) { {{ src }} {{ revenue()[cur][src].toFixed(2) }} · }</div>
      } @empty { <p class="muted">No actual revenue recorded.</p> }
      @for (w of warnings(); track w) { <div class="small warn">{{ w }}</div> }
      <form class="row form" (ngSubmit)="addRevenue()">
        <select [ngModel]="rev().kind" (ngModelChange)="setRev('kind', $event)" name="kind" aria-label="Kind"><option value="actual">Actual</option><option value="forecast">Forecast</option></select>
        <select [ngModel]="rev().source" (ngModelChange)="setRev('source', $event)" name="source" aria-label="Source">
          @for (s of sources; track s) { <option [value]="s">{{ s }}</option> }</select>
        <input type="date" [ngModel]="rev().period_start" (ngModelChange)="setRev('period_start', $event)" name="ps" aria-label="Period start" required>
        <input type="date" [ngModel]="rev().period_end" (ngModelChange)="setRev('period_end', $event)" name="pe" aria-label="Period end" required>
        <input type="number" step="0.01" [ngModel]="rev().amount" (ngModelChange)="setRev('amount', $event)" name="amount" aria-label="Amount" required>
        <input [ngModel]="rev().currency" (ngModelChange)="setRev('currency', $event)" name="currency" maxlength="3" size="4" aria-label="Currency">
        <button type="submit">Add</button>
      </form>
    </section>

    <section class="card">
      <div class="row spread"><h2>Weekly report</h2><button (click)="report()">Generate now</button></div>
      @for (r of recs(); track r.recommendation) { <div class="line">{{ r.recommendation }} <span class="small muted">— {{ r.evidence }}</span></div> }
      @for (f of files(); track f) { <div class="small muted">{{ f }}</div> }
    </section>
  `,
  styles: `.line { padding: .4rem 0; border-bottom: 1px solid var(--line); } .form { margin-top: .8rem; }`,
})
export class InsightsPage implements OnInit {
  private api = inject(StudioApi);
  keys = Object.keys;
  sources = ['youtube', 'tiktok', 'affiliate', 'sponsorship', 'digital_product', 'membership', 'other'];
  summary = signal<Record<string, { videos_with_data: number; totals_latest_lifetime: Record<string, number | null> }>>({});
  revenue = signal<Record<string, Record<string, number>>>({});
  warnings = signal<string[]>([]);
  snaps = signal<Snap[]>([]);
  platform = signal('');
  filtered = computed(() => this.snaps().filter((s) => !this.platform() || s.platform === this.platform()));
  recs = signal<{ recommendation: string; evidence: string }[]>([]);
  files = signal<string[]>([]);
  error = signal('');
  notice = signal('');
  rev = signal<RevenueForm>({ kind: 'actual', source: 'youtube', period_start: '',
    period_end: '', amount: 0, currency: 'EUR' }); // signals: this app is zoneless
  setRev(k: keyof RevenueForm, v: string | number) { this.rev.update((r) => ({ ...r, [k]: v })); }

  ngOnInit() { this.load(); }

  async load() {
    try {
      const r = await this.api.analytics();
      this.summary.set(r.analytics); this.revenue.set(r.revenue.actual_by_currency);
      this.warnings.set(r.revenue.warnings);
      this.snaps.set(await this.api.snapshots());
    } catch (e) { this.error.set(errorText(e)); }
  }

  async upload(ev: Event) {
    const f = (ev.target as HTMLInputElement).files?.[0];
    if (!f) return;
    try {
      const r = await this.api.importAnalytics(f);
      this.notice.set(`${r.inserted} observation(s) imported, ${r.duplicates_skipped} already present.`);
      await this.load();
    } catch (e) { this.error.set(errorText(e)); }
  }

  async addRevenue() {
    try { await this.api.addRevenue({ ...this.rev() }); this.notice.set('Saved.'); await this.load(); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async report() {
    try { const r = await this.api.weeklyReport(); this.recs.set(r.recommendations); this.files.set(r.files); }
    catch (e) { this.error.set(errorText(e)); }
  }
}
