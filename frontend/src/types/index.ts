export interface GhostDetail {
  code: string;
  tier: 'structural' | 'outcome';
  label: string;
}

export interface GhostSignal {
  level: 'none' | 'possible' | 'likely';
  score: number;
  trust_score: number;
  criteria_fired: string[];
  criteria_total: number;
  summary: string;
  details: GhostDetail[];
  structural_note_count: number;
}

export interface MatchBreakdownItem {
  score: number;
  max: number;
}

export interface MatchInfo {
  score: number | null;
  fit_label: string;
  matched_skills: string[];
  missing_skills: string[];
  batch_match?: boolean;
  degree_match?: boolean;
  breakdown: Record<string, MatchBreakdownItem>;
}

export interface ApplicationEvent {
  id: number;
  job_id: string;
  event_type: string;
  detail: string;
  created_at: string;
}

export interface Job {
  id: string;
  fingerprint: string;
  company: string;
  company_slug: string;
  company_tag: string | null;
  title: string;
  domain: 'IT' | 'Non-IT';
  role_type: string;
  category: string;
  locations: string[];
  is_remote: boolean;
  work_mode: string;
  url: string;
  source: string;
  external_id: string;
  also_seen_on: string[];
  description: string | null;
  date_posted: string | null;
  application_deadline: string | null;
  first_seen: string;
  last_seen: string;
  status: string;
  eligible_batches: number[];
  degrees: string[];
  degree_label: string | null;
  term: string;
  duration_months: number | null;
  salary_min: number | null;
  salary_max: number | null;
  salary_currency: string | null;
  salary_period: string | null;
  stipend_label: string | null;
  experience_min: number | null;
  experience_max: number | null;
  skills: string[];
  is_direct_ats: boolean;
  age_days: number;
  ghost_signal: GhostSignal;
  match: MatchInfo;
  application_stage: ApplicationStage | null;
  application?: {
    stage: ApplicationStage;
    applied_date: string | null;
    follow_up_date: string | null;
    notes: string;
  } | null;
  events?: ApplicationEvent[];
}

export type ApplicationStage =
  | 'saved'
  | 'applied'
  | 'oa'
  | 'interview'
  | 'offer'
  | 'rejected'
  | 'ghosted';

export interface TrackedApplication {
  job_id: string;
  stage: ApplicationStage;
  applied_date: string | null;
  follow_up_date: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
  silent_days: number;
  is_silent: boolean;
  job: Job;
  events: ApplicationEvent[];
}

export interface UserProfile {
  name: string;
  degree: string | null;
  batch_year: number | null;
  skills: string[];
  preferred_locations: string[];
  target_role_types: string[];
  resume_text: string | null;
  updated_at?: string;
}

export interface HealthSummary {
  status: string;
  service: string;
  open_jobs: number;
  it_jobs: number;
  non_it_jobs: number;
  direct_ats_jobs: number;
  unstop_jobs: number;
  distinct_sources: number;
  companies_total: number;
  companies_enabled: number;
  custom_pages_count: number;
  tracked_applications: number;
  active_scrape: {
    running: boolean;
    run_id: number | null;
    group?: string;
    done?: number;
    total?: number;
  };
  scheduler?: SchedulerStatus;
}

export interface SchedulerStatus {
  enabled: boolean;
  schedule_label: string;
  hours_ist: number[];
  timezone: string;
  next_run_ist: string;
  next_run_iso: string;
  last_run_at: string | null;
  last_run_summary: string | null;
  running_loop: boolean;
}

export interface CustomSource {
  id: number;
  name: string;
  url: string;
  tag: string;
  domain: 'IT' | 'Non-IT';
  ats_hint: string;
  detected_ats: string | null;
  enabled: number;
  last_scraped_at: string | null;
  last_count: number;
  last_error: string | null;
  created_at: string;
}

export interface RecommendationsData {
  it: Job[];
  non_it: Job[];
  combined: Job[];
  counts: { it_total: number; non_it_total: number };
}

export interface Facets {
  role_types: [string, number][];
  categories: [string, number][];
  sources: [string, number][];
  company_tags: [string, number][];
  work_modes: [string, number][];
  batches: [string, number][];
  degrees: [string, number][];
  cities: [string, number][];
  skills: [string, number][];
  all_known_skills: string[];
}

export interface CompanyRow {
  slug: string;
  name: string;
  tier: number;
  tag: string | null;
  ats: string;
  careers_url: string | null;
  enabled: number;
  last_success: string | null;
  consecutive_failures: number | null;
  last_error: string | null;
  last_count: number | null;
  health_status: string | null;
  open_jobs: number;
}

export interface ScrapeRun {
  id: number;
  group_name: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  companies_total: number;
  companies_done: number;
  raw_fetched: number;
  kept_india: number;
  new_jobs: number;
  updated_jobs: number;
  deduped_jobs: number;
  errors_count: number;
  logs: string[];
}

export interface AnalyticsData {
  summary: {
    total_open: number;
    fresh_7d: number;
    with_salary: number;
    avg_fit_score: number;
    companies_total: number;
    companies_enabled: number;
    unique_companies_hiring: number;
  };
  top_skills: { name: string; count: number }[];
  categories: { name: string; count: number }[];
  role_types: { name: string; count: number }[];
  batches: { name: string; count: number }[];
  cities: { name: string; count: number }[];
  company_tags: { name: string; count: number }[];
  ghost_levels: { name: string; count: number }[];
  sources: { name: string; count: number }[];
  ats_coverage: { name: string; count: number }[];
}

export interface OllamaStatus {
  available: boolean;
  url: string;
  models: string[];
  embed_model?: string | null;
  recommended_model: string | null;
}

export interface AIAdvice {
  verdict: string;
  strengths: string[];
  gaps_to_close: string[];
  resume_bullets: string[];
  interview_questions: string[];
}
