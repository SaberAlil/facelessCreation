import { Component, OnInit, inject, signal } from '@angular/core';
import { errorText } from '../../api';
import { Disk, StudioApi, gb } from '../../studio-api';

/** System: disk usage and forecast, safe cleanup (dry run first), backups, machine. */
@Component({
  selector: 'app-system',
  template: `
    <h1>System</h1>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    @if (notice()) { <div class="banner ok" role="status">{{ notice() }}</div> }
    @if (disk(); as d) {
      <section class="card">
        <h2>Storage</h2>
        <div class="bar" role="img" [attr.aria-label]="'Disk ' + pct(d) + '% used'">
          <div [style.width.%]="pct(d)" [class.full]="!d.ok"></div></div>
        <p>{{ gb(d.free_bytes) }} free of {{ gb(d.total_bytes) }} · safety margin {{ gb(d.min_free_bytes) }}
          @if (!d.ok) { <b class="bad"> — below the margin: production is blocked</b> }</p>
        @for (k of keys(d.folders); track k) { <div class="line small">data/{{ k }}: {{ gb(d.folders[k]) }}</div> }
        @if (forecast(); as f) {
          <p class="small">Measured {{ f['jobs_measured'] }} finished video(s). Space for
            <b>{{ f['pairs_that_fit'] }}</b> more topic pair(s) = <b>{{ f['days_that_fit'] }}</b> production day(s);
            reserve wanted {{ f['reserve_days_wanted'] }} day(s)
            @if (!f['reserve_possible']) { <span class="warn"> — not possible on this disk</span> }.</p>
        }
      </section>
      <section class="card">
        <div class="row spread"><h2>Cleanup</h2>
          <button (click)="clean()" [disabled]="!preview().length">Remove {{ gb(previewBytes()) }}</button></div>
        <p class="small muted">Only regenerable files: temporary work folders, previews of exported videos, rejected or old
          thumbnail sets, expired source caches. Masters, approved outputs, research and your files are never touched.</p>
        @for (i of preview(); track i.path) { <div class="line small">{{ gb(i.bytes) }} · {{ i.reason }} · <code>{{ i.path }}</code></div> }
        @empty { <p class="muted">Nothing to clean.</p> }
      </section>
    }
    <section class="card">
      <div class="row spread"><h2>Backup</h2><button (click)="backup()">Back up now</button></div>
      <p class="small muted">Copies the database (consistent online copy), the settings and the topic plan to data/backups/.
        Restore: stop the app, then <code>faceless restore data/backups/backup-…</code>.</p>
    </section>
  `,
  styles: `
    .bar { height: 14px; border-radius: 999px; background: var(--line); overflow: hidden; margin: .4rem 0; }
    .bar > div { height: 100%; background: var(--accent); } .bar > div.full { background: var(--bad); }
    .line { padding: .3rem 0; border-bottom: 1px solid var(--line); }
  `,
})
export class SystemPage implements OnInit {
  private api = inject(StudioApi);
  disk = signal<Disk | null>(null);
  forecast = signal<Record<string, number | boolean | null> | null>(null);
  preview = signal<{ path: string; bytes: number; reason: string }[]>([]);
  previewBytes = signal(0);
  error = signal('');
  notice = signal('');
  gb = gb;
  keys = Object.keys;

  ngOnInit() { this.load(); }
  pct(d: Disk) { return Math.round((d.used_bytes / d.total_bytes) * 100); }

  async load() {
    try {
      const r = await this.api.storage();
      this.disk.set(r.disk); this.forecast.set(r.forecast);
      this.preview.set(r.cleanup_preview.items); this.previewBytes.set(r.cleanup_preview.bytes);
    } catch (e) { this.error.set(errorText(e)); }
  }

  async clean() {
    if (!confirm(`Delete ${this.preview().length} temporary item(s)? They can be regenerated.`)) return;
    try { const r = await this.api.cleanup(true); this.notice.set(`Removed ${gb(r.bytes)}.`); await this.load(); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async backup() {
    try { const r = await this.api.backup(); this.notice.set(`Backup ${r.integrity_ok ? 'verified' : 'FAILED CHECK'}: ${r.dir}`); }
    catch (e) { this.error.set(errorText(e)); }
  }
}
