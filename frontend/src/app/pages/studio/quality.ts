import { Component, OnInit, inject, input, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { errorText } from '../../api';
import { Evidence, QaReport, StudioApi, chipClass } from '../../studio-api';

/** Quality control for one video: evidence per claim (sources, passages, conflicts) and
 *  the QA manifest (hard failures, warnings, human-review items). */
@Component({
  selector: 'app-quality',
  imports: [RouterLink, FormsModule],
  template: `
    <p><a [routerLink]="['/videos', id()]">← Back to the video</a></p>
    <h1>Quality control</h1>
    <p class="muted small">{{ id() }}</p>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    @if (notice()) { <div class="banner ok" role="status">{{ notice() }}</div> }

    <section class="card">
      <div class="row spread">
        <h2>Evidence</h2>
        <div class="row">
          <button (click)="strengthen()" [disabled]="busy()">{{ busy() ? 'Searching…' : 'Find sources for figures' }}</button>
          <button (click)="rerun()">Check again (queued)</button>
        </div>
      </div>
      @if (ev(); as e) {
        <p><span [class]="'chip ' + chip(e.state.status)">{{ e.state.status }}</span>
          @if (!e.state.current && e.state.status !== 'missing') { <span class="small warn"> the script or research changed since the check</span> }</p>
        @for (p of e.state.problems; track p) { <div class="small warn">• {{ p }}</div> }
        @if (e.report; as r) {
          <p class="small muted">{{ r.method }}</p>
          <div class="table-wrap"><table>
            <thead><tr><th>Claim</th><th>Status</th><th>Supported by</th><th>Notes</th></tr></thead>
            <tbody>
              @for (c of r.claims; track c.claim_id) {
                <tr>
                  <td>{{ c.text }}</td>
                  <td><span [class]="'chip ' + chip(c.status)">{{ c.status }}</span></td>
                  <td class="small">{{ c.sites.join(', ') || '—' }}
                    @for (sid of keys(c.passages); track sid) {
                      <details><summary>{{ sid }} passage</summary><p class="small">{{ c.passages[sid] }}</p></details>
                    }</td>
                  <td class="small">@for (n of c.notes; track n) { <div>{{ n }}</div> }</td>
                </tr>
              }
            </tbody>
          </table></div>
        }
        @if (e.state.status === 'insufficient') {
          <div class="accept">
            <label for="reason"><b>I checked these problems myself</b> (what you checked; tied to this exact script):</label>
            <textarea id="reason" rows="2" [(ngModel)]="reason"></textarea>
            <button (click)="accept()" [disabled]="reason().trim().length < 10">Accept for this script</button>
          </div>
        }
      } @else { <p class="muted">Loading…</p> }
    </section>

    <section class="card">
      <div class="row spread">
        <h2>QA manifest</h2>
        <div class="row">
          <button (click)="runQa(false)">Quick check</button>
          <button (click)="runQa(true)">Full scan (queued)</button>
        </div>
      </div>
      @if (qa(); as q) {
        <p><span [class]="'chip ' + chip(q.overall === 'needs_review' ? 'review' : q.overall)">{{ q.overall }}</span>
          <span class="small muted"> {{ q.hard_failures ?? 0 }} hard · {{ q.review_items ?? 0 }} review ·
          {{ q.warnings ?? 0 }} warnings {{ q.created ? '· ' + q.created.slice(0, 16) : '' }}</span></p>
        @if (!q.checks.length) { <p class="muted">Not checked yet.</p> }
        <div class="table-wrap"><table>
          <thead><tr><th>Group</th><th>Check</th><th>Level</th><th>Result</th><th>Detail</th></tr></thead>
          <tbody>
            @for (c of sorted(q); track c.group + c.name) {
              <tr>
                <td class="small">{{ c.group }}</td><td>{{ c.name }}</td>
                <td class="small">{{ c.level }}</td>
                <td><span [class]="'chip ' + chip(c.status === 'not_run' ? 'review' : c.status)">{{ c.status }}</span></td>
                <td class="small">{{ c.detail }}</td>
              </tr>
            }
          </tbody>
        </table></div>
        <p class="small muted">A check that could not run is "not_run", never counted as passed.</p>
      }
    </section>
  `,
  styles: `.accept { display: grid; gap: .5rem; margin-top: 1rem; } details summary { cursor: pointer; font-size: .82rem; }`,
})
export class QualityPage implements OnInit {
  private api = inject(StudioApi);
  id = input.required<string>();
  ev = signal<Evidence | null>(null);
  qa = signal<QaReport | null>(null);
  error = signal('');
  notice = signal('');
  reason = signal(''); // signals: this app is zoneless
  busy = signal(false);
  chip = chipClass;
  keys = Object.keys;

  ngOnInit() { this.load(); }

  sorted(q: QaReport) {
    const rank: Record<string, number> = { fail: 0, not_run: 1, pass: 2 };
    return [...q.checks].sort((a, b) => rank[a.status] - rank[b.status]);
  }

  async load() {
    try {
      this.ev.set(await this.api.evidence(this.id()));
      this.qa.set(await this.api.qa(this.id()));
    } catch (e) { this.error.set(errorText(e)); }
  }

  async rerun() {
    try { await this.api.rerunEvidence(this.id()); this.notice.set('Evidence check queued (Video factory).'); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async strengthen() {
    this.busy.set(true); this.error.set('');
    try {
      const r = await this.api.strengthenEvidence(this.id());
      this.notice.set(r.added.length ? `${r.added.length} source(s) added from Wikipedia's citations; evidence: ${r.status}.`
                                     : `No new source found (${r.log[r.log.length - 1] ?? ''}).`);
      await this.load();
    } catch (e) { this.error.set(errorText(e)); }
    finally { this.busy.set(false); }
  }

  async accept() {
    try { await this.api.acceptEvidence(this.id(), this.reason()); this.reason.set(''); this.notice.set('Accepted.'); await this.load(); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async runQa(deep: boolean) {
    try {
      const r = await this.api.runQa(this.id(), deep);
      if (deep) this.notice.set('Full QA scan queued (Video factory).'); else this.qa.set(r as QaReport);
    } catch (e) { this.error.set(errorText(e)); }
  }
}
