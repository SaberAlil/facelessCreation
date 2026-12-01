import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { errorText } from '../../api';
import { QTask, StudioApi, chipClass } from '../../studio-api';

/** Video factory: the durable production queue (survives restarts), with retry, cancel,
 *  pause/resume and each task's log. */
@Component({
  selector: 'app-factory',
  imports: [RouterLink],
  template: `
    <div class="row spread">
      <div><h1>Video factory</h1>
        <p class="muted">Persistent queue: tasks survive restarts; a worker crash is recovered without duplicates.</p></div>
      <div class="row">
        <select [value]="status()" (change)="status.set($any($event.target).value); load()" aria-label="Filter by status">
          <option value="">All</option>
          @for (s of statuses; track s) { <option [value]="s">{{ s }}</option> }
        </select>
        <button (click)="togglePause()">{{ paused() ? '▶ Resume queue' : '⏸ Pause queue' }}</button>
        <button (click)="load()">↻</button>
      </div>
    </div>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    <div class="row counts">
      @for (k of keys(counts()); track k) { <span [class]="'chip ' + chip(k)">{{ k }}: {{ counts()[k] }}</span> }
    </div>
    @if (loading() && !items().length) { <div class="progress indeterminate"><div></div></div> }
    @if (!loading() && !items().length) {
      <div class="card"><p class="muted">No tasks{{ status() ? ' with status ' + status() : '' }}.
        Prepare a day from the Studio page or run <code>faceless daily</code>.</p></div>
    }
    <div class="table-wrap card"><table>
      <thead><tr><th>Task</th><th>Target</th><th>Status</th><th>Attempts</th><th>Created</th><th></th></tr></thead>
      <tbody>
        @for (t of items(); track t.id) {
          <tr>
            <td><b>{{ t.type }}</b><div class="small muted">{{ t.id }}</div></td>
            <td class="small">
              @if (t.job_id) { <a [routerLink]="['/videos', t.job_id]">{{ t.job_id }}</a> }
              @else { {{ t.topic_id || paramText(t) }} }
            </td>
            <td><span [class]="'chip ' + chip(t.status)">{{ t.status }}</span>
              @if (t.cancel_requested) { <span class="small warn"> cancel requested</span> }
              @if (t.error) { <div class="small bad">{{ t.error_class }}: {{ t.error }}</div> }</td>
            <td>{{ t.attempts }}/{{ t.max_attempts }}</td>
            <td class="small muted">{{ t.created.slice(0, 16).replace('T', ' ') }}</td>
            <td class="actions">
              <button class="link" (click)="toggleLog(t)" [attr.aria-expanded]="open() === t.id">Log</button>
              @if (['failed', 'dead', 'cancelled'].includes(t.status) && t.type !== 'publish') {
                <button class="link" (click)="retry(t)">Retry</button> }
              @if (['queued', 'running'].includes(t.status)) { <button class="link" (click)="cancel(t)">Cancel</button> }
            </td>
          </tr>
          @if (open() === t.id) {
            <tr><td colspan="6"><pre>{{ logText() }}</pre></td></tr>
          }
        }
      </tbody>
    </table></div>
  `,
  styles: `
    .counts { margin: .5rem 0 1rem; }
    .actions { white-space: nowrap; }
    pre { white-space: pre-wrap; font-size: .82rem; margin: 0; max-height: 16rem; overflow: auto; }
  `,
})
export class FactoryPage implements OnInit, OnDestroy {
  private api = inject(StudioApi);
  statuses = ['queued', 'running', 'done', 'failed', 'dead', 'cancelled'];
  items = signal<QTask[]>([]);
  counts = signal<Record<string, number>>({});
  status = signal('');
  paused = signal(false);
  loading = signal(false);
  error = signal('');
  open = signal('');
  logText = signal('');
  chip = chipClass;
  keys = Object.keys;
  private timer: ReturnType<typeof setInterval> | undefined;

  ngOnInit() { this.load(); this.timer = setInterval(() => this.load(), 10000); }
  ngOnDestroy() { clearInterval(this.timer); }

  paramText(t: QTask) { return JSON.stringify(t.params); }

  async load() {
    this.loading.set(true);
    try {
      const r = await this.api.queue(this.status());
      this.items.set(r.items); this.counts.set(r.counts);
      this.paused.set((await this.api.overview()).queue_paused);
      this.error.set('');
    } catch (e) { this.error.set(errorText(e)); }
    finally { this.loading.set(false); }
  }

  async toggleLog(t: QTask) {
    if (this.open() === t.id) { this.open.set(''); return; }
    try {
      const full = await this.api.task(t.id);
      this.logText.set((full.log ?? []).map((l) => `${l.ts} ${l.level}: ${l.message}`).join('\n') || 'No log yet.');
      this.open.set(t.id);
    } catch (e) { this.error.set(errorText(e)); }
  }

  async retry(t: QTask) { await this.act(() => this.api.retry(t.id)); }

  async cancel(t: QTask) {
    if (!confirm(t.status === 'running' ? 'The task finishes its current write, then stops. Cancel?' : 'Cancel this task?')) return;
    await this.act(() => this.api.cancel(t.id));
  }

  async togglePause() { await this.act(() => this.api.control('queue_paused', this.paused() ? '0' : '1', 'factory')); }

  private async act(fn: () => Promise<unknown>) {
    try { await fn(); await this.load(); } catch (e) { this.error.set(errorText(e)); }
  }
}
