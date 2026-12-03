import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { Api, ConfirmView, JobDetail, Task, errorText } from '../../api';

/** The one decision per video: watch it, then confirm. Everything can still be changed. */
@Component({
  selector: 'app-confirm-step',
  imports: [FormsModule, RouterLink],
  template: `
    @if (error()) { <div class="banner error">{{ error() }}</div> }
    @if (v(); as v) {
      @if (job().files['final.mp4']) {
        <div class="layout" [class.wide]="wide()">
          <video controls preload="metadata" [src]="api.fileUrl(job().job.id, 'final.mp4', '' + version())"></video>
          <div>
            @if (v.answer) {
              <div class="card answer">
                <div class="small muted">{{ v.question }}</div>
                <b>The answer given:</b> {{ v.answer }}
              </div>
            }
            <div class="card">
              <div class="small muted">Title on YouTube, first line on TikTok</div>
              <h3 class="picked">{{ v.titles.selected }}</h3>
              <details>
                <summary class="small">Choose another title</summary>
                @for (t of usable(); track t.title) {
                  <button class="option" [class.on]="t.title === v.titles.selected" (click)="pickTitle(t.title)"
                          [disabled]="busy()">{{ t.title }}</button>
                }
                <form class="row" (ngSubmit)="pickTitle(own())">
                  <input [ngModel]="own()" (ngModelChange)="own.set($event)" name="own" maxlength="100" placeholder="Or write your own" />
                  <button type="submit" [disabled]="busy() || own().trim().length < 10">Use it</button>
                </form>
                <button class="link small" (click)="run('titles')" [disabled]="busy()">New suggestions</button>
              </details>
            </div>
            @if (thumbs().length) {
              <div class="card">
                <div class="small muted">Thumbnail</div>
                <div class="thumbs">
                  @for (t of thumbs(); track t) {
                    <button class="thumb" [class.on]="t === chosenThumb()" (click)="pickThumb(t)" [disabled]="busy()">
                      <img [src]="api.thumbnailUrl(job().job.id, t, '' + version())" alt="" /></button>
                  }
                </div>
                <button class="link small" (click)="run('thumbnails')" [disabled]="busy()">Make new thumbnails</button>
              </div>
            }
          </div>
        </div>

        @for (w of v.warnings; track w) { <div class="banner warn small">{{ w }}</div> }
        @if (v.blocking.length) {
          <div class="banner error"><b>This needs you first:</b>
            @for (i of v.blocking; track i.check) { <div>• {{ i.check }}{{ i.detail ? ' — ' + i.detail : '' }}</div> }
            <div class="row" style="margin-top:.6rem">
              <button class="primary" (click)="run('resume')" [disabled]="busy()">↻ Make the video again</button>
              <a class="button" [routerLink]="['/quality', job().job.id]">🔎 Quality &amp; evidence</a>
            </div></div>
        }
        <div class="card approve">
          @if (v.approved) {
            <span class="chip ok">✓ Confirmed</span>
            <span class="small muted">The files to publish are in the Publish step. Nothing was uploaded.</span>
          } @else {
            <button class="primary big" (click)="confirm()" [disabled]="busy() || !v.ready">✓ Confirm the video</button>
            <span class="small muted">
              @if (v.doubtful) {
                Confirming accepts the script, the pictures and {{ v.doubtful }} of {{ v.claims.length }} facts that two
                independent sources did not confirm (listed below).
              } @else { Confirming accepts the script, the facts and the pictures, and prepares the files. }
            </span>
          }
        </div>

        @if (v.claims.length) {
          <details class="card" [open]="!v.approved && v.doubtful > 0">
            <summary><b>Facts in this video</b> · {{ v.claims.length - v.doubtful }} confirmed by two sources, {{ v.doubtful }} not</summary>
            <p class="small muted">The check compares words and numbers with the sources. "Not confirmed" can be a true
              fact in other words: open the source to be sure.</p>
            @for (c of v.claims; track c.id) {
              <div class="claim">
                <span class="chip {{ cls(c.status) }}">{{ label(c.status) }}</span>
                <div>{{ c.text }}
                  <div class="small">
                    @for (s of c.sources; track s.url + s.title) {
                      @if (s.url) { <a [href]="s.url" target="_blank" rel="noopener noreferrer">{{ s.title }}</a> }
                      @else { {{ s.title }} }
                    } @empty { <span class="warn">no source</span> }
                  </div></div>
              </div>
            }
          </details>
        }

        <div class="card">
          <b>Change something</b>
          <div class="row" style="margin-top:.5rem">
            <button (click)="goto.emit('script')">✎ Script</button>
            <button (click)="goto.emit('pictures')">🖼 Pictures</button>
            <button (click)="goto.emit('subtitles')">💬 Subtitles</button>
            <span class="small muted">Voice, look, sounds and language are at the top of this page. Only what depends on your
              change is made again.</span>
          </div>
        </div>
      } @else {
        <div class="card">
          @if (busy()) { <p>The video is being made. You can leave this page.</p> }
          @else {
            <h3>The video is not made yet</h3>
            <p class="muted">Script, pictures, voice, subtitles and video are made by themselves. You only confirm the result.</p>
            <button class="primary big" (click)="run('resume')">▶ Make the video</button>
          }
        </div>
      }
    }
  `,
  styles: `
    .layout { display: grid; grid-template-columns: minmax(240px, 340px) 1fr; gap: 1.2rem; align-items: start; }
    @media (max-width: 760px) { .layout { grid-template-columns: 1fr; } }
    video { width: 100%; aspect-ratio: 9 / 16; background: #000; border-radius: 12px; }
    .layout.wide { grid-template-columns: 1fr; }
    .layout.wide video { aspect-ratio: 16 / 9; max-width: 960px; }
    .picked { margin: .2rem 0 .5rem; }
    .option { display: block; width: 100%; text-align: left; margin: .3rem 0; }
    .option.on, .thumb.on { border-color: var(--accent); box-shadow: 0 0 0 2px var(--accent-soft); }
    .thumbs { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: .5rem; margin: .4rem 0; }
    .thumb { padding: .2rem; } .thumb img { width: 100%; border-radius: 6px; display: block; }
    .approve { display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; margin-top: 1rem; }
    .claim { display: flex; gap: .7rem; align-items: flex-start; padding: .5rem 0; border-bottom: 1px solid var(--line); }
    .claim a { margin-right: .6rem; }
    summary { cursor: pointer; }
    form.row { margin-top: .5rem; } form.row input { flex: 1; }
  `,
})
export class ConfirmStep {
  api = inject(Api);
  job = input.required<JobDetail>();
  version = input(0);
  busy = input(false);
  task = output<Task | null>();
  changed = output<void>();
  goto = output<string>();
  v = signal<ConfirmView | null>(null);
  error = signal('');
  own = signal('');

