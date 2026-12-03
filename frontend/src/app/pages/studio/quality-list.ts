import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { errorText } from '../../api';
import { StudioApi, chipClass } from '../../studio-api';

type Row = { id: string; topic: string; state: string; shape: string; evidence: string; qa: string };

/** Quality: every video with its fact-check (evidence) and QA status; open one to see each
 *  claim, find sources or accept what you checked. */
@Component({
  selector: 'app-quality-list',
  imports: [RouterLink],
  template: `
    <h1>Quality</h1>
    <p class="muted">Calendar videos need the fact check passed (or accepted by you) before the final approval.</p>
    <div class="row">
      <label class="check"><input type="checkbox" [checked]="onlyBlocked()" (change)="onlyBlocked.set($any($event.target).checked)">
        Only videos that need attention</label>
      <button (click)="load()">↻ Refresh</button>
    </div>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    @if (loading() && !rows().length) { <div class="progress indeterminate"><div></div></div> }
    <div class="card table-wrap"><table>
      <thead><tr><th>Video</th><th>Format</th><th>Fact check</th><th>QA</th><th></th></tr></thead>
      <tbody>
        @for (r of shown(); track r.id) {
          <tr>
            <td><a [routerLink]="['/videos', r.id]">{{ r.topic }}</a><div class="small muted">{{ r.id }}</div></td>
            <td>{{ r.shape === 'long' ? 'Long' : 'Short' }}</td>
            <td><span [class]="'chip ' + chip(r.evidence)">{{ r.evidence }}</span></td>
            <td><span [class]="'chip ' + chip(r.qa === 'needs_review' ? 'review' : r.qa)">{{ r.qa }}</span></td>
            <td><a class="button" [routerLink]="['/quality', r.id]">Open</a></td>
          </tr>
        } @empty { <tr><td colspan="5" class="muted">No videos{{ onlyBlocked() ? ' need attention' : '' }}.</td></tr> }
      </tbody>
    </table></div>
  `,
})
export class QualityListPage implements OnInit {
  private api = inject(StudioApi);
  rows = signal<Row[]>([]);
  onlyBlocked = signal(true);
  loading = signal(false);
  error = signal('');
  chip = chipClass;
  shown = computed(() => this.rows().filter((r) => !this.onlyBlocked() ||
    ['insufficient', 'stale', 'missing'].includes(r.evidence) || r.qa === 'blocked'));

  ngOnInit() { this.load(); }

  async load() {
    this.loading.set(true);
    try { this.rows.set(await this.api.qualityList()); this.error.set(''); }
    catch (e) { this.error.set(errorText(e)); }
    finally { this.loading.set(false); }
  }
}
