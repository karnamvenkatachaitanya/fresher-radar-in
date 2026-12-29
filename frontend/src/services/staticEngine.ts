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
import type { JobQuery } from './api';
import { extractTextFromResumeFile, parseResumeDetailsClient } from './browserResumeParser';
import { inferWorkMode } from './shareFormatter';

const STORAGE_PROFILE = 'fresher_radar_profile_v1';
const STORAGE_APPS = 'fresher_radar_apps_v1';
const STORAGE_REPORTS = 'fresher_radar_reports_v1';
const STORAGE_CUSTOM = 'fresher_radar_custom_v1';
export const STORAGE_GROQ_KEY = 'fresher_radar_byok_groq_key';
export const STORAGE_GEMINI_KEY = 'fresher_radar_byok_gemini_key';

function getByokGroqKey(): string | null {
  try {
    const k = (localStorage.getItem(STORAGE_GROQ_KEY) || '').trim();
    return k.startsWith('gsk_') ? k : null;
  } catch {
    return null;
  }
}

function getByokGeminiKey(): string | null {
  try {
    const k = (localStorage.getItem(STORAGE_GEMINI_KEY) || '').trim();
    return k.startsWith('AIza') ? k : null;
  } catch {
    return null;
  }
}

export function hasConfiguredProfile(p: UserProfile | null | undefined): boolean {
  if (!p) return false;
  return Boolean(
    (p.skills && p.skills.length > 0) ||
      (p.degree && p.degree.trim()) ||
      p.batch_year
  );
}

// Browser-side rate-limit cooldown tracker (key -> unix ms)
const browserCooldowns = new Map<string, number>();

function isBrowserCooling(key: string): boolean {
  const until = browserCooldowns.get(key) || 0;
  if (until <= Date.now()) {
    browserCooldowns.delete(key);
    return false;
  }
  return true;
}

type BrowserRoute = { provider: 'groq' | 'gemini'; model: string };

const BROWSER_TASK_ROUTES: Record<'fast' | 'smart', BrowserRoute[]> = {
  fast: [
    { provider: 'groq', model: 'llama-3.1-8b-instant' },
    { provider: 'gemini', model: 'gemini-2.0-flash' },
    { provider: 'groq', model: 'llama-3.3-70b-versatile' },
  ],
  smart: [
    { provider: 'groq', model: 'llama-3.3-70b-versatile' },
    { provider: 'gemini', model: 'gemini-2.0-flash' },
    { provider: 'groq', model: 'llama-3.1-8b-instant' },
  ],
};

async function routeBrowserAI(
  tier: 'fast' | 'smart',
  systemPrompt: string,
  userPrompt: string
): Promise<{ model: string; data: Record<string, unknown> } | null> {
  const groqKey = getByokGroqKey();
  const geminiKey = getByokGeminiKey();
  if (!groqKey && !geminiKey) return null;

  for (const route of BROWSER_TASK_ROUTES[tier]) {
    const routeKey = `${route.provider}:${route.model}`;
    if (route.provider === 'groq' && !groqKey) continue;
    if (route.provider === 'gemini' && !geminiKey) continue;
    if (isBrowserCooling(routeKey)) continue;

    try {
      if (route.provider === 'groq') {
        const resp = await fetch('https://api.groq.com/openai/v1/chat/completions', {
          method: 'POST',
          headers: {
            Authorization: `Bearer ${groqKey}`,
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            model: route.model,
            temperature: 0.2,
            response_format: { type: 'json_object' },
            messages: [
              { role: 'system', content: systemPrompt },
              { role: 'user', content: userPrompt },
            ],
          }),
        });
        if (resp.status === 429) {
          browserCooldowns.set(routeKey, Date.now() + 90_000);
          continue;
        }
        if (!resp.ok) continue;
        const json = (await resp.json()) as { choices?: { message?: { content?: string } }[] };
        const content = json.choices?.[0]?.message?.content || '{}';
        return { model: routeKey, data: JSON.parse(content) as Record<string, unknown> };
      }

      if (route.provider === 'gemini') {
        const resp = await fetch(
          `https://generativelanguage.googleapis.com/v1beta/models/${route.model}:generateContent?key=${encodeURIComponent(geminiKey!)}`,
          {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
              contents: [{ parts: [{ text: `${systemPrompt}\n\n${userPrompt}` }] }],
              generationConfig: {
                temperature: 0.2,
                responseMimeType: 'application/json',
              },
            }),
          }
        );
        if (resp.status === 429) {
          browserCooldowns.set(routeKey, Date.now() + 90_000);
          continue;
        }
        if (!resp.ok) continue;
        const json = (await resp.json()) as {
          candidates?: { content?: { parts?: { text?: string }[] } }[];
        };
        const content = json.candidates?.[0]?.content?.parts?.[0]?.text || '{}';
        return { model: routeKey, data: JSON.parse(content) as Record<string, unknown> };
      }
    } catch {
      browserCooldowns.set(routeKey, Date.now() + 30_000);
      continue;
    }
  }
  return null;
}

