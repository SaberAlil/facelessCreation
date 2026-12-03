import { Component, effect, inject, input, output, signal } from '@angular/core';
import { Api, AssetsView, SceneAsset, Script, Step, Task, errorText } from '../../api';

@Component({
  selector: 'app-pictures-step',
  template: `
    @if (error()) { <div class="banner error">{{ error() }}</div> }
    @if (!v()) {
      <div class="card"><p class="muted">{{ step().status === 'todo' ? 'Pictures are chosen after you approve the script.'
        : 'Finding a picture for each scene…' }}</p></div>
    } @else {
      <p class="muted">One picture or clip per scene, shown for as long as that part is spoken. Named things
        (IKEA, Black Friday) come from your Wikipedia sources and Wikimedia Commons; everyday scenes from Pexels
        stock videos. If one does not fit, type what it should show in 🔍, or press ↻ or ⬆.</p>
      @if (photosPossible()) {
        <label class="card row photos"><input type="checkbox" [checked]="photos()" [disabled]="busy()" (change)="togglePhotos($any($event.target))">
          <span><b>Real photos</b> <span class="small muted">Adds free-licence photos of the people and places the narration names, and of the subject.
            Click a photo to circle something in it. Check each one: names can be ambiguous.</span></span></label>
      }
      <div class="row repick">
        <button (click)="repickAll()" [disabled]="busy()"
                title="Find every picture again with the current sources. Pictures you chose yourself are kept.">⟳ Re-pick all pictures</button>
        <span class="small muted">Keeps the ones you chose yourself (uploads, 🔍, ↻).</span>
      </div>
      <div class="grid" [class.wide]="wide()">
        @for (a of v()!.manifest.scenes; track a.scene_id; let i = $index) {
          <div class="card pic" [class.missing]="a.kind === 'missing'">
            @if (a.kind === 'missing') {
              <div class="img empty">No picture yet</div>
            } @else if (a.kind === 'video') {
              <video class="img" [src]="api.fileUrl(jobId(), 'scene-' + a.scene_id, a.library_id ?? '' + version())"
                     muted loop autoplay playsinline></video>
            } @else if (isPhoto(a)) {
              <div class="photo" (click)="circle(a, $event)" title="Click to circle this spot">
                <img [src]="api.fileUrl(jobId(), 'scene-' + a.scene_id, a.library_id ?? '' + version())" [alt]="label(a) || 'Photo'" />
                @if (spot(a); as s) { <span class="ring" [style.left.%]="s[0] * 100" [style.top.%]="s[1] * 100"></span> }
              </div>
              <form class="row search" (submit)="edit(a, lab.value, spot(a)); $event.preventDefault()">
                <input #lab [value]="label(a)" maxlength="80" placeholder="Label shown on the photo" aria-label="Photo label" [disabled]="busy()" />
                <button type="submit" [disabled]="busy()" title="Save the label">✓</button>
              </form>
              <div class="row actions">
                @if (spot(a)) { <button (click)="edit(a, label(a), null)" [disabled]="busy()">No circle</button> }
                <button (click)="removePhoto(a)" [disabled]="busy()" title="Use an animated scene instead">✕ No photo here</button>
              </div>
            } @else {
              <img class="img" [src]="api.fileUrl(jobId(), 'scene-' + a.scene_id, a.library_id ?? '' + version())" alt="Scene {{ i + 1 }}" />
            }
            <div class="small"><b>Scene {{ i + 1 }}</b> · {{ sourceName(a) }}</div>
            @if (v()!.people?.[a.scene_id]; as why) {
              <div class="small warn">⚠ A person is in the foreground ({{ why }}). Replace it unless you have their consent.</div>
            }
            @if (v()!.low_res?.[a.scene_id]; as size) {
              <div class="small warn">⚠ Small picture ({{ size }}): it will look blurry. Try another photo or upload a bigger one.</div>
            }
            <div class="small muted text">{{ sceneText(a.scene_id) }}</div>
            @if (a.kind !== 'missing') {
              <div class="small muted credit">
                @if (a.source_url) { <a [href]="a.source_url" target="_blank" rel="noopener noreferrer">{{ a.creator || 'source' }}</a> · }
                {{ a.license }}</div>
            }
            <form class="row search" (submit)="search(a, q.value); $event.preventDefault()">
              <input #q placeholder="Show instead… e.g. receipt printer" maxlength="80" [disabled]="busy()" />
              <button type="submit" [disabled]="busy()" title="Find a stock clip or photo for these words">🔍</button>
            </form>
            <div class="row actions">
              <button (click)="act(a, 'photo')" [disabled]="busy()" title="Find another real photo or stock clip">↻ Another</button>
              @if (!photos()) {
                <button (click)="act(a, 'ai')" [disabled]="busy()" title="Generate an AI image for this scene">✦ AI image</button>
              }
              <label class="button" title="Use your own photo or clip">⬆ Upload
                <input type="file" accept="image/jpeg,image/png,image/webp,video/mp4" hidden (change)="upload(a, $event)" /></label>
            </div>
          </div>
        }
      </div>
      <div class="card approve">
        @if (v()!.approved) { <span class="chip ok">{{ oneClick() ? '✓ Used in the video' : '✓ Approved' }}</span> }
        @else if (oneClick()) {
          <button class="primary big" (click)="remake()" [disabled]="busy() || v()!.problems.length > 0">▶ Make the video with these pictures</button>
          <span class="small muted">{{ v()!.problems.length ? missingText() : 'Only the video is made again; you confirm the result.' }}</span>
        }
        @else {
          <button class="primary big" (click)="approve()" [disabled]="busy() || v()!.problems.length > 0">✓ Approve the pictures</button>
          <span class="small muted">{{ v()!.problems.length ? missingText() :
            'You confirm the pictures fit the story and may be used (licences shown under each one). The video is made next.' }}</span>
        }
      </div>
    }
  `,
  styles: `
    .grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: .9rem; }
    .pic { padding: .7rem; margin: 0; display: flex; flex-direction: column; gap: .35rem; }
    .pic.missing { border-color: var(--bad); }
    .img { width: 100%; aspect-ratio: 9 / 16; object-fit: cover; border-radius: 8px; background: var(--bg); }
    .grid.wide { grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); }
    .grid.wide .img { aspect-ratio: 16 / 9; }
    .photo { position: relative; cursor: crosshair; line-height: 0; }
    .photo img { width: 100%; height: auto; border-radius: 8px; }
    .ring { position: absolute; width: 14%; aspect-ratio: 1; border: 3px solid var(--brand-yellow); border-radius: 50%;
            transform: translate(-50%, -50%); box-shadow: 0 0 6px rgba(0,0,0,.6); pointer-events: none; }
    .photos { cursor: pointer; align-items: flex-start; }
    .empty { display: grid; place-items: center; color: var(--muted); }
    .text { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
    .credit { word-break: break-word; }
    .actions { gap: .35rem; margin-top: auto; }
    .search { gap: .3rem; flex-wrap: nowrap; }
    .repick { gap: .6rem; align-items: center; margin-bottom: .8rem; }
    .search input { flex: 1; min-width: 0; padding: .3rem .45rem; font-size: .82rem; }
    .search button { padding: .3rem .5rem; }
    .actions button, .actions .button { padding: .35rem .55rem; font-size: .82rem; }
    .approve { display: flex; gap: 1rem; align-items: center; flex-wrap: wrap; margin-top: 1rem; }
  `,
})
export class PicturesStep {
  api = inject(Api);
  jobId = input.required<string>();
  version = input(0);
  busy = input(false);
  oneClick = input(false);
  wide = input(false); // long video: 16:9 pictures
  photosPossible = input(false); // animated video
  photos = input(false); // real photos switched on
  step = input.required<Step>();
  task = output<Task | null>();
  changed = output<void>();
  v = signal<AssetsView | null>(null);
  script = signal<Script | null>(null);
  error = signal('');

