import type {
  AIAdvice,
  AnalyticsData,
  ApplicationStage,
  CompanyRow,
  CustomSource,
  Facets,
  HealthSummary,
  Job,
  OllamaStatus,
  RecommendationsData,
  SchedulerStatus,
  ScrapeRun,
  TrackedApplication,
  UserProfile,
} from '../types';
import { staticApi } from './staticEngine';

const IS_STATIC = import.meta.env.VITE_STATIC_MODE === 'true';

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`${res.status}: ${body || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export interface JobQuery {
  q?: string;
  domain?: string;
  role_type?: string;
  category?: string;
  location?: string;
  batch?: string;
  degree?: string;
  source?: string;
  source_kind?: string;
  company_tag?: string;
  work_mode?: string;
  ghost_filter?: string;
  skill?: string;
  min_fit?: number;
  sort?: string;
  limit?: number;
  offset?: number;
}

const liveApi = {
  health: () => request<HealthSummary>('/api/health'),
  recommendations: () => request<{ data: RecommendationsData }>('/api/recommendations'),
  facets: () => request<Facets>('/api/facets'),
  customSources: () => request<{ data: CustomSource[] }>('/api/custom-sources'),
  addCustomSource: (payload: { name: string; url: string; tag: string; domain: 'IT' | 'Non-IT'; ats_hint: string }) =>
    request<{ data: CustomSource }>('/api/custom-sources', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  scrapeCustomSource: (id: number) =>
    request<{ data: { id: number; mode: string; fetched: number; new_jobs: number; updated_jobs: number; deduped_jobs: number } }>(
      `/api/custom-sources/${id}/scrape`,
      { method: 'POST' }
    ),
  deleteCustomSource: (id: number) =>
    request<{ data: { deleted: boolean } }>(`/api/custom-sources/${id}`, { method: 'DELETE' }),
  schedulerStatus: () => request<{ data: SchedulerStatus }>('/api/scheduler/status'),
  toggleScheduler: (enabled: boolean) =>
    request<{ data: SchedulerStatus }>('/api/scheduler/toggle', {
      method: 'POST',
      body: JSON.stringify({ enabled }),
    }),
  runSchedulerNow: () =>
    request<{ data: { started: boolean; reason?: string; scheduler?: SchedulerStatus } }>(
      '/api/scheduler/run-now',
      { method: 'POST' }
    ),
  analytics: () => request<AnalyticsData>('/api/analytics'),
  jobs: (query: JobQuery) => {
    const params = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '' && v !== 0) {
        params.set(k, String(v));
      }
    });
    return request<{ data: Job[]; meta: { total: number; limit: number; offset: number } }>(
      `/api/jobs?${params.toString()}`
    );
  },
  jobDetail: (id: string) =>
    request<{ data: Job }>(`/api/jobs/${encodeURIComponent(id)}`),
  reportGhost: (id: string, reason: string, reporterId = 'local-user') =>
    request<{ data: { job_id: string; ghost_signal: Job['ghost_signal'] } }>(
      `/api/jobs/${encodeURIComponent(id)}/report-ghost`,
      { method: 'POST', body: JSON.stringify({ reason, reporter_id: reporterId }) }
    ),
  profile: () => request<{ data: UserProfile }>('/api/profile'),
  updateProfile: (payload: Partial<UserProfile>) =>
    request<{ data: UserProfile }>('/api/profile', {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  parseResume: (text: string) =>
    request<{
      data: {
        detected_name?: string | null;
        detected_email?: string | null;
        detected_phone?: string | null;
        skills: string[];
        detected_batch: number | null;
        detected_degree: string | null;
        detected_locations?: string[];
        detected_role_types?: string[];
      };
    }>('/api/profile/parse-resume', { method: 'POST', body: JSON.stringify({ text }) }),
  uploadResume: async (file: File, useAi = true) => {
    const form = new FormData();
    form.append('file', file);
    form.append('use_ai', String(useAi));
    const res = await fetch('/api/profile/upload-resume', { method: 'POST', body: form });
    if (!res.ok) {
      let msg = res.statusText;
      try {
        const body = await res.json();
        msg = body.detail || msg;
      } catch {
        msg = (await res.text()) || msg;
      }
      throw new Error(msg);
    }
    return res.json() as Promise<{
      data: {
        filename: string;
        parser_mode: string;
        ai_model: string | null;
        extracted: {
          name: string | null;
          email: string | null;
          phone: string | null;
          degree: string | null;
          batch_year: number | null;
          skills_count: number;
          skills: string[];
          preferred_locations: string[];
          target_role_types: string[];
        };
        profile: UserProfile;
      };
    }>;
  },
  applications: () => request<{ data: TrackedApplication[] }>('/api/applications'),
  upsertApplication: (
    jobId: string,
    payload: { stage: ApplicationStage; applied_date?: string | null; follow_up_date?: string | null; notes?: string }
  ) =>
    request<{ data: { job_id: string; stage: ApplicationStage } }>(
      `/api/applications/${encodeURIComponent(jobId)}`,
      { method: 'POST', body: JSON.stringify(payload) }
    ),
  deleteApplication: (jobId: string) =>
    request<{ data: { deleted: boolean } }>(
      `/api/applications/${encodeURIComponent(jobId)}`,
      { method: 'DELETE' }
    ),
  companies: (enabledOnly = false) =>
    request<{ data: CompanyRow[]; meta: { total: number } }>(
      `/api/companies?enabled_only=${enabledOnly}`
    ),
  scrapeRuns: () => request<{ data: ScrapeRun[] }>('/api/scrape/runs'),
  triggerScrape: (
    group: string,
    opts?: { unstopPages?: number; queries?: string[]; resultsWanted?: number; location?: string }
  ) =>
    request<{ data: { started: boolean; reason?: string; active: HealthSummary['active_scrape'] } }>(
      '/api/scrape/run',
      {
        method: 'POST',
        body: JSON.stringify({
          group,
          unstop_pages: opts?.unstopPages ?? 2,
          queries: opts?.queries,
          results_wanted: opts?.resultsWanted ?? 20,
          location: opts?.location ?? 'India',
        }),
      }
    ),
  aiStatus: () => request<{ data: OllamaStatus }>('/api/ai/status'),
  aiSearch: (query: string, model?: string) =>
    request<{
      data: {
        model: string;
        filters: {
          q?: string;
          role_type?: string;
          category?: string;
          work_mode?: string;
          location?: string;
          batch?: string;
          summary?: string;
        };
      };
    }>('/api/ai/search', { method: 'POST', body: JSON.stringify({ query, model }) }),
  aiAdvise: (jobId: string, model?: string) =>
    request<{ data: { model: string; advice: AIAdvice } }>(
      `/api/ai/advise/${encodeURIComponent(jobId)}`,
      { method: 'POST', body: JSON.stringify({ model }) }
    ),
  aiEnrich: (jobId: string, model?: string) =>
    request<{ data: { model: string; enrichment: Record<string, unknown> } }>(
      `/api/ai/enrich/${encodeURIComponent(jobId)}`,
      { method: 'POST', body: JSON.stringify({ model }) }
    ),
  sendTelegramDigest: (payload: { bot_token?: string; chat_id?: string; role_type?: string; min_fit?: number; limit?: number }) =>
    request<{ data: { sent: boolean; mode: string; preview: string; message?: string; error?: string } }>(
      '/api/alerts/telegram',
      { method: 'POST', body: JSON.stringify(payload) }
    ),
};

export const api: typeof liveApi = IS_STATIC ? (staticApi as unknown as typeof liveApi) : liveApi;