export function clearAllBrowserUserData(): void {
  try {
    [STORAGE_PROFILE, STORAGE_APPS, STORAGE_REPORTS, STORAGE_CUSTOM, STORAGE_GROQ_KEY, STORAGE_GEMINI_KEY].forEach(
      (k) => localStorage.removeItem(k)
    );
  } catch {
    /* ignore */
  }
}

const DEFAULT_PROFILE: UserProfile = {
  name: '',
  degree: null,
  batch_year: null,
  skills: [],
  preferred_locations: [],
  target_role_types: ['internship', 'fresher', 'graduate', 'undergrad'],
  resume_text: '',
};

const SKILL_MATCHERS: [string, RegExp][] = [
  ['Python', /\bpython\b/i],
  ['Java', /\bjava\b/i],
  ['JavaScript', /\b(?:javascript|es6)\b/i],
  ['TypeScript', /\btypescript\b/i],
  ['C++', /c\+\+|\bcpp\b/i],
  ['C#', /c#|\.net/i],
  ['SQL', /\bsql\b/i],
  ['React', /\breact(?:\.js|js)?\b/i],
  ['Next.js', /\bnext\.?js\b/i],
  ['Node.js', /\bnode\.?js\b/i],
  ['FastAPI', /\bfastapi\b/i],
  ['Django', /\bdjango\b/i],
  ['Flask', /\bflask\b/i],
  ['Spring Boot', /\bspring boot\b/i],
  ['PostgreSQL', /\bpostgres(?:ql)?\b/i],
  ['MySQL', /\bmysql\b/i],
  ['MongoDB', /\bmongodb\b/i],
  ['Redis', /\bredis\b/i],
  ['Docker', /\bdocker\b/i],
  ['Kubernetes', /\b(?:kubernetes|k8s)\b/i],
  ['AWS', /\baws\b/i],
  ['Azure', /\bazure\b/i],
  ['GCP', /\b(?:gcp|google cloud)\b/i],
  ['Git', /\bgit(?:hub|lab)?\b/i],
  ['Linux', /\blinux\b/i],
  ['Machine Learning', /\bmachine learning\b/i],
  ['Deep Learning', /\bdeep learning\b/i],
  ['NLP', /\bnlp\b/i],
  ['PyTorch', /\bpytorch\b/i],
  ['TensorFlow', /\btensorflow\b/i],
  ['Pandas', /\bpandas\b/i],
  ['NumPy', /\bnumpy\b/i],
  ['Power BI', /\bpower bi\b/i],
  ['Tableau', /\btableau\b/i],
  ['Excel', /\bexcel\b/i],
  ['DSA', /\b(?:dsa|data structures|algorithms)\b/i],
  ['System Design', /\bsystem design\b/i],
  ['REST API', /\brest(?:ful)? api/i],
  ['HTML/CSS', /\b(?:html5?|css3?)\b/i],
  ['Tailwind CSS', /\btailwind\b/i],
  ['Figma', /\bfigma\b/i],
  ['UI/UX', /\bui\/ux\b/i],
  ['Product Management', /\bproduct management\b/i],
  ['Cybersecurity', /\bcyber ?security\b/i],
];

let cachePromise: Promise<{
  health: HealthSummary;
  jobs: Job[];
  facets: Facets;
  analytics: AnalyticsData;
  companies: CompanyRow[];
  runs: ScrapeRun[];
  customSources: CustomSource[];
  scheduler: SchedulerStatus;
}> | null = null;

function loadAll() {
  if (!cachePromise) {
    const get = <T,>(path: string) =>
      fetch(`./static-data/${path}`).then((r) => {
        if (!r.ok) throw new Error(`Failed to load ${path}`);
        return r.json() as Promise<T>;
      });
    cachePromise = Promise.all([
      get<HealthSummary>('health.json'),
      get<Job[]>('jobs.json'),
      get<Facets>('facets.json'),
      get<AnalyticsData>('analytics.json'),
      get<CompanyRow[]>('companies.json'),
      get<ScrapeRun[]>('runs.json'),
      get<CustomSource[]>('custom_sources.json'),
      get<SchedulerStatus>('scheduler.json'),
    ]).then(([health, jobs, facets, analytics, companies, runs, customSources, scheduler]) => ({
      health,
      jobs,
      facets,
      analytics,
      companies,
      runs,
      customSources,
      scheduler,
    }));
  }
  return cachePromise;
}

function readJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
}

function writeJson(key: string, val: unknown): void {
  try {
    localStorage.setItem(key, JSON.stringify(val));
  } catch {
    /* ignore storage quota issues */
  }
}