  constructor() { effect(() => { this.version(); this.load(); }); }

  async load() {
    try {
      this.v.set(await this.api.assets(this.jobId()));
      if (!this.script()) this.script.set((await this.api.script(this.jobId())).script);
      this.error.set('');
    } catch (e) {
      this.v.set(null);
      const m = errorText(e);
      if (!m.includes('no assets') && !m.includes('no pictures')) this.error.set(m);
    }
  }

  sceneText(id: string) { return this.script()?.scenes.find((s) => s.id === id)?.narration ?? ''; }

  isPhoto(a: SceneAsset) { return a.kind === 'image' && a.graphic?.type === 'ImageReveal'; }
  label(a: SceneAsset) { return String(a.graphic?.props['caption'] ?? ''); }
  spot(a: SceneAsset) { return (a.graphic?.props['highlight'] as [number, number] | null | undefined) ?? null; }

  circle(a: SceneAsset, ev: MouseEvent) {
    if (this.busy()) return;
    const r = (ev.currentTarget as HTMLElement).getBoundingClientRect();
    const at = (v: number) => Math.round(Math.min(1, Math.max(0, v)) * 1000) / 1000;
    this.edit(a, this.label(a), [at((ev.clientX - r.left) / r.width), at((ev.clientY - r.top) / r.height)]);
  }