  wide = computed(() => this.job().options.shape === 'long');
  usable = computed(() => (this.v()?.titles.candidates ?? []).filter((t) => !t.problems.length));
  /** Short: the vertical thumbnails; long video: the horizontal ones. */
  thumbs = computed(() => (this.v()?.thumbnails ?? []).filter((f) => f.endsWith(this.wide() ? '-h.jpg' : '-v.jpg')));
  chosenThumb = computed(() => { const t = this.v()?.thumbnail; return this.wide() ? t?.h : t?.v; });

  constructor() { effect(() => { this.version(); this.job(); this.load(); }); }

  label(s: string) {
    return ({ verified: 'two sources', primary: 'primary source', single_source: 'one source', unsupported: 'not confirmed',
              conflicting: 'contradicted' } as Record<string, string>)[s] ?? 'not checked';
  }
  cls(s: string) { return s === 'verified' || s === 'primary' ? 'ok' : s === 'conflicting' ? 'bad' : 'review'; }

  private lastLoad = '';
  async load() {
    const id = this.job().job.id;
    const key = `${id}:${this.version()}`;
    if (key === this.lastLoad) return;
    this.lastLoad = key;
    try { this.v.set(await this.api.confirmView(id)); this.error.set(''); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async pickTitle(title: string) {
    try { this.v.set(await this.api.chooseTitle(this.job().job.id, title.trim())); this.own.set(''); this.error.set(''); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async pickThumb(file: string) {
    try { this.v.set(await this.api.chooseThumbnail(this.job().job.id, file)); this.error.set(''); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async run(stage: string) {
    try { this.task.emit(await this.api.run(this.job().job.id, stage)); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async confirm() {
    try { const r = await this.api.confirm(this.job().job.id); this.task.emit(r.task); }
    catch (e) { this.error.set(errorText(e)); }
  }
}
