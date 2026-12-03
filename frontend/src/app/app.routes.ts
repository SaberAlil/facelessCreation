import { Routes } from '@angular/router';
import { HomePage } from './pages/home';
import { CalendarPage } from './pages/calendar';
import { VideosPage } from './pages/videos';
import { JobPage } from './pages/job';
import { SettingsPage } from './pages/settings';
import { StudioDashboard } from './pages/studio/dashboard';
import { TopicsPage } from './pages/studio/topics';
import { FactoryPage } from './pages/studio/factory';
import { QualityPage } from './pages/studio/quality';
import { QualityListPage } from './pages/studio/quality-list';
import { PublishingPage } from './pages/studio/publishing';
import { InsightsPage } from './pages/studio/insights';
import { SystemPage } from './pages/studio/system';

export const routes: Routes = [
  { path: '', component: HomePage, title: '5WKnow Studio' },
  { path: 'studio', component: StudioDashboard, title: 'Studio · 5WKnow Studio' },
  { path: 'calendar', component: CalendarPage, title: 'Calendar · 5WKnow Studio' },
  { path: 'topics', component: TopicsPage, title: 'Topics · 5WKnow Studio' },
  { path: 'videos', component: VideosPage, title: 'Videos · 5WKnow Studio' },
  { path: 'videos/:id', component: JobPage, title: 'Video · 5WKnow Studio' },
  { path: 'quality', component: QualityListPage, title: 'Quality · 5WKnow Studio' },
  { path: 'quality/:id', component: QualityPage, title: 'Quality · 5WKnow Studio' },
  { path: 'jobs/:id', redirectTo: 'videos/:id' },
  { path: 'factory', component: FactoryPage, title: 'Video factory · 5WKnow Studio' },
  { path: 'publishing', component: PublishingPage, title: 'Publishing · 5WKnow Studio' },
  { path: 'insights', component: InsightsPage, title: 'Insights · 5WKnow Studio' },
  { path: 'system', component: SystemPage, title: 'System · 5WKnow Studio' },
  { path: 'settings', component: SettingsPage, title: 'Settings · 5WKnow Studio' },
  { path: '**', redirectTo: '' },
];
