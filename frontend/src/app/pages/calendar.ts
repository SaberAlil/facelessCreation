import { Component, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { Api, TopicRow, errorText } from '../api';
import { stateLabel } from './labels';

interface Day { date: string; rows: TopicRow[] }

/** The 5WKnow plan (topics.json): five questions a day, one WHO/WHAT/WHERE/WHEN/WHY. */
@Component({
  selector: 'app-calendar',
  imports: [RouterLink, FormsModule],
  template: `
    <div class="row spread">
      <div><h1>Calendar</h1>
        <p class="muted">Five questions a day. Each one becomes a Short (9:16, 60–90 s) and a long video
          (16:9, 6–10 min) from the same research.</p></div>
      <input [ngModel]="query()" (ngModelChange)="query.set($event)" placeholder="Search this month…" />
    </div>
    @if (error()) { <div class="banner error">{{ error() }}</div> }

    <div class="row month">
      <button (click)="go(-1)" [disabled]="idx() <= 0">←</button>
      <h2>{{ monthLabel() }}</h2>
      <button (click)="go(1)" [disabled]="idx() >= months().length - 1">→</button>
    </div>

    @for (d of days(); track d.date) {
      <div class="card list">
        <div class="day">{{ weekday(d.date) }} {{ d.date.slice(8) }}</div>
        @for (r of d.rows; track r.topic_id) {
          <div class="line">
            <span class="chip w w-{{ r.category.toLowerCase() }}">{{ r.category }}</span>
            <div class="topic">{{ r.question }}
              <div class="small muted">{{ r.domain }} · {{ research(r) }}</div></div>
            <div class="act">
              @if (r.jobs.short || r.jobs.long) {
                @if (r.jobs.short; as j) { <a class="button" [routerLink]="['/videos', j.id]">Short <span class="small">· {{ label(j.state) }}</span></a> }
                @if (r.jobs.long; as j) { <a class="button" [routerLink]="['/videos', j.id]">Long <span class="small">· {{ label(j.state) }}</span></a> }
              } @else {
                <button class="primary" (click)="make(r)" [disabled]="busy()"
                        title="Research once, then write the Short and the long script (about 10 minutes)">▶ Make videos</button>
              }
            </div>
          </div>
        }
      </div>
    } @empty { <p class="muted">{{ months().length ? 'No questions match.' : 'No plan imported yet: run faceless topics import' }}</p> }
  `,
  styles: `
    .month { align-items: center; gap: 1rem; margin: .5rem 0 1rem; }
    .month h2 { margin: 0; min-width: 12rem; text-align: center; }
    .list { padding: .4rem 1rem; }
    .day { font-weight: 700; padding: .5rem 0 .2rem; }
    .line { display: grid; grid-template-columns: 4.6rem 1fr auto; gap: .9rem; align-items: center;
            padding: .55rem 0; border-top: 1px solid var(--line); }
    .act { display: flex; gap: .4rem; align-items: center; }
    .act .button { padding: .35rem .6rem; font-size: .85rem; }
    .chip.w { font-size: .68rem; font-weight: 700; text-align: center; }
    .w-who { background: #ffe1ea; color: #9b1c45; } .w-what { background: #fff2c2; color: #7a5600; }
    .w-where { background: #d6f5ee; color: #0d6b58; } .w-when { background: #e3ddff; color: #3b1fd1; }
    .w-why { background: #dde9ff; color: #1d4ea8; }
    @media (max-width: 640px) { .line { grid-template-columns: 4.2rem 1fr; } .act { grid-column: 2; } }
  `,
})
export class CalendarPage {
  private api = inject(Api);
  private router = inject(Router);
  rows = signal<TopicRow[]>([]);
  months = signal<string[]>([]);
  month = signal<string | null>(null);
  query = signal('');
  busy = signal(false);
  error = signal('');

  idx = computed(() => this.months().indexOf(this.month() ?? ''));
  monthLabel = computed(() => {
    const m = this.month();
    return m ? new Date(m + '-01T00:00:00').toLocaleDateString(undefined, { month: 'long', year: 'numeric' }) : '';
  });
  days = computed<Day[]>(() => {
    const q = this.query().trim().toLowerCase();
    const out = new Map<string, Day>();
    for (const r of this.rows()) {
      if (q && !`${r.question} ${r.domain} ${r.subject}`.toLowerCase().includes(q)) continue;
      if (!out.has(r.date)) out.set(r.date, { date: r.date, rows: [] });
      out.get(r.date)!.rows.push(r);
    }
    return [...out.values()];
  });

  constructor() { this.load(); }

  async load(month?: string) {
    try {
      const r = await this.api.topics(month);
      this.rows.set(r.rows); this.months.set(r.months); this.month.set(r.month); this.error.set('');
    } catch (e) { this.error.set(errorText(e)); }
  }

  go(step: number) {
    const m = this.months()[this.idx() + step];
    if (m) { this.query.set(''); this.load(m); }
  }

  label(state: string) { return stateLabel(state as never).text; }

  research(r: TopicRow) {
    return r.research_status === 'verified' ? 'sources verified'
      : r.research_status === 'insufficient' ? 'needs more sources' : 'not researched yet';
  }

  weekday(d: string) {
    return new Date(d + 'T00:00:00').toLocaleDateString(undefined, { weekday: 'short' });
  }

  async make(r: TopicRow) {
    this.busy.set(true);
    try {
      const t = await this.api.makeTopic(r.topic_id);
      await this.router.navigate(['/videos', t.job_id]);
    } catch (e) { this.error.set(errorText(e)); }
    finally { this.busy.set(false); }
  }
}
