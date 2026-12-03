import { Component, signal } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

/** 5WKnow Studio shell: sidebar navigation (collapses to a top bar on phones) and a
 *  light/dark theme switch remembered in this browser. */
@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <div class="shell">
      <aside class="side" aria-label="Main navigation">
        <a class="brand" routerLink="/"><span class="logo">5W</span><span>5WKnow <b>Studio</b></span></a>
        <nav>
          @for (l of links; track l.path) {
            <a [routerLink]="l.path" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: l.path === '/' }">{{ l.label }}</a>
          }
        </nav>
        <button class="theme" (click)="toggleTheme()" [attr.aria-label]="'Switch to ' + (dark() ? 'light' : 'dark') + ' theme'">
          {{ dark() ? '☀ Light' : '☾ Dark' }}</button>
      </aside>
      <main><router-outlet /></main>
    </div>
  `,
  styles: `
    .shell { display: grid; grid-template-columns: 210px 1fr; min-height: 100vh; }
    .side { background: var(--panel); border-right: 1px solid var(--line); padding: 1rem .8rem;
            position: sticky; top: 0; height: 100vh; box-sizing: border-box; display: flex;
            flex-direction: column; gap: 1rem; }
    .brand { display: flex; align-items: center; gap: .55rem; color: var(--fg); text-decoration: none; font-weight: 700; }
    .logo { background: var(--brand-purple); color: var(--brand-yellow); font-weight: 900; border-radius: 8px;
            padding: .2rem .4rem; font-size: .9rem; }
    nav { display: flex; flex-direction: column; gap: .15rem; }
    nav a { color: var(--muted); text-decoration: none; padding: .45rem .6rem; border-radius: 8px; font-weight: 500; }
    nav a:hover { background: var(--bg); color: var(--fg); }
    nav a.active { background: var(--accent-soft); color: var(--fg); box-shadow: inset 3px 0 0 var(--accent); }
    nav a:focus-visible, .theme:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
    .theme { margin-top: auto; }
    main { padding: 1.5rem 1.25rem 4rem; max-width: 1150px; width: 100%; box-sizing: border-box; margin: 0 auto; }
    @media (max-width: 760px) {
      .shell { grid-template-columns: 1fr; }
      .side { position: static; height: auto; flex-direction: row; flex-wrap: wrap; align-items: center; padding: .6rem 1rem; }
      nav { flex-direction: row; flex-wrap: wrap; }
      .theme { margin: 0; }
      main { padding: 1rem 16px 3rem; }
    }
  `,
})
export class App {
  links = [
    { path: '/', label: 'Home' }, { path: '/studio', label: 'Studio' },
    { path: '/calendar', label: 'Calendar' }, { path: '/topics', label: 'Topics' },
    { path: '/videos', label: 'Videos' }, { path: '/quality', label: 'Quality' },
    { path: '/factory', label: 'Factory' },
    { path: '/publishing', label: 'Publishing' }, { path: '/insights', label: 'Insights' },
    { path: '/system', label: 'System' }, { path: '/settings', label: 'Settings' },
  ];
  dark = signal(false);

  constructor() {
    let saved: string | null = null;
    try { saved = localStorage.getItem('theme'); } catch { /* private mode */ }
    const prefersDark = typeof matchMedia !== 'undefined' && matchMedia('(prefers-color-scheme: dark)').matches;
    this.apply(saved ? saved === 'dark' : prefersDark);
  }

  toggleTheme() { this.apply(!this.dark()); }

  private apply(dark: boolean) {
    this.dark.set(dark);
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    try { localStorage.setItem('theme', dark ? 'dark' : 'light'); } catch { /* ignore */ }
  }
}