  async edit(a: SceneAsset, label: string, highlight: [number, number] | null) {
    try { this.v.set(await this.api.photoEdit(this.jobId(), a.scene_id, { action: 'edit', label, highlight })); this.changed.emit(); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async removePhoto(a: SceneAsset) {
    try { this.v.set(await this.api.photoEdit(this.jobId(), a.scene_id, { action: 'remove' })); this.changed.emit(); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async togglePhotos(box: HTMLInputElement) {
    const on = box.checked;
    const note = this.v()?.approved ? ' The pictures (and the video, if made) need your approval again.' : '';
    if (!confirm((on ? 'Look for real photos for this video?' : 'Remove the real photos from this video?') + note)) {
      box.checked = !on;
      return;
    }
    try {
      await this.api.setOptions(this.jobId(), { photos: on });
      this.task.emit(await this.api.repickPictures(this.jobId()));
      this.changed.emit();
    } catch (e) { box.checked = !on; this.error.set(errorText(e)); }
  }

  sourceName(a: SceneAsset) {
    if (a.provider.startsWith('scene:')) return 'Animation';
    return a.kind === 'missing' ? 'missing' : ({ commons: 'Real photo', openverse: 'Real photo', comfyui: 'AI image', upload: 'Your upload',
      local: 'Your library', pexels: a.kind === 'video' ? 'Stock video (Pexels)' : 'Stock photo (Pexels)',
      procedural: 'Graphic' } as Record<string, string>)[a.provider] ?? a.provider;
  }

  missingText() {
    const n = this.v()!.manifest.scenes.filter((a) => a.kind === 'missing').length;
    return n ? `${n} scene(s) still need a picture: try another photo, an AI image or upload one.`
      : this.v()!.problems.join('; ');
  }

  async act(a: SceneAsset, action: 'photo' | 'ai') {
    try { this.task.emit(await this.api.picture(this.jobId(), a.scene_id, action)); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async repickAll() {
    const note = this.v()?.approved ? ' This withdraws the approval of the pictures (and of the video, if made).' : '';
    if (!confirm('Pick every picture again? Pictures you chose yourself are kept.' + note)) return;
    try { this.task.emit(await this.api.repickPictures(this.jobId())); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async search(a: SceneAsset, words: string) {
    if (!words.trim()) return;
    try { this.task.emit(await this.api.picture(this.jobId(), a.scene_id, 'search', words.trim())); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async upload(a: SceneAsset, ev: Event) {
    const f = (ev.target as HTMLInputElement).files?.[0];
    if (!f) return;
    try { this.v.set(await this.api.upload(this.jobId(), a.scene_id, f)); this.changed.emit(); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async remake() {
    try { this.task.emit(await this.api.run(this.jobId(), 'resume')); }
    catch (e) { this.error.set(errorText(e)); }
  }

  async approve() {
    try { const r = await this.api.approveAssets(this.jobId(), {}); this.task.emit(r.task); }
    catch (e) { this.error.set(errorText(e)); }
  }
}
