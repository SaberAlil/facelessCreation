import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { errorText } from '../../api';
import { Overview, StudioApi, chipClass, gb } from '../../studio-api';

/** Studio dashboard: today's five questions, production status, queue, reserve, storage,
 *  resources, platform status and the owner's controls (all live from the backend). */
@Component({
  selector: 'app-studio-dashboard',
  imports: [RouterLink],
  template: `
    <div class="row spread">
      <div>
        <h1>Studio</h1>
        <p class="muted">{{ o()?.date }} · {{ o()?.timezone }} · Five Questions. Five Answers. Every Day.</p>
      </div>
      <button (click)="load()" [disabled]="loading()">{{ loading() ? 'Loading…' : '↻ Refresh' }}</button>
    </div>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    @if (notice()) { <div class="banner ok" role="status">{{ notice() }}</div> }
    @if (!o() && loading()) { <div class="card"><div class="progress indeterminate"><div></div></div></div> }

    @if (o(); as d) {
      @if (d.emergency_stop) {
        <div class="banner error" role="alert"><b>Emergency stop is ON.</b> Nothing is claimed, scheduled or published.
          <button (click)="toggle('emergency_stop', false)">Clear emergency stop</button></div>
      }

      <section class="card controls" aria-label="Operating controls">
        <div class="row">
          <label>Mode
            <select [value]="d.mode" (change)="setMode($any($event.target).value)">
              <option value="manual">Manual</option>
              <option value="approval">Approval (safe default)</option>
              <option value="autopilot">Autopilot (only when every check passes)</option>
            </select>
          </label>
          <label class="check"><input type="checkbox" [checked]="d.scheduler_enabled"
            (change)="toggle('scheduler_enabled', $any($event.target).checked)"> Daily scheduler</label>
          <label class="check"><input type="checkbox" [checked]="d.queue_paused"
            (change)="toggle('queue_paused', $any($event.target).checked)"> Pause queue</label>
          <span class="chip" [class.ok]="!d.publish_authorized">Live publishing:
            {{ d.publish_authorized ? 'authorized' : 'off (dry run / manual)' }}</span>
          @if (!d.emergency_stop) {
            <button class="danger" (click)="toggle('emergency_stop', true)">⏻ Emergency stop</button>
          }
        </div>
        <p class="small muted">Autopilot never skips evidence, rights, caption or QA checks and never publishes:
          live publishing has its own authorization in the Publishing center.</p>
      </section>

      <div class="grid">
        <div class="card stat"><span class="muted small">Rendered (or later)</span><b>{{ d.counts.rendered_or_later }}</b></div>
        <div class="card stat"><span class="muted small">Exported packages</span><b>{{ d.counts.exported }}</b></div>
        <div class="card stat"><span class="muted small">Published (recorded)</span><b>{{ d.counts.published }}</b></div>
        <div class="card stat"><span class="muted small">Waiting for your review</span><b>{{ d.counts.pending_reviews }}</b></div>
        <div class="card stat"><span class="muted small">Reserve (masters)</span><b>{{ d.reserve.ready }} / {{ d.reserve.target }}</b>
          <span class="small" [class.warn]="d.reserve.disk.days_that_fit < 7">disk fits {{ d.reserve.disk.days_that_fit }} day(s)</span></div>
        <div class="card stat"><span class="muted small">Free disk</span><b [class.bad]="!d.storage.ok">{{ gb(d.storage.free_bytes) }}</b>
          <span class="small muted">min {{ gb(d.storage.min_free_bytes) }}</span></div>
      </div>

      <section class="card">
        <div class="row spread">
          <h2>Today's five questions</h2>
          <div class="row">
            <button (click)="prepare(true)" [disabled]="busy() || !d.today.complete_day">Dry run</button>
            <button class="primary" (click)="prepare(false)" [disabled]="busy() || d.emergency_stop || !d.today.complete_day">
              Prepare today</button>
          </div>
        </div>
        @if (!d.today.topics.length) { <p class="muted">No topics planned for today. Import the plan (faceless topics import).</p> }
        <div class="table-wrap"><table>
          <thead><tr><th>W</th><th>Question</th><th>Evidence</th><th>Short</th><th>Long</th><th>Next</th></tr></thead>
          <tbody>
            @for (t of d.today.topics; track t.topic_id) {
              <tr>
                <td><span class="w" [attr.data-w]="t.category">{{ t.category }}</span></td>
                <td>{{ t.question }}</td>
                <td><span class="chip" [class]="'chip ' + chip(t.research_status)">{{ t.research_status }}</span></td>
                @for (f of ['short', 'long']; track f) {
                  <td>@if (t.jobs[f]) {
                    <a [routerLink]="['/videos', t.jobs[f]]">{{ t.states[f] }}</a> ·
                    <a [routerLink]="['/quality', t.jobs[f]]" class="small">QA</a>
                  } @else { <span class="muted">—</span> }</td>
                }
                <td class="small muted">{{ t.action }}</td>
              </tr>
            }
          </tbody>
        </table></div>
        <p class="small muted">Disk space for {{ d.today.storage.pairs_that_fit }} more topic pair(s).</p>
      </section>

      <div class="cols">
        <section class="card">
          <h2>Waiting for you</h2>
          @for (r of d.reviews; track r.id) {
            <div class="line"><a [routerLink]="['/videos', r.id]">{{ r.topic }}</a>
              <span class="chip review">{{ r.state === 'RENDERED' ? 'final review' : 'script review' }}</span></div>
          } @empty { <p class="muted">Nothing to review.</p> }
        </section>
        <section class="card">
          <h2>Queue</h2>
          <div class="row">
            @for (k of objectKeys(d.queue); track k) { <span [class]="'chip ' + chip(k)">{{ k }}: {{ d.queue[k] }}</span> }
            @if (!objectKeys(d.queue).length) { <span class="muted">Empty.</span> }
          </div>
          @for (f of d.failed_tasks; track f.id) {
            <div class="line small"><span class="bad">{{ f.type }}</span> {{ f.error_class }} — {{ f.error }}</div>
          }
          <p><a routerLink="/factory">Open the video factory →</a></p>
        </section>
      </div>

      <div class="cols">
        <section class="card">
          <h2>Next publication slots</h2>
          @for (s of d.next_slots; track s.utc + s.category + s.format) {
            <div class="line small">{{ s.local.slice(11, 16) }} · {{ s.category }} · {{ s.format }}</div>
          } @empty { <p class="muted">No more slots today.</p> }
          <p class="small muted">Long video first, its Short 45 minutes later (configurable).</p>
        </section>
        <section class="card">
          <h2>Machine</h2>
          <div class="line small">CPU: {{ d.resources.cpu.cores }} cores, load {{ d.resources.cpu.load_1m?.toFixed(1) ?? '—' }}</div>
          @if (d.resources.ram; as ram) {
            <div class="line small">RAM: {{ ((ram['total_mib'] - ram['available_mib']) / 1024).toFixed(1) }} / {{ (ram['total_mib'] / 1024).toFixed(1) }} GiB used</div>
          }
          @if (d.resources.gpu; as g) {
            <div class="line small">GPU: {{ g['name'] }} · VRAM {{ g['used_mib'] }} / {{ g['total_mib'] }} MiB</div>
          } @else { <div class="line small muted">GPU: not visible</div> }
          <div class="line small">Platforms: YouTube and TikTok — manual export (no account connected)</div>
          <p><a routerLink="/system">System →</a></p>
        </section>
      </div>

      <section class="card">
        <h2>Audience and revenue (collected data only)</h2>
        @for (p of objectKeys(d.analytics); track p) {
          <div class="line small"><b>{{ p }}</b>: {{ d.analytics[p].videos_with_data }} video(s) with data ·
            views {{ d.analytics[p].totals_latest_lifetime['views'] ?? 'unavailable' }}</div>
        }
        <div class="line small">Actual revenue: {{ revenueText(d.revenue) }}</div>
        <p><a routerLink="/insights">Insights →</a></p>
      </section>
    }
  `,
  styles: `
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: .75rem; margin-bottom: 1rem; }
    .stat { display: flex; flex-direction: column; gap: .2rem; margin: 0; }
    .stat b { font-size: 1.5rem; }
    .cols { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 1rem; }
    .line { padding: .35rem 0; border-bottom: 1px solid var(--line); }
    label { display: inline-flex; gap: .4rem; align-items: center; }
    .controls .row { gap: 1.2rem; }
    button.danger { border-color: var(--bad); color: var(--bad); }
    .w { font-weight: 800; font-size: .8rem; padding: .1rem .45rem; border-radius: 6px; color: #1D163D; }
    .w[data-w='WHO'] { background: #FF5485; } .w[data-w='WHAT'] { background: #FFD43B; }
    .w[data-w='WHERE'] { background: #3DDCC4; } .w[data-w='WHEN'] { background: #9674FF; }
    .w[data-w='WHY'] { background: #4929DC; color: #FFD43B; }
    h2 { margin-top: 0; }
  `,
})
export class StudioDashboard implements OnInit, OnDestroy {
  private api = inject(StudioApi);
  o = signal<Overview | null>(null);
  loading = signal(false);
  busy = signal(false);
  error = signal('');
  notice = signal('');
  gb = gb;
  chip = chipClass;
  objectKeys = Object.keys;
  private timer: ReturnType<typeof setInterval> | undefined;