function computeClientMatch(profile: UserProfile, job: Job): Job['match'] {
  if (!hasConfiguredProfile(profile)) {
    return {
      score: null,
      fit_label: 'Set profile to score',
      matched_skills: [],
      missing_skills: [],
      batch_match: false,
      degree_match: false,
      breakdown: {},
    };
  }
  const userLow = new Set((profile.skills || []).map((s) => s.toLowerCase()));
  const jobSkills = job.skills || [];
  const matched: string[] = [];
  const missing: string[] = [];
  for (const sk of jobSkills) {
    if (userLow.has(sk.toLowerCase())) matched.push(sk);
    else missing.push(sk);
  }
  const skillPts = jobSkills.length
    ? Math.round(45 * Math.min(1, (matched.length / jobSkills.length) * 1.15))
    : userLow.size
      ? 30
      : 22;

  const targetRoles = new Set((profile.target_role_types || []).map((r) => r.toLowerCase()));
  const jr = (job.role_type || '').toLowerCase();
  const rolePts = !targetRoles.size || targetRoles.has(jr) ? 15 : jr === 'apprentice' && targetRoles.has('internship') ? 12 : 4;

  const ub = profile.batch_year;
  const jb = job.eligible_batches || [];
  const batchPts = !ub || !jb.length ? 12 : jb.includes(ub) ? 15 : 2;

  const ud = (profile.degree || '').toLowerCase();
  const jd = (job.degrees || []).map((d) => d.toLowerCase());
  const degreePts = !ud || !jd.length ? 8 : jd.some((d) => d.includes(ud) || ud.includes(d)) ? 10 : 3;

  const pref = (profile.preferred_locations || []).map((l) => l.toLowerCase());
  const jloc = (job.locations || []).join(' ').toLowerCase();
  const locPts =
    job.is_remote || job.work_mode === 'remote' || !pref.length || pref.some((p) => jloc.includes(p))
      ? 10
      : 3;

  const ghost = job.ghost_signal?.level || 'none';
  const trustPts = job.age_days <= 14 && ghost === 'none' ? 5 : job.age_days <= 45 && ghost === 'none' ? 3 : 1;

  const score = Math.max(0, Math.min(100, skillPts + rolePts + batchPts + degreePts + locPts + trustPts));
  const fit_label = score >= 80 ? 'Strong Fit' : score >= 62 ? 'Good Fit' : score >= 45 ? 'Partial Fit' : 'Stretch';
  return {
    score,
    fit_label,
    matched_skills: matched,
    missing_skills: missing,
    batch_match: batchPts >= 12,
    degree_match: degreePts >= 8,
    breakdown: {
      skills: { score: skillPts, max: 45 },
      role_type: { score: rolePts, max: 15 },
      batch: { score: batchPts, max: 15 },
      degree: { score: degreePts, max: 10 },
      location: { score: locPts, max: 10 },
      freshness_trust: { score: trustPts, max: 5 },
    },
  };
}

