import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { errorText } from '../../api';
import { StudioApi, TopicRow, chipClass } from '../../studio-api';

/** Topics: search the plan, see revisions and duplicates, and reword a question (same
 *  validation as the import; the old Short/long pair is kept in history). */
@Component({
  selector: 'app-topics',
  imports: [FormsModule],
  template: `
    <h1>Topics</h1>
    <form class="row" (ngSubmit)="search(0)">
      <input [(ngModel)]="text" name="text" placeholder="Search questions, subjects, domains" aria-label="Search" size="34">
      <select [(ngModel)]="category" name="category" aria-label="Category">
        <option value="">All W</option>
        @for (c of cats; track c) { <option [value]="c">{{ c }}</option> }</select>
      <select [(ngModel)]="status" name="status" aria-label="Status">
        <option value="">Any status</option>
        @for (s of statuses; track s) { <option [value]="s">{{ s }}</option> }</select>
      <button type="submit">Search</button>
    </form>
    @if (error()) { <div class="banner error" role="alert">{{ error() }}</div> }
    <p class="muted small">{{ total() }} topic(s)</p>
    @for (t of items(); track t.topic_id) {
      <div class="card">
        <div class="row spread">
          <div><b>{{ t.date }} · {{ t.category }}</b> <span class="small muted">{{ t.domain }} · {{ t.subject }}</span></div>
          <div class="row"><span [class]="'chip ' + chip(t.status)">{{ t.status }}</span>
            <span [class]="'chip ' + chip(t.research_status)">{{ t.research_status }}</span></div>
        </div>
        <p>{{ t.question }}</p>
        @if (t.original_question !== t.question) { <p class="small muted">Original: {{ t.original_question }}</p> }
        @if (editing() === t.topic_id) {
          <div class="edit">
            <input [(ngModel)]="newQuestion" aria-label="New question" size="70">
            <input [(ngModel)]="reason" placeholder="Reason for the change" aria-label="Reason" size="40">
            <div class="row"><button class="primary" (click)="save(t)" [disabled]="!newQuestion().trim() || reason().length < 3">Save</button>
              <button (click)="editing.set('')">Cancel</button></div>
            <p class="small muted">Changing the question moves its current videos to history and starts new research.</p>
          </div>
        } @else {
          <div class="row"><button class="link" (click)="edit(t)">Reword</button>
            <button class="link" (click)="dups(t)">Check duplicates</button>
            <button class="link" (click)="score(t)">Score</button></div>
        }
        @if (dupFor() === t.topic_id) {
          @for (d of dupList(); track d.id) { <div class="small warn">{{ (d.similarity * 100).toFixed(0) }}% {{ d.kind }} {{ d.id }}: {{ d.question }}</div> }
          @empty { <div class="small ok">No duplicates or near-duplicates.</div> }
        }
        @if (scoreFor() === t.topic_id && scoreData(); as s) {
          <div class="small"><b>Score {{ s.score ?? '—' }}</b> · {{ s.eligible ? 'eligible' : 'not eligible (evidence)' }}
            @for (k of keys(s.components); track k) {
              <div>{{ k }}: {{ s.components[k].value ?? 'unavailable' }} <span class="muted">({{ s.components[k].method }})</span></div>
            }</div>
        }
        @if (t.revisions.length) {
          <details><summary class="small">{{ t.revisions.length }} revision(s)</summary>
            @for (r of t.revisions; track r.ts + r.field) { <div class="small">{{ r.ts.slice(0, 16) }} {{ r.field }}: {{ r.old }} → {{ r.new }} ({{ r.reason }})</div> }
          </details>
        }
      </div>
    }
    <div class="row">
      <button (click)="search(offset() - 50)" [disabled]="offset() === 0">← Previous</button>
      <button (click)="search(offset() + 50)" [disabled]="offset() + 50 >= total()">Next →</button>
    </div>
  `,
  styles: `.edit { display: grid; gap: .5rem; } details summary { cursor: pointer; }`,
})
export class TopicsPage implements OnInit {
  private api = inject(StudioApi);
  cats = ['WHO', 'WHAT', 'WHERE', 'WHEN', 'WHY'];
  statuses = ['planned', 'researching', 'scripted', 'rendering', 'qa_passed', 'queued', 'publishing', 'published', 'failed', 'blocked'];
  text = signal(''); category = signal(''); status = signal(''); // zoneless: signals
  items = signal<TopicRow[]>([]);
  total = signal(0);
  offset = signal(0);
  editing = signal('');
  dupFor = signal('');
  dupList = signal<{ kind: string; id: string; question: string; similarity: number }[]>([]);
  newQuestion = signal(''); reason = signal('');
  scoreFor = signal('');
  scoreData = signal<{ score: number | null; eligible: boolean;
    components: Record<string, { value: number | null; method: string }> } | null>(null);
  keys = Object.keys;
  error = signal('');
  chip = chipClass;

  ngOnInit() { this.search(0); }

  async search(offset: number) {
    try {
      const r = await this.api.searchTopics(this.text(), this.category(), this.status(), Math.max(0, offset));
      this.items.set(r.items); this.total.set(r.total); this.offset.set(Math.max(0, offset)); this.error.set('');
    } catch (e) { this.error.set(errorText(e)); }
  }

  edit(t: TopicRow) { this.editing.set(t.topic_id); this.newQuestion.set(t.question); this.reason.set(''); }

  async save(t: TopicRow) {
    try {
      const r = await this.api.reviseTopic(t.topic_id, this.newQuestion(), this.reason());
      this.items.update((xs) => xs.map((x) => (x.topic_id === r.topic_id ? r : x)));
      this.editing.set(''); this.error.set('');
    } catch (e) { this.error.set(errorText(e)); }
  }

  async score(t: TopicRow) {
    try { this.scoreData.set(await this.api.score(t.topic_id)); this.scoreFor.set(t.topic_id); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async dups(t: TopicRow) {
    try { this.dupList.set(await this.api.duplicates(t.topic_id)); this.dupFor.set(t.topic_id); }
    catch (e) { this.error.set(errorText(e)); }
  }
}