  ngOnInit() { this.load(); this.timer = setInterval(() => this.load(true), 15000); }
  ngOnDestroy() { clearInterval(this.timer); }

  async load(quiet = false) {
    if (!quiet) this.loading.set(true);
    try { this.o.set(await this.api.overview()); if (!quiet) this.error.set(''); }
    catch (e) { this.error.set(errorText(e)); }
    finally { this.loading.set(false); }
  }

  async setMode(mode: string) {
    if (mode === 'autopilot' && !confirm('Autopilot approves only what passes every mandatory check. Continue?')) {
      await this.load(); return;
    }
    await this.act(() => this.api.control('mode', mode, 'dashboard'), `Mode: ${mode}`);
  }

  async toggle(key: string, on: boolean) {
    if (key === 'emergency_stop' && on && !confirm('Stop all automatic work and publishing now?')) return;
    await this.act(() => this.api.control(key, on ? '1' : '0', 'dashboard'), 'Saved');
  }

  async prepare(dry: boolean) {
    const d = this.o();
    if (!d) return;
    await this.act(async () => {
      const r = await this.api.daily(d.date, dry);
      this.notice.set(dry ? `Dry run: ${r.queued.length} topic(s) would be queued.`
                          : `${r.queued.length} topic(s) queued. They stop at your script review.`);
    });
  }

  revenueText(r: Record<string, Record<string, number>>): string {
    const parts = Object.entries(r).map(([cur, by]) =>
      `${Object.values(by).reduce((a, b) => a + b, 0).toFixed(2)} ${cur}`);
    return parts.length ? parts.join(', ') : 'none recorded';
  }

  private async act(fn: () => Promise<unknown>, msg = '') {
    this.busy.set(true); this.error.set('');
    try { await fn(); if (msg) this.notice.set(msg); await this.load(true); }
    catch (e) { this.error.set(errorText(e)); }
    finally { this.busy.set(false); }
  }
}
