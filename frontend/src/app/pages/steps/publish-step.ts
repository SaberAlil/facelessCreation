import { Component, effect, inject, input, signal } from '@angular/core';
import { Api, JobDetail, errorText } from '../../api';

@Component({
  selector: 'app-publish-step',
  template: `
    @if (error()) { <div class="banner error">{{ error() }}</div> }
    @if (job().job.state !== 'EXPORTED' || !files().length) {
      <div class="card"><p class="muted">The files to publish appear here after you approve the video.</p></div>
    } @else {
      <div class="banner ok">Ready to publish. Upload the video yourself on each platform and paste the text below.</div>
      @if (labelList().length) {
        <div class="card">
          <h3>AI label — set it when you upload</h3>
          @for (l of labelList(); track l.platform) {
            <div class="line">
              <b>{{ l.platform }}:</b>
              <span [class.warn]="l.label === 'required'" [class.ok]="l.label === 'not needed'"> {{ l.label }}</span>
              <div class="small muted">{{ l.why.join('; ') }}</div>
              @if (l.label !== 'not needed') { <div class="small">{{ l.how }}</div> }
            </div>
          }
          <p class="small muted">Never post realistic AI images of real people or events as if they were real.</p>
        </div>
      }
      <div class="card">
        <h3>Files</h3>
        @for (f of files(); track f.name) {
          <div class="row spread line">
            <span>{{ nice(f.name) }} <span class="small muted">{{ (f.bytes / 1e6).toFixed(1) }} MB</span></span>
            <a class="button" [href]="api.exportUrl(job().job.id, f.name)" download>⬇ Download</a>
          </div>
        }
        <p class="small muted">Also saved in <code>{{ folder() }}</code></p>
      </div>
      @for (p of platforms(); track p.key) {
        @if (texts()[p.key]; as t) {
          <div class="card">
            <div class="row spread"><h3>{{ p.name }}</h3>
              <button (click)="copy(p.key, t)">{{ copied() === p.key ? '✓ Copied' : 'Copy text' }}</button></div>
            <pre>{{ t }}</pre>
          </div>
        }
      }
    }
  `,
  styles: `
    .line { padding: .45rem 0; border-bottom: 1px solid var(--line); }
    pre { white-space: pre-wrap; font: inherit; font-size: .9rem; background: var(--bg); padding: .8rem;
          border-radius: 8px; max-height: 18rem; overflow: auto; }
  `,
})
export class PublishStep {
  api = inject(Api);
  job = input.required<JobDetail>();
  version = input(0);
  files = signal<{ name: string; bytes: number }[]>([]);
  texts = signal<Record<string, string>>({});
  labelList = signal<{ platform: string; label: string; why: string[]; how: string }[]>([]);
  folder = signal('');
  copied = signal('');
  error = signal('');
  long = () => this.job().options.shape === 'long'; // horizontal video: YouTube only
  platforms = () => this.long()
    ? [{ key: 'youtube-title', name: 'YouTube title' }, { key: 'youtube', name: 'YouTube description (long video)' },
       { key: 'UPLOAD-CHECKLIST', name: 'Before you upload (do not paste)' }]
    : [{ key: 'youtube-title', name: 'YouTube Shorts title' }, { key: 'youtube', name: 'YouTube Shorts description' },
       { key: 'tiktok', name: 'TikTok caption' }, { key: 'instagram', name: 'Instagram Reels caption' },
       { key: 'UPLOAD-CHECKLIST', name: 'Before you upload (do not paste)' }];

  constructor() { effect(() => { this.version(); this.load(); }); }

  nice(name: string) {
    if (name.endsWith('.mp4')) return 'Video (MP4)';
    if (name.endsWith('-cover.png')) return 'Cover image';
    if (name.endsWith('-thumbnail.jpg')) return 'Thumbnail · chosen (3840×2160 JPG)';
    if (name.endsWith('-thumbnail-vertical.jpg')) return 'Thumbnail · vertical (2160×3840 JPG)';
    const alt = name.match(/-thumb-(\d)-([hv])\.jpg$/);
    if (alt) return `Thumbnail · alternative ${alt[1]} (${alt[2] === 'h' ? 'horizontal' : 'vertical'})`;
    if (name.endsWith('.srt')) return `Subtitles (${name.split('.').slice(-2, -1)[0]})`;
    return name;
  }

  async load() {
    if (this.job().job.state !== 'EXPORTED') return;
    try {
      const r = await this.api.exportFiles(this.job().job.id);
      this.files.set(r.files.filter((f) => !f.name.endsWith('.json') && !f.name.endsWith('.txt')));
      this.texts.set(r.texts); this.folder.set(r.folder);
      const names: Record<string, string> = { youtube: 'YouTube', tiktok: 'TikTok', instagram: 'Instagram' };
      this.labelList.set(Object.entries(r.ai_labels ?? {}).filter(([k]) => !this.long() || k === 'youtube')
        .map(([k, v]) => ({ platform: names[k] ?? k, ...v })));
    } catch (e) { this.error.set(errorText(e)); }
  }

  async copy(key: string, text: string) {
    try { await navigator.clipboard.writeText(text); this.copied.set(key); setTimeout(() => this.copied.set(''), 2000); }
    catch { this.error.set('Copy failed: select the text and copy it manually.'); }
  }
}