function hydrateJobs(rawJobs: Job[]): Job[] {
  const profile = readJson<UserProfile>(STORAGE_PROFILE, DEFAULT_PROFILE);
  const apps = readJson<Record<string, { stage: ApplicationStage; applied_date: string | null; follow_up_date: string | null; notes: string; created_at: string; updated_at: string }>>(STORAGE_APPS, {});
  const reports = readJson<Record<string, string[]>>(STORAGE_REPORTS, {});
  return rawJobs
    .filter((j) => {
      if ((j.experience_min ?? 0) >= 3) return false;
      if (j.url && /[-/](?:[3-9]|[1-3]\d)-to-\d+-years?(?:[-/?#]|$)/i.test(j.url)) return false;
      return true;
    })
    .map((j) => {
    const app = apps[j.id];
    const rList = reports[j.id] || [];
    const ghost =
      rList.length >= 2
        ? {
            ...j.ghost_signal,
            level: 'likely' as const,
            trust_score: Math.max(10, j.ghost_signal.trust_score - 30),
            summary: 'Flagged by multiple reports in your local browser.',
          }
        : j.ghost_signal;
    return {
      ...j,
      ghost_signal: ghost,
      match: computeClientMatch(profile, { ...j, ghost_signal: ghost }),
      application_stage: app?.stage || null,
    };
  });
}

function parseResumeTextClient(text: string) {
  const skills = SKILL_MATCHERS.filter(([, re]) => re.test(text)).map(([name]) => name);
  const batchMatches = text.match(/\b(202[4-9]|2030)\b/g);
  const detected_batch = batchMatches ? Math.max(...batchMatches.map(Number)) : null;
  const email = (text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/) || [])[0] || null;
  const phone = (text.match(/(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b/) || [])[0] || null;

  let detected_degree: string | null = null;
  const degRules: [string, RegExp][] = [
    ['B.Tech / B.E.', /b\.?\s*tech|b\.?\s*e\.?\b|bachelor of (?:engineering|technology)/i],
    ['M.Tech / M.E.', /m\.?\s*tech|m\.?\s*e\.?\b|master of (?:engineering|technology)/i],
    ['MCA', /\bm\.?\s*c\.?\s*a\.?\b/i],
    ['BCA', /\bb\.?\s*c\.?\s*a\.?\b/i],
    ['B.Sc', /\bb\.?\s*sc\.?\b/i],
    ['M.Sc', /\bm\.?\s*sc\.?\b/i],
    ['MBA', /\bm\.?\s*b\.?\s*a\.?\b|pgdm/i],
    ['PhD', /\bph\.?\s*d\.?\b/i],
  ];
  for (const [label, re] of degRules) {
    if (re.test(text)) {
      detected_degree = label;
      break;
    }
  }

  let detected_name: string | null = null;
  for (const line of text.split(/\r?\n/).slice(0, 10)) {
    const clean = line.trim().replace(/\s+/g, ' ');
    if (clean.length >= 3 && clean.length <= 44 && !/@|\d|resume|curriculum|summary|skills|education/i.test(clean)) {
      if (clean.split(' ').length <= 4 && /^[A-Za-z.\s']+$/.test(clean)) {
        detected_name = clean;
        break;
      }
    }
  }

  const cityRules: [string, RegExp][] = [
    ['Bengaluru', /\b(?:bengaluru|bangalore)\b/i],
    ['Hyderabad', /\bhyderabad\b/i],
    ['Pune', /\bpune\b/i],
    ['Mumbai', /\bmumbai\b/i],
    ['Noida', /\bnoida\b/i],
    ['Gurugram', /\b(?:gurugram|gurgaon)\b/i],
    ['Chennai', /\bchennai\b/i],
    ['Delhi', /\b(?:delhi|ncr)\b/i],
    ['Remote', /\bremote\b/i],
  ];
  const detected_locations = cityRules.filter(([, re]) => re.test(text)).map(([c]) => c);

  return {
    detected_name,
    detected_email: email,
    detected_phone: phone,
    skills,
    detected_batch,
    detected_degree,
    detected_locations: detected_locations.length ? detected_locations : DEFAULT_PROFILE.preferred_locations,
    detected_role_types: ['internship', 'fresher', 'graduate', 'undergrad'],
  };
}

export const staticApi = {
  health: async (): Promise<HealthSummary> => {
    const d = await loadAll();
    const apps = readJson<Record<string, unknown>>(STORAGE_APPS, {});
    const custom = readJson<CustomSource[]>(STORAGE_CUSTOM, d.customSources);
    return {
      ...d.health,
      tracked_applications: Object.keys(apps).length,
      custom_pages_count: custom.length,
    };
  },
  recommendations: async (): Promise<{ data: RecommendationsData }> => {
    const d = await loadAll();
    const jobs = hydrateJobs(d.jobs);
    const rank = (j: Job) => {
      const ghostOk = j.ghost_signal.level === 'none' ? 1 : 0;
      const bonus = (j.is_direct_ats ? 2 : 0) + (j.stipend_label ? 4 : 0) + Math.max(0, 30 - j.age_days) * 0.25;
      return ghostOk * 1000 + (j.match.score || 0) + bonus;
    };
    const pickDiverse = (pool: Job[], k: number) => {
      const out: Job[] = [];
      const seen = new Set<string>();
      for (const j of pool) {
        if (seen.has(j.company_slug)) continue;
        out.push(j);
        seen.add(j.company_slug);
        if (out.length >= k) return out;
      }
      return out;
    };
    const itPool = jobs.filter((j) => j.domain === 'IT').sort((a, b) => rank(b) - rank(a));
    const nonItPool = jobs.filter((j) => j.domain === 'Non-IT').sort((a, b) => rank(b) - rank(a));
    const it = pickDiverse(itPool, 3);
    const non_it = pickDiverse(nonItPool, 2);
    return { data: { it, non_it, combined: [...it, ...non_it], counts: { it_total: itPool.length, non_it_total: nonItPool.length } } };
  },
  facets: async () => (await loadAll()).facets,
  analytics: async () => (await loadAll()).analytics,
  jobs: async (query: JobQuery) => {
    const d = await loadAll();
    let list = hydrateJobs(d.jobs);
    if (query.q?.trim()) {
      const stopWords = new Set(['in', 'at', 'for', 'and', 'the', 'job', 'jobs', 'role', 'roles', 'of', 'to', 'with', 'or']);
      const tokens = query.q
        .trim()
        .toLowerCase()
        .split(/[\s,]+/)
        .map((t) => t.trim())
        .filter((t) => t.length >= 1 && !stopWords.has(t));
      if (tokens.length > 0) {
        const matchers = tokens.map((tk) => {
          const escaped = tk.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
          // Word-boundary match for very short terms (e.g. "ai", "c", "hr", "ml", "r") so they don't match inside "email"/"main"
          if (tk.length <= 2 && /^[a-z0-9]+$/.test(tk)) {
            return new RegExp(`\\b${escaped}\\b`, 'i');
          }
          return new RegExp(escaped, 'i');
        });
        list = list.filter((j) => {
          const mode = inferWorkMode(j) || '';
          const hay = [
            j.title,
            j.company,
            j.company_tag || '',
            j.category,
            j.role_type,
            j.domain,
            j.source,
            mode,
            j.is_remote ? 'remote wfh' : '',
            (j.locations || []).join(' '),
            j.skills.join(' '),
            (j.description || '').slice(0, 1500),
          ].join(' ');
          return matchers.every((re) => re.test(hay));
        });
      }
    }
    if (query.domain === 'IT' || query.domain === 'Non-IT') list = list.filter((j) => j.domain === query.domain);
    if (query.role_type) list = list.filter((j) => j.role_type === query.role_type);
    if (query.category) list = list.filter((j) => j.category === query.category);
    if (query.source) list = list.filter((j) => j.source === query.source);
    if (query.location) list = list.filter((j) => (j.locations || []).join(' ').toLowerCase().includes(query.location!.toLowerCase()));
    if (query.batch) list = list.filter((j) => (j.eligible_batches || []).includes(Number(query.batch)));
    if (query.company_tag) list = list.filter((j) => j.company_tag === query.company_tag);
    if (query.work_mode) list = list.filter((j) => inferWorkMode(j) === query.work_mode);
    if (query.ghost_filter === 'clean') list = list.filter((j) => j.ghost_signal.level === 'none');
    if (query.ghost_filter === 'warned') list = list.filter((j) => j.ghost_signal.level !== 'none');

    const sort = query.sort || 'fit';
    if (sort === 'fit') {
      list.sort((a, b) => {
        const diff = (b.match.score ?? -1) - (a.match.score ?? -1);
        if (diff !== 0) return diff;
        const trustDiff = (b.is_direct_ats ? 1 : 0) - (a.is_direct_ats ? 1 : 0);
        if (trustDiff !== 0) return trustDiff;
        return a.age_days - b.age_days;
      });
    } else if (sort === 'newest') list.sort((a, b) => (b.date_posted || b.first_seen || '').localeCompare(a.date_posted || a.first_seen || ''));
    else if (sort === 'salary') list.sort((a, b) => (b.salary_max || b.salary_min || 0) - (a.salary_max || a.salary_min || 0));
    else if (sort === 'trust') list.sort((a, b) => b.ghost_signal.trust_score - a.ghost_signal.trust_score);

    const total = list.length;
    const offset = query.offset || 0;
    const limit = query.limit || 60;
    return { data: list.slice(offset, offset + limit), meta: { total, limit, offset } };
  },
  jobDetail: async (id: string) => {
    const d = await loadAll();
    const job = hydrateJobs(d.jobs).find((j) => j.id === id);
    if (!job) throw new Error('Job not found');
    const apps = readJson<Record<string, { stage: ApplicationStage; applied_date: string | null; follow_up_date: string | null; notes: string }>>(STORAGE_APPS, {});
    return { data: { ...job, application: apps[id] || null, events: [] } };
  },
  reportGhost: async (id: string, _reason: string, reporterId = 'local-user') => {
    const reports = readJson<Record<string, string[]>>(STORAGE_REPORTS, {});
    const set = new Set(reports[id] || []);
    set.add(reporterId);
    reports[id] = Array.from(set);
    writeJson(STORAGE_REPORTS, reports);
    const detail = await staticApi.jobDetail(id);
    return { data: { job_id: id, ghost_signal: detail.data.ghost_signal } };
  },
  profile: async () => ({ data: readJson<UserProfile>(STORAGE_PROFILE, DEFAULT_PROFILE) }),
  updateProfile: async (payload: Partial<UserProfile>) => {
    const next: UserProfile = {
      ...readJson<UserProfile>(STORAGE_PROFILE, DEFAULT_PROFILE),
      ...payload,
      updated_at: new Date().toISOString(),
    };
    writeJson(STORAGE_PROFILE, next);
    return { data: next };
  },
  parseResume: async (text: string) => ({ data: parseResumeDetailsClient(text) }),
  uploadResume: async (file: File, useAi = true) => {
    const cleanText = await extractTextFromResumeFile(file);
    if (!cleanText || cleanText.length < 15) {
      throw new Error('Could not read text from this file. Please upload a text-based PDF, DOCX, or TXT resume.');
    }
    const parsed = parseResumeDetailsClient(cleanText);
    let parserMode = 'pdfjs-local';
    let aiModel: string | null = null;
    let finalName = parsed.detected_name;
    let finalDegree = parsed.detected_degree;
    let finalBatch = parsed.detected_batch;
    let finalSkills = parsed.skills;
    let finalLocs = parsed.detected_locations;
    let finalRoles = parsed.detected_role_types;

    if (useAi && (getByokGroqKey() || getByokGeminiKey())) {
      const aiRes = await routeBrowserAI(
        'smart',
        'Extract student resume details as strict JSON only. Never invent fields.',
        `Resume:\n${cleanText.slice(0, 4500)}\nReturn JSON keys: name, degree (one of "B.Tech / B.E.", "M.Tech / M.E.", "MCA", "BCA", "B.Sc", "M.Sc", "MBA", "PhD" or null), batch_year (int or null), skills (string[]), preferred_locations (string[]), target_role_types (string[]).`
      );
      if (aiRes) {
        parserMode = aiRes.model;
        aiModel = aiRes.model;
        const a = aiRes.data;
        if (typeof a.name === 'string' && a.name.trim()) finalName = a.name.trim();
        if (typeof a.degree === 'string' && a.degree.trim()) finalDegree = a.degree.trim();
        if (typeof a.batch_year === 'number' && a.batch_year >= 2024 && a.batch_year <= 2030) finalBatch = a.batch_year;
        if (Array.isArray(a.skills) && a.skills.length) {
          finalSkills = Array.from(new Set([...finalSkills, ...a.skills.map(String)]));
        }
        if (Array.isArray(a.preferred_locations) && a.preferred_locations.length) {
          finalLocs = a.preferred_locations.map(String);
        }
        if (Array.isArray(a.target_role_types) && a.target_role_types.length) {
          finalRoles = a.target_role_types.map(String);
        }
      }
    }

    const updated = (
      await staticApi.updateProfile({
        name: finalName || DEFAULT_PROFILE.name,
        degree: finalDegree,
        batch_year: finalBatch,
        skills: finalSkills.length ? finalSkills : DEFAULT_PROFILE.skills,
        preferred_locations: finalLocs,
        target_role_types: finalRoles,
        resume_text: cleanText.slice(0, 6000),
      })
    ).data;
    return {
      data: {
        filename: file.name,
        parser_mode: parserMode,
        ai_model: aiModel,
        extracted: {
          name: finalName,
          email: parsed.detected_email,
          phone: parsed.detected_phone,
          degree: finalDegree,
          batch_year: finalBatch,
          skills_count: finalSkills.length,
          skills: finalSkills,
          preferred_locations: finalLocs,
          target_role_types: finalRoles,
        },
        profile: updated,
      },
    };
  },
  applications: async (): Promise<{ data: TrackedApplication[] }> => {
    const d = await loadAll();
    const jobsMap = new Map(hydrateJobs(d.jobs).map((j) => [j.id, j]));
    const apps = readJson<Record<string, { stage: ApplicationStage; applied_date: string | null; follow_up_date: string | null; notes: string; created_at: string; updated_at: string }>>(STORAGE_APPS, {});
    const out: TrackedApplication[] = [];
    for (const [job_id, a] of Object.entries(apps)) {
      const job = jobsMap.get(job_id);
      if (!job) continue;
      out.push({
        job_id,
        stage: a.stage,
        applied_date: a.applied_date,
        follow_up_date: a.follow_up_date,
        notes: a.notes || '',
        created_at: a.created_at,
        updated_at: a.updated_at,
        silent_days: 0,
        is_silent: false,
        job,
        events: [],
      });
    }
    return { data: out };
  },
  upsertApplication: async (jobId: string, payload: { stage: ApplicationStage; applied_date?: string | null; follow_up_date?: string | null; notes?: string }) => {
    const apps = readJson<Record<string, { stage: ApplicationStage; applied_date: string | null; follow_up_date: string | null; notes: string; created_at: string; updated_at: string }>>(STORAGE_APPS, {});
    const now = new Date().toISOString();
    apps[jobId] = {
      stage: payload.stage,
      applied_date: payload.applied_date || (payload.stage === 'applied' ? now.slice(0, 10) : apps[jobId]?.applied_date || null),
      follow_up_date: payload.follow_up_date || null,
      notes: payload.notes ?? apps[jobId]?.notes ?? '',
      created_at: apps[jobId]?.created_at || now,
      updated_at: now,
    };
    writeJson(STORAGE_APPS, apps);
    return { data: { job_id: jobId, stage: payload.stage } };
  },
  deleteApplication: async (jobId: string) => {
    const apps = readJson<Record<string, unknown>>(STORAGE_APPS, {});
    delete apps[jobId];
    writeJson(STORAGE_APPS, apps);
    return { data: { deleted: true } };
  },
  companies: async (enabledOnly = false) => {
    const list = (await loadAll()).companies.filter((c) => !enabledOnly || c.enabled);
    return { data: list, meta: { total: list.length } };
  },
  customSources: async () => {
    const d = await loadAll();
    return { data: readJson<CustomSource[]>(STORAGE_CUSTOM, d.customSources) };
  },
  addCustomSource: async (payload: { name: string; url: string; tag: string; domain: 'IT' | 'Non-IT'; ats_hint: string }) => {
    const d = await loadAll();
    const cleanUrl = payload.url.trim();
    const cleanName = payload.name.trim();
    const list = readJson<CustomSource[]>(STORAGE_CUSTOM, d.customSources);

    // Client-side pre-validation before saving or sending to verification agent
    let parsed: URL;
    try {
      parsed = new URL(cleanUrl);
    } catch {
      throw new Error('Please enter a valid http:// or https:// career page URL.');
    }
    if (!['http:', 'https:'].includes(parsed.protocol)) {
      throw new Error('Only http:// or https:// URLs are allowed.');
    }
    const host = parsed.hostname.toLowerCase().replace(/^www\./, '');
    const blocked = [
      'youtube.com', 'youtu.be', 'instagram.com', 'facebook.com', 'twitter.com', 'x.com',
      'tiktok.com', 'reddit.com', 'wikipedia.org', 'pinterest.com', 'medium.com',
      'amazon.in', 'amazon.com', 'flipkart.com', 'netflix.com', 'spotify.com',
      'whatsapp.com', 't.me', 'telegram.org', 'docs.google.com', 'drive.google.com',
    ];
    if (blocked.some((b) => host === b || host.endsWith(`.${b}`))) {
      throw new Error(`Skipped — ${host} is not a company career page.`);
    }
    const norm = `${host}${parsed.pathname.replace(/\/+$/, '').toLowerCase()}`;
    const dupLocal = list.find((s) => {
      try {
        const u = new URL(s.url);
        return `${u.hostname.toLowerCase().replace(/^www\./, '')}${u.pathname.replace(/\/+$/, '').toLowerCase()}` === norm;
      } catch {
        return false;
      }
    });
    if (dupLocal) {
      throw new Error(`This career page is already in your list (${dupLocal.name}).`);
    }

    const atsPatterns: [string, RegExp][] = [
      ['ats:greenhouse', /greenhouse\.io/i],
      ['ats:lever', /lever\.co/i],
      ['ats:ashby', /ashbyhq\.com/i],
      ['ats:smartrecruiters', /smartrecruiters\.com/i],
      ['ats:workable', /workable\.com/i],
      ['ats:workday', /myworkdayjobs\.com/i],
      ['ats:keka', /\.keka\.com/i],
      ['ats:zoho_recruit', /zohorecruit\./i],
      ['ats:freshteam', /\.freshteam\.com/i],
    ];
    const matchedAts = atsPatterns.find(([, re]) => re.test(cleanUrl))?.[0];
    const looksCareerPath = /\/(?:career|careers|jobs?|openings?|vacanc(?:y|ies)|opportunities|hiring|join-us|join|work-with-us|positions?|campus|internships?|recruitment)(?:[/?#\-_]|$)/i.test(parsed.pathname);
    const detected = matchedAts || (looksCareerPath ? 'pending-verification' : 'needs-check');

    const created: CustomSource = {
      id: Date.now(),
      name: cleanName,
      url: cleanUrl,
      tag: payload.tag.trim() || 'Community',
      domain: payload.domain,
      ats_hint: payload.ats_hint,
      detected_ats: detected,
      enabled: 1,
      last_scraped_at: null,
      last_count: 0,
      last_error: null,
      created_at: new Date().toISOString(),
    };
    writeJson(STORAGE_CUSTOM, [created, ...list]);
    return { data: created };
  },
  scrapeCustomSource: async (id: number) => ({
    data: { id, mode: 'static-snapshot', fetched: 0, new_jobs: 0, updated_jobs: 0, deduped_jobs: 0 },
  }),
  deleteCustomSource: async (id: number) => {
    const d = await loadAll();
    const list = readJson<CustomSource[]>(STORAGE_CUSTOM, d.customSources).filter((x) => x.id !== id);
    writeJson(STORAGE_CUSTOM, list);
    return { data: { deleted: true } };
  },
  schedulerStatus: async () => ({ data: (await loadAll()).scheduler }),
  toggleScheduler: async () => ({ data: (await loadAll()).scheduler }),
  runSchedulerNow: async () => ({
    data: {
      started: false,
      reason:
        'Static hosting has no backend server. Auto-scrapes run every 12h (11 AM & 11 PM IST) on GitHub Actions.',
    },
  }),
  scrapeRuns: async () => ({ data: (await loadAll()).runs }),
  triggerScrape: async () => ({
    data: {
      started: false,
      reason:
        'Static hosting has no backend server. Click the button to run a fresh scrape directly on GitHub Actions.',
      active: { running: false, run_id: null },
    },
  }),
  aiStatus: async (): Promise<{ data: OllamaStatus }> => {
    const models: string[] = [];
    if (getByokGroqKey()) models.push('groq:llama-3.3-70b-versatile', 'groq:llama-3.1-8b-instant');
    if (getByokGeminiKey()) models.push('gemini:gemini-2.0-flash');
    const byok = models.length > 0;
    return {
      data: {
        available: byok,
        url: '',
        models,
        recommended_model: byok ? `${models[0]} (Your Key)` : 'browser-local-mode',
      },
    };
  },
  aiSearch: async (query: string) => {
    const aiRes = await routeBrowserAI(
      'fast',
      'Return strict JSON only with keys: q, domain ("IT"|"Non-IT"|""), role_type, category, work_mode, location, batch, summary.',
      `Convert Indian job query to filters JSON: "${query}"`
    );
    if (aiRes) {
      return { data: { model: aiRes.model, filters: aiRes.data } };
    }
    const low = query.toLowerCase();
    const cleanedQ = query
      .replace(/\b(remote|wfh|intern|internship|internships|fresher|freshers|graduate|new grad|undergrad|apprentice|bengaluru|bangalore|hyderabad|pune|mumbai|noida|gurgaon|gurugram|chennai|delhi|2025|2026|2027|2028|2029|batch|in|at|for|jobs?|roles?)\b/gi, ' ')
      .replace(/\s+/g, ' ')
      .trim();
    const domain = /\bnon[- ]?it\b/i.test(low)
      ? 'Non-IT'
      : /\b(?:it|software|sde|swe|coding|developer)\b/i.test(low)
        ? 'IT'
        : '';
    return {
      data: {
        model: 'smart-keyword-parser',
        filters: {
          q: cleanedQ,
          domain,
          role_type: /intern/i.test(low) ? 'internship' : /fresher/i.test(low) ? 'fresher' : /grad/i.test(low) ? 'graduate' : /apprentice/i.test(low) ? 'apprentice' : '',
          work_mode: /remote|wfh/i.test(low) ? 'remote' : /hybrid/i.test(low) ? 'hybrid' : '',
          location: /bengaluru|bangalore/i.test(low) ? 'Bengaluru' : /hyderabad/i.test(low) ? 'Hyderabad' : /pune/i.test(low) ? 'Pune' : /mumbai/i.test(low) ? 'Mumbai' : /noida/i.test(low) ? 'Noida' : /gurgaon|gurugram/i.test(low) ? 'Gurugram' : /chennai/i.test(low) ? 'Chennai' : /delhi/i.test(low) ? 'Delhi' : '',
          batch: (low.match(/\b(202[5-9])\b/) || [])[1] || '',
          summary: `Filtered for "${query.trim()}"`,
        },
      },
    };
  },
  aiAdvise: async (jobId: string): Promise<{ data: { model: string; advice: AIAdvice } }> => {
    const detail = (await staticApi.jobDetail(jobId)).data;
    const profile = readJson<UserProfile>(STORAGE_PROFILE, DEFAULT_PROFILE);
    const aiRes = await routeBrowserAI(
      'smart',
      'You are an expert Indian fresher career coach. Reply with strict JSON only.',
      `Candidate: ${profile.name}, ${profile.degree || 'Student'}, batch ${profile.batch_year || 'any'}, skills: ${profile.skills.join(', ')}.\nJob: ${detail.title} at ${detail.company} (${detail.locations.join(', ')}). Skills: ${detail.skills.join(', ')}.\nReturn JSON keys: verdict (string), strengths (string[3]), gaps_to_close (string[3]), resume_bullets (string[3]), interview_questions (string[3]).`
    );
    if (aiRes) {
      return { data: { model: aiRes.model, advice: aiRes.data as unknown as AIAdvice } };
    }
    return {
      data: {
        model: 'deterministic-coach',
        advice: {
          verdict: (detail.match.score || 0) >= 75 ? 'Strong match — apply directly today.' : 'Good opportunity — tailor your resume keywords before applying.',
          strengths: detail.match.matched_skills.length
            ? [`Matches key skills: ${detail.match.matched_skills.join(', ')}`]
            : ['Profile fits Indian early-career hiring pool.'],
          gaps_to_close: detail.match.missing_skills.length
            ? [`Consider highlighting or brushing up on: ${detail.match.missing_skills.slice(0, 4).join(', ')}`]
            : ['No major skill gaps detected!'],
          resume_bullets: [
            `Built a practical project demonstrating ${detail.skills[0] || 'problem solving'} aligned with ${detail.title}.`,
            `Collaborated using Git & structured documentation to deliver measurable outcomes.`,
            `Applied directly to ${detail.company} highlighting verified skills & batch eligibility.`,
          ],
          interview_questions: [
            `Walk through a project you built relevant to ${detail.title}.`,
            `Why are you excited to join ${detail.company}?`,
            `How do you approach debugging or learning an unfamiliar tool quickly?`,
          ],
        },
      },
    };
  },
  aiEnrich: async () => ({ data: { model: 'static', enrichment: {} } }),
  sendTelegramDigest: async (payload: { limit?: number }) => {
    const d = await loadAll();
    const top = hydrateJobs(d.jobs).slice(0, payload.limit || 8);
    const preview =
      `🚀 *FresherRadar IN — Top ${top.length} Openings*\n\n` +
      top
        .map((j, i) => `${i + 1}. *${j.company}* — ${j.title}\n   ${j.domain} · ${j.locations[0] || 'India'}${j.stipend_label ? ` · ${j.stipend_label}` : ''}\n   [Apply](${j.url})`)
        .join('\n\n');
    return {
      data: {
        sent: false,
        mode: 'preview_only',
        message: 'Static Space mode: copy this formatted digest to share on Telegram!',
        preview,
      },
    };
  },
};
