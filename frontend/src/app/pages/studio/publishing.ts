import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { errorText } from '../../api';
import { Publication, StudioApi, chipClass } from '../../studio-api';

const PHRASE = 'I AUTHORIZE LIVE PUBLISHING';

/** Publishing center: scheduled queue, dry runs, manual uploads with URL recording,
 *  unknown outcomes, missed slots, the authorization switch and the emergency stop. */
@Component({
  selector: 'app-publishing',
  imports: [FormsModule, RouterLink],
  template: `
    <h1>Publishing center</h1>
    <p class="muted">Dry run by default. Nothing is uploaded without your explicit authorization, and the same video
      is never uploaded twice.</p>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    @if (notice()) { <div class="banner ok" role="status">{{ notice() }}</div> }

    <section class="card">
      <h2>Accounts</h2>
      <div class="line">YouTube: <b>manual export</b> — the official upload needs your Google OAuth client
        (see docs/PUBLISHING_SETUP.md).</div>
      <div class="line">TikTok: <b>manual export</b> — direct posting needs an audited Content Posting API app.
        Captions and the vertical cover are in each export.</div>
      <div class="line">Live publishing: <span [class]="'chip ' + (authorized() ? 'bad' : 'ok')">{{ authorized() ? 'authorized' : 'off' }}</span>
        @if (stopped()) { <span class="chip bad">emergency stop</span> }</div>
      @if (!authorized()) {
        <details><summary>Authorize live publishing</summary>
          <p class="small">Also requires <code>fivew.publish_enabled: true</code> in the settings and a connected account.
            Type <b>{{ phrase }}</b>:</p>
          <div class="row"><input [(ngModel)]="confirmText" aria-label="Confirmation phrase" size="34">
            <button (click)="authorize()" [disabled]="confirmText() !== phrase">Authorize</button></div>
        </details>
      } @else { <button (click)="deauthorize()">Withdraw authorization</button> }
    </section>

    <section class="card">
      <h2>Schedule a video</h2>
      <div class="row"><input [(ngModel)]="jobId" placeholder="job id (exported, QA passed)" aria-label="Job id">
        <button (click)="plan()" [disabled]="!jobId().trim()">Plan publications</button></div>
    </section>

    @if (missed().length) {
      <section class="card">
        <h2 class="warn">Missed slots ({{ missed().length }})</h2>
        <p class="small">Never published automatically after an outage. Pick a new time (UTC) or leave them.</p>
        @for (m of missed(); track m.id) {
          <div class="row line"><span>{{ m.platform }} · {{ m.job_id }} · was {{ m.scheduled_utc }}</span>
            <input type="datetime-local" #t aria-label="New time"><button (click)="reschedule(m, t.value)">Reschedule</button></div>
        }
      </section>
    }

    <section class="card">
      <h2>Queue</h2>
      @if (!items().length) { <p class="muted">No publications yet.</p> }
      <div class="table-wrap"><table>
        <thead><tr><th>Video</th><th>Platform</th><th>Mode</th><th>When (UTC)</th><th>Status</th><th></th></tr></thead>
        <tbody>
          @for (p of items(); track p.id) {
            <tr>
              <td class="small"><a [routerLink]="['/videos', p.job_id]">{{ p.job_id }}</a></td>
              <td>{{ p.platform }}</td><td>{{ p.mode }}</td>
              <td class="small">{{ p.scheduled_utc || '—' }}</td>
              <td><span [class]="'chip ' + chip(p.status)">{{ p.status }}</span>
                @if (p.url) { <div class="small"><a [href]="p.url" target="_blank" rel="noopener">{{ p.url }}</a></div> }
                @if (p.error) { <div class="small bad">{{ p.error }}</div> }</td>
              <td class="actions">
                @if (['planned', 'failed', 'validated'].includes(p.status)) {
                  <button class="link" (click)="run(p)">{{ p.mode === 'dry_run' ? 'Dry run' : 'Prepare' }}</button> }
                @if (['manual', 'validated', 'planned'].includes(p.status)) {
                  <button class="link" (click)="recording.set(p.id)">Record URL</button> }
                @if (p.status === 'needs_check') {
                  <button class="link" (click)="recording.set(p.id)">It is online</button>
                  <button class="link" (click)="notUploaded(p)">It is not online</button> }
              </td>
            </tr>
            @if (recording() === p.id) {
              <tr><td colspan="6"><div class="row">
                <input [(ngModel)]="url" placeholder="https://www.youtube.com/watch?v=… or https://www.tiktok.com/@5wknow/video/…" size="60" aria-label="Post URL">
                <button (click)="record(p)" [disabled]="!url().trim()">Save</button>
                <button class="link" (click)="recording.set('')">Cancel</button></div></td></tr>
            }
          }
        </tbody>
      </table></div>
    </section>
  `,
  styles: `.line { padding: .4rem 0; border-bottom: 1px solid var(--line); } .actions { white-space: nowrap; }`,
})
export class PublishingPage implements OnInit {
  private api = inject(StudioApi);
  phrase = PHRASE;
  items = signal<Publication[]>([]);
  missed = signal<Publication[]>([]);
  authorized = signal(false);
  stopped = signal(false);
  recording = signal('');
  error = signal('');
  notice = signal('');
  confirmText = signal(''); // signals: this app is zoneless
  jobId = signal('');
  url = signal('');
  chip = chipClass;

  ngOnInit() { this.load(); }

  async load() {
    try {
      const r = await this.api.publications();
      this.items.set(r.items); this.missed.set(r.missed);
      this.authorized.set(r.authorized); this.stopped.set(r.emergency_stop);
    } catch (e) { this.error.set(errorText(e)); }
  }

  private async act(fn: () => Promise<unknown>, msg: string) {
    this.error.set('');
    try { await fn(); this.notice.set(msg); await this.load(); } catch (e) { this.error.set(errorText(e)); }
  }

  authorize() { return this.act(() => this.api.control('publish_authorized', '1', 'publishing center', this.confirmText()), 'Authorized.'); }
  deauthorize() { return this.act(() => this.api.control('publish_authorized', '0', 'publishing center'), 'Authorization withdrawn.'); }
  plan() { return this.act(() => this.api.planPublications(this.jobId().trim()), 'Planned.'); }
  run(p: Publication) { return this.act(() => this.api.runPublication(p.id), 'Queued (see the Video factory).'); }
  record(p: Publication) {
    return this.act(async () => { await this.api.recordPublication(p.id, this.url().trim()); this.url.set(''); this.recording.set(''); }, 'Recorded.');
  }
  notUploaded(p: Publication) {
    if (!confirm('You checked the platform and the video is NOT there?')) return;
    return this.act(() => this.api.resolvePublication(p.id, false), 'Marked as not uploaded.');
  }
  reschedule(p: Publication, local: string) {
    if (!local) return;
    return this.act(() => this.api.reschedule(p.id, new Date(local).toISOString()), 'Rescheduled.');
  }
}
