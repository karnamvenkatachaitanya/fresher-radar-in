import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ArrowRight,
  ArrowUpRight,
  Award,
  Bookmark,
  BookmarkCheck,
  Building2,
  Check,
  Clock,
  GraduationCap,
  IndianRupee,
  MapPin,
  Rocket,
  Search,
  Share2,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  UserCheck,
  X,
} from 'lucide-react';
import { api, type JobQuery } from '../services/api';
import { hasConfiguredProfile } from '../services/staticEngine';
import type { Facets, HealthSummary, Job, RecommendationsData } from '../types';
import {
  annualizeSalaryINR,
  formatLocationShort,
  getExperienceDisplay,
  inferWorkMode,
  isEarlyCareerRole,
  isTopMNC,
  isTopStartup,
  shareJob,
} from '../services/shareFormatter';
import {
  CATEGORY_LABELS,
  DomainBadge,
  FitScoreBadge,
  GhostBadge,
  RoleBadge,
  SourceBadge,
  WorkModeBadge,
} from './badges';

interface DiscoverViewProps {
  health: HealthSummary | null;
  refreshToken: number;
  onSelectJob: (id: string) => void;
  onChanged: () => void;
  onGoSources: () => void;
  onGoProfile: () => void;
}

const ROLE_TABS = [
  { key: '', label: 'All' },
  { key: 'internship', label: 'Internships' },
  { key: 'fresher', label: 'Freshers' },
  { key: 'graduate', label: 'New Grads' },
  { key: 'undergrad', label: 'Undergrads' },
  { key: 'apprentice', label: 'Apprentices' },
  { key: 'off_campus', label: 'Off-Campus' },
];

const OBSIDIAN_TILES = [
  { cls: 'tile-emerald', accent: '#2FD47A' },
  { cls: 'tile-sapphire', accent: '#7FB6FF' },
  { cls: 'tile-pine', accent: '#2DC68F' },
  { cls: 'tile-amber', accent: '#FFD25A' },
  { cls: 'tile-lilac', accent: '#C6A8FF' },
];

type SectionKey = 'high_pay' | 'best_roles' | 'top_mncs' | 'top_startups';

export default function DiscoverView({
  health,
  refreshToken,
  onSelectJob,
  onChanged,
  onGoSources,
  onGoProfile,
}: DiscoverViewProps) {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [allPool, setAllPool] = useState<Job[]>([]);
  const [recs, setRecs] = useState<RecommendationsData | null>(null);
  const [hasProfile, setHasProfile] = useState(false);
  const [total, setTotal] = useState(0);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [loading, setLoading] = useState(true);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [aiParsing, setAiParsing] = useState(false);
  const [aiNote, setAiNote] = useState<string | null>(null);
  const [searchInput, setSearchInput] = useState('');
  const [copiedId, setCopiedId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [activeSection, setActiveSection] = useState<SectionKey | 'all'>('all');

  const resultsRef = useRef<HTMLElement | null>(null);
  const debounceRef = useRef<number | null>(null);

  const [query, setQuery] = useState<JobQuery>({
    q: '',
    domain: '',
    role_type: '',
    category: '',
    location: '',
    batch: '',
    degree: '',
    source: '',
    source_kind: '',
    company_tag: '',
    work_mode: '',
    ghost_filter: '',
    sort: 'newest',
    limit: 60,
  });

  useEffect(() => {
    api.facets().then(setFacets).catch(() => {});
    api.profile().then((p) => {
      const configured = hasConfiguredProfile(p.data);
      setHasProfile(configured);
      if (configured) {
        api.recommendations().then((r) => setRecs(r.data)).catch(() => {});
      } else {
        setRecs(null);
      }
    }).catch(() => setHasProfile(false));
    // Pull rich pool (up to 200 per slice) for High Pay, Best Roles, Top MNCs, Top Startups sections
    api.jobs({ limit: 200, sort: 'fit' }).then((r) => setAllPool(r.data)).catch(() => {});
    // In static mode, pull full catalogue too for accurate MNC/HighPay ranking
    if (import.meta.env.VITE_STATIC_MODE === 'true') {
      api.jobs({ limit: 1200, sort: 'fit' }).then((r) => setAllPool(r.data)).catch(() => {});
    }
  }, [refreshToken]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = setTimeout(() => {
      api
        .jobs(query)
        .then((res) => {
          if (!active) return;
          setJobs(res.data);
          setTotal(res.meta.total);
        })
        .finally(() => active && setLoading(false));
    }, 80);
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [query, refreshToken]);

  // Keep live typing synced directly into query.q so search ALWAYS responds immediately
  useEffect(() => {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    debounceRef.current = window.setTimeout(() => {
      const clean = searchInput.trim();
      setQuery((prev) => (prev.q === clean ? prev : { ...prev, q: clean }));
    }, 180);
    return () => {
      if (debounceRef.current) window.clearTimeout(debounceRef.current);
    };
  }, [searchInput]);

  function scrollToResults() {
    setTimeout(() => {
      resultsRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 60);
  }

  function runInstantSearch(e?: React.FormEvent) {
    if (e) e.preventDefault();
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    const clean = searchInput.trim();
    setAiNote(null);
    setActiveSection('all');
    setQuery((prev) => ({ ...prev, q: clean }));
    if (clean) scrollToResults();
  }

  function applyQuickChip(chip: { q?: string; work_mode?: string; role_type?: string; location?: string }) {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    setAiNote(null);
    setActiveSection('all');
    if (chip.q !== undefined) setSearchInput(chip.q);
    else setSearchInput('');
    setQuery((prev) => ({
      ...prev,
      q: chip.q || '',
      work_mode: chip.work_mode || '',
      role_type: chip.role_type || '',
      location: chip.location || '',
    }));
    scrollToResults();
  }

  async function handleAiSearch() {
    const text = searchInput.trim();
    if (!text) return;
    setAiParsing(true);
    setAiNote(null);
    try {
      const res = await api.aiSearch(text);
      const f = res.data.filters;
      const nextQ = typeof f.q === 'string' ? f.q : '';
      setQuery((prev) => ({
        ...prev,
        q: nextQ,
        domain: (f as { domain?: string }).domain || prev.domain,
        role_type: f.role_type || '',
        category: f.category || '',
        work_mode: f.work_mode || '',
        location: f.location || '',
        batch: f.batch || '',
      }));
      setAiNote(
        `Applied (${res.data.model}): ${[
          nextQ && `"${nextQ}"`,
          (f as { domain?: string }).domain,
          f.role_type,
          f.location,
          f.work_mode,
          f.batch && `Batch ${f.batch}`,
        ]
          .filter(Boolean)
          .join(' · ') || f.summary || text}`
      );
      scrollToResults();
    } catch {
      // Never leave search broken: fall back directly to live keyword filtering!
      setQuery((prev) => ({ ...prev, q: text }));
      setAiNote(`Searching directly for "${text}"`);
      scrollToResults();
    } finally {
      setAiParsing(false);
    }
  }

  async function handleShare(e: React.MouseEvent, job: Job) {
    e.stopPropagation();
    const res = await shareJob(job);
    setCopiedId(job.id);
    setToast(
      res === 'shared'
        ? `Shared ${job.company} — ${job.title}`
        : `Copied ${job.company} post in bold format!`
    );
    setTimeout(() => setCopiedId((cur) => (cur === job.id ? null : cur)), 1800);
    setTimeout(() => setToast(null), 2600);
  }

  async function toggleSave(e: React.MouseEvent, job: Job) {
    e.stopPropagation();
    if (job.application_stage) {
      await api.deleteApplication(job.id);
    } else {
      await api.upsertApplication(job.id, { stage: 'saved' });
    }
    const res = await api.jobs(query);
    setJobs(res.data);
    setTotal(res.meta.total);
    onChanged();
  }

  function resetFilters() {
    if (debounceRef.current) window.clearTimeout(debounceRef.current);
    setSearchInput('');
    setAiNote(null);
    setQuery({
      q: '',
      domain: '',
      role_type: '',
      category: '',
      location: '',
      batch: '',
      degree: '',
      source: '',
      source_kind: '',
      company_tag: '',
      work_mode: '',
      ghost_filter: '',
      sort: hasProfile ? 'fit' : 'newest',
      limit: 60,
    });
  }

  // Diverse company picker helper for curated sections
  const pickDiverse = (list: Job[], k = 4): Job[] => {
    const out: Job[] = [];
    const seen = new Set<string>();
    for (const j of list) {
      if (seen.has(j.company_slug)) continue;
      out.push(j);
      seen.add(j.company_slug);
      if (out.length >= k) return out;
    }
    for (const j of list) {
      if (!out.includes(j)) out.push(j);
      if (out.length >= k) break;
    }
    return out;
  };

  const curated = useMemo(() => {
    const cleanAll = allPool.filter((j) => j.ghost_signal?.level !== 'likely');
    const earlyOnly = cleanAll.filter(isEarlyCareerRole);
    const base = earlyOnly.length >= 12 ? earlyOnly : cleanAll;

    const highPayEarly = pickDiverse(
      [...base]
        .filter((j) => annualizeSalaryINR(j) > 0)
        .sort((a, b) => annualizeSalaryINR(b) - annualizeSalaryINR(a)),
      4
    );
    const bestRoles = pickDiverse(
      [...base].sort((a, b) => {
        const sA = (a.match.score ?? 50) + (a.is_direct_ats ? 10 : 0) + (a.stipend_label ? 6 : 0) - Math.min(20, a.age_days * 0.4);
        const sB = (b.match.score ?? 50) + (b.is_direct_ats ? 10 : 0) + (b.stipend_label ? 6 : 0) - Math.min(20, b.age_days * 0.4);
        return sB - sA;
      }),
      4
    );
    const topMncs = pickDiverse(
      base
        .filter(isTopMNC)
        .sort((a, b) => (b.match.score ?? 50) + (b.is_direct_ats ? 8 : 0) - a.age_days * 0.2 - ((a.match.score ?? 50) + (a.is_direct_ats ? 8 : 0) - b.age_days * 0.2)),
      4
    );
    const topStartups = pickDiverse(
      base
        .filter(isTopStartup)
        .sort((a, b) => (b.match.score ?? 50) + (b.stipend_label ? 6 : 0) - ((a.match.score ?? 50) + (a.stipend_label ? 6 : 0))),
      4
    );
    return { highPay: highPayEarly, bestRoles, topMncs, topStartups };
  }, [allPool]);

  const orderedPicks: { job: Job; tag: string; idx: string; tile: (typeof OBSIDIAN_TILES)[0] }[] = [];
  if (recs) {
    recs.it.forEach((job, i) =>
      orderedPicks.push({ job, tag: 'IT TRACK', idx: `0${i + 1}`, tile: OBSIDIAN_TILES[i] })
    );
    recs.non_it.forEach((job, i) =>
      orderedPicks.push({ job, tag: 'NON-IT', idx: `0${i + 4}`, tile: OBSIDIAN_TILES[i + 3] })
    );
  }

  const hasActiveFilter = Boolean(
    query.q ||
      query.domain ||
      query.role_type ||
      query.category ||
      query.location ||
      query.batch ||
      query.source ||
      query.company_tag ||
      query.work_mode ||
      query.ghost_filter
  );

  const SplitApplyShare = ({
    job,
    variant = 'dark',
    fullWidth = false,
  }: {
    job: Job;
    variant?: 'dark' | 'light';
    fullWidth?: boolean;
  }) => {
    const isCopied = copiedId === job.id;
    const isDark = variant === 'dark';
    return (
      <div
        className={`inline-flex items-stretch rounded-full overflow-hidden border ${
          isDark
            ? 'w-full bg-[#FFFEFA] border-white/10 text-[#141414]'
            : `${fullWidth ? 'w-full' : 'flex-1'} bg-[#1A442F] border-[#1A442F] text-[#FFFEFA]`
        }`}
        onClick={(e) => e.stopPropagation()}
      >
        <a
          href={job.url}
          target="_blank"
          rel="noreferrer"
          className={`flex-1 inline-flex items-center justify-center gap-1 font-bold transition whitespace-nowrap ${
            isDark
              ? 'py-2.5 px-3 text-xs hover:bg-[#E8F6EE]'
              : 'py-2.5 px-3.5 text-xs hover:bg-[#103020]'
          }`}
        >
          Apply Direct <ArrowUpRight className="w-3.5 h-3.5" />
        </a>
        <span className={isDark ? 'w-[1px] bg-[#141414]/15' : 'w-[1px] bg-white/20'} />
        <button
          onClick={(e) => handleShare(e, job)}
          className={`inline-flex items-center justify-center gap-1 px-3.5 font-bold text-xs transition shrink-0 ${
            isCopied
              ? 'bg-[#2FD47A] text-[#04140B]'
              : isDark
                ? 'hover:bg-[#E8F6EE] text-[#1A5D47]'
                : 'hover:bg-[#103020] text-[#A7F3D0]'
          }`}
          title="Share job (copies formatted bold post)"
        >
          {isCopied ? <Check className="w-3.5 h-3.5" /> : <Share2 className="w-3.5 h-3.5" />}
          <span>{isCopied ? 'Copied' : 'Share'}</span>
        </button>
      </div>
    );
  };

  const renderSectionRow = (
    key: SectionKey,
    title: string,
    subtitle: string,
    icon: React.ReactNode,
    items: Job[],
    accentBadge: string
  ) => {
    if (items.length === 0) return null;
    if (activeSection !== 'all' && activeSection !== key) return null;
    return (
      <div className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div className="flex items-center gap-3 min-w-0">
            <span className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${accentBadge}`}>
              {icon}
            </span>
            <div className="min-w-0">
              <h3 className="font-sans font-bold tracking-[-0.025em] text-xl text-[#141414]">
                {title}
              </h3>
              <p className="text-xs text-[#7A766E]">{subtitle}</p>
            </div>
          </div>
          <button
            onClick={() => {
              if (key === 'high_pay') setQuery((p) => ({ ...p, sort: 'salary' }));
              else if (key === 'best_roles') setQuery((p) => ({ ...p, sort: hasProfile ? 'fit' : 'newest' }));
              else if (key === 'top_mncs') setQuery((p) => ({ ...p, company_tag: 'Big Tech' }));
              else if (key === 'top_startups') setQuery((p) => ({ ...p, source: 'instahyre' }));
              scrollToResults();
            }}
            className="font-mono text-[11px] font-semibold text-[#1A5D47] hover:underline inline-flex items-center gap-1 shrink-0"
          >
            VIEW ALL <ArrowRight className="w-3 h-3" />
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {items.map((job) => {
            const loc = formatLocationShort(job);
            const wm = inferWorkMode(job);
            const exp = getExperienceDisplay(job);
            return (
              <article
                key={`${key}-${job.id}`}
                onClick={() => onSelectJob(job.id)}
                className="paper-card group rounded-[22px] p-5 cursor-pointer flex flex-col justify-between gap-4"
              >
                <div className="space-y-3">
                  {/* Top meta badges */}
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <DomainBadge domain={job.domain} />
                      <RoleBadge role={job.role_type} />
                      <WorkModeBadge mode={wm} />
                    </div>
                    {hasProfile && job.match.score !== null && (
                      <FitScoreBadge score={job.match.score} label={job.match.fit_label} />
                    )}
                  </div>

                  {/* Company & Title */}
                  <div>
                    <div className="text-[11px] font-bold text-[#1A5D47] truncate">{job.company}</div>
                    <h4 className="font-sans font-semibold text-[15px] leading-snug text-[#141414] group-hover:text-[#1A5D47] line-clamp-2 mt-0.5 min-h-[2.6em]">
                      {job.title}
                    </h4>
                  </div>

                  {/* Location + Pay + Age */}
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 font-mono text-[10px] text-[#5C5850]">
                    <span className="inline-flex items-center gap-1 min-w-0 max-w-full" title={loc.full}>
                      <MapPin className="w-3 h-3 text-[#1A5D47] shrink-0" />
                      <span className="truncate">{loc.primary}</span>
                      {loc.extra > 0 && (
                        <span className="px-1 py-0 rounded bg-[#F2EFE8] text-[#5C5850] font-semibold shrink-0">
                          +{loc.extra}
                        </span>
                      )}
                    </span>
                    {job.stipend_label && (
                      <span className="font-bold text-[#14533C] bg-[#E8F6EE] px-2 py-0.5 rounded-full">
                        {job.stipend_label}
                      </span>
                    )}
                    {exp.label && (
                      <span className={`font-semibold px-2 py-0.5 rounded-full ${
                        (exp.min ?? 0) >= 3
                          ? 'bg-rose-50 text-rose-700'
                          : 'bg-[#F2EFE8] text-[#4A4741]'
                      }`}>
                        {exp.label}
                      </span>
                    )}
                  </div>
                </div>

                {/* Source + Balanced Full-Width CTA */}
                <div className="pt-3 border-t border-dashed border-[#141414]/12 space-y-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <SourceBadge
                      source={job.source}
                      isDirect={job.is_direct_ats}
                      alsoSeenOn={job.also_seen_on}
                    />
                    <span className="font-mono text-[10px] text-[#8A867C] shrink-0">
                      {job.age_days === 0 ? 'TODAY' : `${job.age_days}D`}
                    </span>
                  </div>
                  <SplitApplyShare job={job} variant="light" fullWidth />
                </div>
              </article>
            );
          })}
        </div>
      </div>
    );
  };

  return (
    <div className="relative">
      {/* Instant Share Toast */}
      {toast && (
        <div className="fixed bottom-6 left-1/2 -translate-x-1/2 z-50 px-5 py-2.5 rounded-full bg-[#07140D] border border-[#2FD47A]/40 text-[#F4F1EA] text-xs font-semibold shadow-2xl flex items-center gap-2">
          <Check className="w-4 h-4 text-[#2FD47A]" />
          {toast}
        </div>
      )}

      {/* ===== 1. NIRVAHA AURORA HERO + FIXED WORKING GLASS COMPOSER ===== */}
      <section className="aurora-canvas relative overflow-hidden border-b border-[#1A5D47]/10">
        <svg
          viewBox="0 0 600 600"
          className="mandala-spin pointer-events-none select-none absolute -top-44 left-1/2 -translate-x-1/2 w-[680px] h-[680px] opacity-[0.11] text-[#1A5D47]"
          fill="none"
          aria-hidden="true"
        >
          <circle cx="300" cy="300" r="280" stroke="currentColor" strokeWidth="0.7" />
          <circle cx="300" cy="300" r="220" stroke="currentColor" strokeWidth="0.6" strokeDasharray="4 8" />
          <circle cx="300" cy="300" r="160" stroke="currentColor" strokeWidth="0.7" />
          <circle cx="300" cy="300" r="100" stroke="currentColor" strokeWidth="0.6" />
          {Array.from({ length: 12 }).map((_, i) => (
            <ellipse
              key={i}
              cx="300"
              cy="300"
              rx="240"
              ry="70"
              stroke="currentColor"
              strokeWidth="0.5"
              transform={`rotate(${i * 15} 300 300)`}
            />
          ))}
        </svg>

        <div className="relative z-10 max-w-[1160px] mx-auto px-5 sm:px-8 pt-12 pb-10 text-center space-y-5">
          <div className="inline-flex items-center gap-2.5 px-4 py-1.5 rounded-full bg-white/70 border border-[#1A5D47]/15 font-mono text-[11px] font-medium text-[#1A5D47] backdrop-blur-sm">
            <span className="w-1.5 h-1.5 rounded-full bg-[#2DC68F] shadow-[0_0_8px_#2DC68F]" />
            <span>
              {health?.open_jobs ?? 911} LIVE ROLES · {health?.distinct_sources ?? 22} SOURCES ·{' '}
              {health?.companies_enabled ?? 243} CAREER PAGES
            </span>
          </div>

          <h1 className="font-display font-light uppercase tracking-[0.06em] text-5xl sm:text-6xl lg:text-[74px] leading-[0.98] text-[#141414]">
            <span>Find Your </span>
            <span className="text-[#1A5D47]">Next Role</span>
          </h1>

          <p className="max-w-2xl mx-auto font-sans text-base sm:text-lg text-[#1A442F]/80 italic font-normal leading-relaxed">
            Every Indian internship, fresher &amp; graduate opening — pulled straight from
            LinkedIn, Indeed, Naukri, Internshala, Unstop &amp; {health?.companies_enabled ?? 23}+ official company portals.
          </p>

          {/* Glass Composer with Instant Form Submit + Clear + AI Filter */}
          <div className="max-w-3xl mx-auto pt-2">
            <form
              onSubmit={runInstantSearch}
              className="glass-composer rounded-[22px] p-2.5 flex flex-col sm:flex-row items-stretch sm:items-center gap-2"
            >
              <div className="flex items-center gap-1 bg-white/5 rounded-2xl p-1 shrink-0">
                {[
                  { k: '', l: 'All' },
                  { k: 'IT', l: 'IT' },
                  { k: 'Non-IT', l: 'Non-IT' },
                ].map((d) => (
                  <button
                    key={d.k}
                    type="button"
                    onClick={() => setQuery({ ...query, domain: d.k })}
                    className={`px-3 py-1.5 rounded-xl font-mono text-[11px] font-semibold transition ${
                      (query.domain || '') === d.k
                        ? 'bg-[#F6F4EE] text-[#141414]'
                        : 'text-[#F4F1EA]/65 hover:text-[#F4F1EA]'
                    }`}
                  >
                    {d.l}
                  </button>
                ))}
              </div>

              <div className="relative flex-1 flex items-center">
                <Search className="w-4 h-4 text-[#F4F1EA]/45 ml-2.5 shrink-0" />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder='Try "python", "remote", "marketing", "bengaluru"...'
                  aria-label="Search jobs"
                  className="w-full bg-transparent px-3 py-2 text-sm text-[#F4F1EA] placeholder:text-[#F4F1EA]/45 focus:outline-none"
                />
                {searchInput && (
                  <button
                    type="button"
                    onClick={() => {
                      if (debounceRef.current) window.clearTimeout(debounceRef.current);
                      setSearchInput('');
                      setAiNote(null);
                      setQuery((p) => ({ ...p, q: '' }));
                    }}
                    className="p-1 text-[#F4F1EA]/55 hover:text-white mr-1"
                    title="Clear search"
                  >
                    <X className="w-4 h-4" />
                  </button>
                )}
              </div>

              <div className="flex items-center gap-1.5 shrink-0">
                <button
                  type="submit"
                  className="px-4 py-2.5 rounded-[14px] bg-white/15 hover:bg-white/25 text-[#F4F1EA] font-semibold text-[13px] transition"
                >
                  Search
                </button>
                <button
                  type="button"
                  onClick={handleAiSearch}
                  disabled={aiParsing || !searchInput.trim()}
                  className="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-[14px] bg-[#2FD47A] hover:brightness-110 text-[#04140B] font-bold text-[13px] disabled:opacity-50 transition"
                >
                  <Sparkles className="w-4 h-4" />
                  {aiParsing ? 'Thinking...' : 'AI Filter'}
                </button>
              </div>
            </form>

            {/* Quick-Search Suggestion Chips */}
            <div className="mt-3 flex flex-wrap items-center justify-center gap-1.5">
              <span className="font-mono text-[10px] uppercase tracking-wider text-[#1A5D47]/70 mr-1">
                Try:
              </span>
              {[
                { label: 'Python', chip: { q: 'python' } },
                { label: 'Remote', chip: { work_mode: 'remote' } },
                { label: 'Hybrid', chip: { work_mode: 'hybrid' } },
                { label: 'Data Analyst', chip: { q: 'data analyst' } },
                { label: 'Marketing', chip: { q: 'marketing' } },
                { label: 'Bengaluru', chip: { location: 'Bengaluru' } },
                { label: 'Internships', chip: { role_type: 'internship' } },
              ].map((s) => (
                <button
                  key={s.label}
                  type="button"
                  onClick={() => applyQuickChip(s.chip)}
                  className="px-3 py-1 rounded-full bg-white/75 hover:bg-white border border-[#1A5D47]/15 hover:border-[#1A5D47] font-mono text-[10px] font-semibold text-[#1A442F] transition backdrop-blur-sm"
                >
                  {s.label}
                </button>
              ))}
            </div>

            {(aiNote || (hasActiveFilter && !loading)) && (
              <div className="mt-3 flex flex-wrap items-center justify-center gap-2">
                {aiNote && (
                  <span className="inline-flex items-center gap-2 px-4 py-1.5 rounded-full bg-[#1A442F] text-[#A7F3D0] font-mono text-[11px]">
                    <Sparkles className="w-3 h-3" /> {aiNote}
                  </span>
                )}
                {hasActiveFilter && !loading && (
                  <button
                    type="button"
                    onClick={scrollToResults}
                    className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-white border border-[#1A5D47]/30 text-[#14533C] font-mono text-[11px] font-bold shadow-sm hover:bg-[#E8F6EE] transition"
                  >
                    {total} MATCHING {total === 1 ? 'ROLE' : 'ROLES'} ↓
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* ===== 2. OBSIDIAN RADIAL TOP 5 PICKS (SHOWN ONLY WHEN PROFILE IS SET & NOT SEARCHING) ===== */}
      {!hasActiveFilter && (hasProfile && orderedPicks.length > 0 ? (
        <section className="bg-[#050505] text-[#F4F1EA] py-14 px-5 sm:px-8 border-y border-white/10">
          <div className="max-w-[1380px] mx-auto space-y-8">
            <div className="flex flex-wrap items-end justify-between gap-4">
              <div>
                <div className="font-mono text-[11px] tracking-[0.2em] uppercase text-[#2FD47A] mb-2">
                  PERSONALIZED FOR YOUR PROFILE · 3 IT + 2 NON-IT
                </div>
                <h2 className="font-sans font-light tracking-[-0.045em] text-3xl sm:text-5xl leading-[0.98]">
                  Today’s five{' '}
                  <span className="text-[#F4F1EA]/45">strongest matches.</span>
                </h2>
              </div>
              <div className="flex items-center gap-3">
                <span className="font-mono text-[11px] text-[#F4F1EA]/55">
                  {recs?.counts.it_total ?? 0} IT · {recs?.counts.non_it_total ?? 0} NON-IT
                </span>
                <button
                  onClick={onGoProfile}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-full border border-white/20 text-[12px] font-medium text-[#F4F1EA] hover:bg-white/10 transition"
                >
                  Edit Profile <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
              {orderedPicks.map(({ job, tag, idx, tile }) => (
                <article
                  key={job.id}
                  onClick={() => onSelectJob(job.id)}
                  className={`${tile.cls} group rounded-[22px] p-5 flex flex-col justify-between min-h-[265px] cursor-pointer transition-transform duration-500 ease-[cubic-bezier(.22,1,.36,1)] hover:-translate-y-1.5`}
                >
                  <div className="space-y-4">
                    <div className="flex items-center justify-between">
                      <span
                        className="font-mono text-[11px] font-semibold tracking-[0.14em]"
                        style={{ color: tile.accent }}
                      >
                        {idx} / {tag}
                      </span>
                      <span className="font-mono text-[11px] font-bold text-[#F4F1EA] px-2 py-0.5 rounded-full bg-white/10">
                        {job.match.score}%
                      </span>
                    </div>

                    <div>
                      <div className="text-[12px] text-[#F4F1EA]/60 font-medium truncate">
                        {job.company}
                      </div>
                      <h3 className="font-sans font-normal tracking-[-0.03em] text-[22px] leading-[1.12] text-[#F4F1EA] mt-1 line-clamp-3">
                        {job.title}
                      </h3>
                    </div>
                  </div>

                  <div className="pt-5 space-y-3">
                    <div className="flex items-center justify-between font-mono text-[11px]">
                      <span className="text-[#F4F1EA]/55 truncate max-w-[130px]">
                        {job.stipend_label || (job.locations || ['India'])[0]}
                      </span>
                      <span className="uppercase text-[#F4F1EA]/45">{job.source}</span>
                    </div>
                    <SplitApplyShare job={job} variant="dark" />
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>
      ) : (
        <section className="max-w-[1380px] mx-auto px-5 sm:px-8 pt-8">
          <div className="rounded-[22px] bg-[#07140D] text-[#F4F1EA] border border-[#2FD47A]/25 px-6 py-5 flex flex-wrap items-center justify-between gap-4 shadow-lg">
            <div className="flex items-start gap-3.5 min-w-0">
              <div className="w-10 h-10 rounded-xl bg-[#2FD47A]/15 text-[#2FD47A] flex items-center justify-center shrink-0">
                <UserCheck className="w-5 h-5" />
              </div>
              <div>
                <div className="text-sm sm:text-base font-bold text-white">
                  Update your profile for personalized Top 5 matches (3 IT + 2 Non-IT)
                </div>
                <p className="text-xs text-[#F4F1EA]/70 mt-0.5 flex items-center gap-1.5 flex-wrap">
                  <ShieldCheck className="w-3.5 h-3.5 text-[#2FD47A] shrink-0" />
                  <span>
                    Privacy first: your profile, resume &amp; optional API keys stay strictly inside <strong>your own browser</strong> — never stored in our database.
                  </span>
                </p>
              </div>
            </div>
            <button
              onClick={onGoProfile}
              className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-full bg-[#2FD47A] hover:brightness-110 text-[#04140B] text-xs font-extrabold transition shrink-0"
            >
              Update Profile <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        </section>
      ))}

      {/* ===== 3. CURATED SECTIONS: HIDDEN DURING ACTIVE SEARCH SO RESULTS APPEAR IMMEDIATELY ===== */}
      {!hasActiveFilter && allPool.length > 0 && (
        <section className="max-w-[1380px] mx-auto px-5 sm:px-8 pt-12 space-y-10">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#141414]/10 pb-4">
            <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#1A5D47] font-semibold">
              CURATED COLLECTIONS
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                { key: 'all', label: 'All Sections' },
                { key: 'high_pay', label: 'High Pay' },
                { key: 'best_roles', label: 'Best Roles' },
                { key: 'top_mncs', label: 'Top MNCs' },
                { key: 'top_startups', label: 'Top Startups' },
              ].map((t) => (
                <button
                  key={t.key}
                  onClick={() => setActiveSection(t.key as SectionKey | 'all')}
                  className={`px-3.5 py-1.5 rounded-full font-mono text-[11px] font-semibold transition ${
                    activeSection === t.key
                      ? 'bg-[#1A442F] text-[#F6F4EE]'
                      : 'bg-[#FFFEFA] border border-[#141414]/12 text-[#4A4741] hover:border-[#1A5D47]'
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>
          </div>

          {renderSectionRow(
            'high_pay',
            'High Pay Opportunities',
            'Highest disclosed INR CTC & monthly stipends across IT and Non-IT',
            <IndianRupee className="w-4 h-4 text-[#14533C]" />,
            curated.highPay,
            'bg-[#E8F6EE] border border-[#B6E0C6]'
          )}

          {renderSectionRow(
            'best_roles',
            'Best Roles Right Now',
            'Top Fit Score × Verified Direct ATS × Fresh postings',
            <Award className="w-4 h-4 text-[#14533C]" />,
            curated.bestRoles,
            'bg-[#F0FAF4] border border-[#C6E5D3]'
          )}

          {renderSectionRow(
            'top_mncs',
            'Top MNCs Hiring',
            'Google, Microsoft, Amazon, Adobe, PayPal, Nvidia, Goldman Sachs, Airbus & more',
            <Building2 className="w-4 h-4 text-[#1D3557]" />,
            curated.topMncs,
            'bg-[#EEF3F8] border border-[#CBD8E6]'
          )}

          {renderSectionRow(
            'top_startups',
            'Top Startups & High-Growth',
            'PayTM, Juspay, CloudSEK, Enterpret, Certa, Quadeye & Instahyre startups',
            <Rocket className="w-4 h-4 text-[#6B4E08]" />,
            curated.topStartups,
            'bg-[#FDF4DE] border border-[#E7CFA0]'
          )}
        </section>
      )}

      {/* ===== 4. FULL FILTERABLE JOB CATALOGUE ===== */}
      <section ref={resultsRef} className="max-w-[1380px] mx-auto px-5 sm:px-8 pt-14 pb-6 space-y-6 scroll-mt-24">
        <div className="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-[#141414]/10">
          <div className="flex flex-wrap items-center gap-1.5">
            {ROLE_TABS.map((t) => (
              <button
                key={t.key}
                onClick={() => setQuery({ ...query, role_type: t.key })}
                className={`px-4 py-1.5 rounded-full text-[12px] font-semibold transition ${
                  (query.role_type || '') === t.key
                    ? 'bg-[#141414] text-[#F6F4EE]'
                    : 'bg-transparent text-[#4A4741] border border-[#141414]/15 hover:border-[#1A5D47]'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <select
              value={query.work_mode || ''}
              onChange={(e) => setQuery({ ...query, work_mode: e.target.value })}
              className="px-3.5 py-1.5 rounded-full border border-[#141414]/15 bg-[#FFFEFA] text-xs font-semibold text-[#141414] focus:outline-none"
            >
              <option value="">Work Mode: All</option>
              <option value="remote">Remote</option>
              <option value="hybrid">Hybrid</option>
              <option value="onsite">Onsite</option>
            </select>

            <select
              value={query.sort || (hasProfile ? 'fit' : 'newest')}
              onChange={(e) => setQuery({ ...query, sort: e.target.value })}
              className="px-3.5 py-1.5 rounded-full border border-[#141414]/15 bg-[#FFFEFA] text-xs font-semibold text-[#141414] focus:outline-none"
            >
              <option value="newest">Sort: Newest</option>
              <option value="fit">{hasProfile ? 'Sort: Best Fit' : 'Sort: Best Fit (set profile)'}</option>
              <option value="salary">Sort: Highest Pay</option>
              <option value="trust">Sort: Most Trusted</option>
            </select>

            <button
              onClick={() => setFiltersOpen(!filtersOpen)}
              className={`inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full border text-xs font-semibold transition ${
                filtersOpen
                  ? 'bg-[#1A442F] text-[#F6F4EE] border-[#1A442F]'
                  : 'bg-[#FFFEFA] text-[#141414] border-[#141414]/15 hover:border-[#1A5D47]'
              }`}
            >
              <SlidersHorizontal className="w-3.5 h-3.5" />
              Filters
            </button>
          </div>
        </div>

        {filtersOpen && facets && (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 p-4 rounded-2xl bg-[#FFFEFA] border border-[#141414]/10">
            <select
              value={query.source || ''}
              onChange={(e) => setQuery({ ...query, source: e.target.value, source_kind: '' })}
              className="px-3 py-2 rounded-xl border border-[#141414]/10 bg-[#FBF9F3] text-xs font-medium"
            >
              <option value="">All Platforms</option>
              {facets.sources.map(([s, cnt]) => (
                <option key={s} value={s}>
                  {s.toUpperCase()} ({cnt})
                </option>
              ))}
            </select>

            <select
              value={query.category || ''}
              onChange={(e) => setQuery({ ...query, category: e.target.value })}
              className="px-3 py-2 rounded-xl border border-[#141414]/10 bg-[#FBF9F3] text-xs font-medium"
            >
              <option value="">All Categories</option>
              {facets.categories.map(([k, cnt]) => (
                <option key={k} value={k}>
                  {CATEGORY_LABELS[k] || k} ({cnt})
                </option>
              ))}
            </select>

            <select
              value={query.location || ''}
              onChange={(e) => setQuery({ ...query, location: e.target.value })}
              className="px-3 py-2 rounded-xl border border-[#141414]/10 bg-[#FBF9F3] text-xs font-medium"
            >
              <option value="">All Cities</option>
              {facets.cities.map(([c, cnt]) => (
                <option key={c} value={c}>
                  {c} ({cnt})
                </option>
              ))}
            </select>

            <select
              value={query.batch || ''}
              onChange={(e) => setQuery({ ...query, batch: e.target.value })}
              className="px-3 py-2 rounded-xl border border-[#141414]/10 bg-[#FBF9F3] text-xs font-medium"
            >
              <option value="">All Batches</option>
              {facets.batches.map(([b, cnt]) => (
                <option key={b} value={b}>
                  Batch {b} ({cnt})
                </option>
              ))}
            </select>

            <select
              value={query.company_tag || ''}
              onChange={(e) => setQuery({ ...query, company_tag: e.target.value })}
              className="px-3 py-2 rounded-xl border border-[#141414]/10 bg-[#FBF9F3] text-xs font-medium"
            >
              <option value="">All Sectors</option>
              {facets.company_tags.map(([tag, cnt]) => (
                <option key={tag} value={tag}>
                  {tag} ({cnt})
                </option>
              ))}
            </select>

            <select
              value={query.ghost_filter || ''}
              onChange={(e) => setQuery({ ...query, ghost_filter: e.target.value })}
              className="px-3 py-2 rounded-xl border border-[#141414]/10 bg-[#FBF9F3] text-xs font-medium"
            >
              <option value="">Trust: All</option>
              <option value="clean">Verified Only</option>
              <option value="warned">Check Age / Risk</option>
            </select>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-[11px] font-semibold text-[#5C5850]">
              {loading ? 'SEARCHING...' : `SHOWING ${jobs.length} OF ${total} OPEN ROLES`}
            </span>
            {query.q && (
              <button
                onClick={() => {
                  setSearchInput('');
                  setQuery((p) => ({ ...p, q: '' }));
                }}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#1A442F] text-[#F4F1EA] font-mono text-[10px] font-semibold"
              >
                &ldquo;{query.q}&rdquo; <X className="w-3 h-3" />
              </button>
            )}
            {query.domain && (
              <button
                onClick={() => setQuery((p) => ({ ...p, domain: '' }))}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#E8F6EE] text-[#14533C] font-mono text-[10px] font-semibold"
              >
                {query.domain} <X className="w-3 h-3" />
              </button>
            )}
            {query.work_mode && (
              <button
                onClick={() => setQuery((p) => ({ ...p, work_mode: '' }))}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#EEF3F8] text-[#1D3557] font-mono text-[10px] font-semibold uppercase"
              >
                {query.work_mode} <X className="w-3 h-3" />
              </button>
            )}
            {query.location && (
              <button
                onClick={() => setQuery((p) => ({ ...p, location: '' }))}
                className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full bg-[#F2EFE8] text-[#141414] font-mono text-[10px] font-semibold"
              >
                {query.location} <X className="w-3 h-3" />
              </button>
            )}
          </div>
          {hasActiveFilter && (
            <button onClick={resetFilters} className="font-mono text-[11px] text-[#1A5D47] font-bold hover:underline">
              RESET ALL FILTERS
            </button>
          )}
        </div>

        {loading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <div
                key={i}
                className="h-52 rounded-[22px] bg-[#FFFEFA] border border-[#141414]/10 animate-pulse"
              />
            ))}
          </div>
        ) : jobs.length === 0 ? (
          <div className="rounded-[24px] bg-[#FFFEFA] border border-dashed border-[#141414]/20 p-16 text-center space-y-3">
            <div className="font-display text-3xl text-[#141414]">No matching roles found</div>
            <p className="text-sm text-[#5C5850]">
              Try a broader keyword or reset your filters to view all {health?.open_jobs ?? 911} live roles.
            </p>
            <button
              onClick={resetFilters}
              className="px-5 py-2 rounded-full bg-[#1A442F] text-white text-xs font-bold"
            >
              Reset Filters
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {jobs.map((job) => {
              const loc = formatLocationShort(job);
              const wm = inferWorkMode(job);
              const exp = getExperienceDisplay(job);
              return (
                <article
                  key={job.id}
                  onClick={() => onSelectJob(job.id)}
                  className="paper-card group rounded-[22px] p-6 cursor-pointer flex flex-col justify-between gap-4"
                >
                  <div className="space-y-3.5">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <DomainBadge domain={job.domain} />
                        <RoleBadge role={job.role_type} />
                        <WorkModeBadge mode={wm} />
                      </div>
                      {hasProfile && job.match.score !== null && (
                        <FitScoreBadge score={job.match.score} label={job.match.fit_label} />
                      )}
                    </div>

                    <div>
                      <div className="font-sans text-[12px] font-semibold text-[#1A5D47] truncate">
                        {job.company}
                        {job.company_tag ? (
                          <span className="text-[#8A867C] font-normal"> · {job.company_tag}</span>
                        ) : null}
                      </div>
                      <h3 className="font-sans font-semibold tracking-[-0.02em] text-[18px] leading-[1.25] text-[#141414] group-hover:text-[#1A5D47] transition mt-1 line-clamp-2 min-h-[2.5em]">
                        {job.title}
                      </h3>
                    </div>

                    <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 font-mono text-[11px] text-[#5C5850]">
                      <span className="inline-flex items-center gap-1 max-w-[180px]" title={loc.full}>
                        <MapPin className="w-3 h-3 text-[#1A5D47] shrink-0" />
                        <span className="truncate">{loc.primary}</span>
                        {loc.extra > 0 && (
                          <span className="px-1.5 py-0 rounded bg-[#F2EFE8] text-[#5C5850] text-[10px] font-semibold shrink-0">
                            +{loc.extra}
                          </span>
                        )}
                      </span>
                      {job.stipend_label && (
                        <span className="font-bold text-[#14533C] bg-[#E8F6EE] px-2 py-0.5 rounded-full">
                          {job.stipend_label}
                        </span>
                      )}
                      {exp.label && (
                        <span className={`font-semibold px-2 py-0.5 rounded-full ${
                          (exp.min ?? 0) >= 3
                            ? 'bg-rose-50 text-rose-700'
                            : 'bg-[#F2EFE8] text-[#4A4741]'
                        }`}>
                          {exp.label}
                        </span>
                      )}
                      {job.eligible_batches.length > 0 && (
                        <span className="inline-flex items-center gap-1">
                          <GraduationCap className="w-3 h-3" />
                          {job.eligible_batches.join('/')}
                        </span>
                      )}
                      <span className="inline-flex items-center gap-1 text-[#8A867C]">
                        <Clock className="w-3 h-3" />
                        {job.age_days === 0 ? 'TODAY' : `${job.age_days}D`}
                      </span>
                    </div>

                    {job.skills.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {job.skills.slice(0, 4).map((s) => {
                          const matched = hasProfile && job.match.matched_skills.includes(s);
                          return (
                            <span
                              key={s}
                              className={`px-2 py-0.5 rounded-md font-mono text-[10px] ${
                                matched
                                  ? 'bg-[#E6F5EC] text-[#14533C] font-semibold'
                                  : 'bg-[#F4F1EA] text-[#5C5850]'
                              }`}
                            >
                              {matched ? '✓ ' : ''}
                              {s}
                            </span>
                          );
                        })}
                      </div>
                    )}
                  </div>

                  <div className="pt-3.5 border-t border-dashed border-[#141414]/15 space-y-2.5">
                    <div className="flex items-center justify-between gap-2 flex-wrap">
                      <SourceBadge
                        source={job.source}
                        isDirect={job.is_direct_ats}
                        alsoSeenOn={job.also_seen_on}
                      />
                      <GhostBadge signal={job.ghost_signal} />
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        onClick={(e) => toggleSave(e, job)}
                        className={`p-2.5 rounded-full border transition shrink-0 ${
                          job.application_stage
                            ? 'bg-[#E8F6EE] border-[#2DC68F] text-[#14533C]'
                            : 'border-[#141414]/15 text-[#5C5850] hover:border-[#1A5D47]'
                        }`}
                        title={job.application_stage ? `Saved (${job.application_stage})` : 'Save role'}
                      >
                        {job.application_stage ? (
                          <BookmarkCheck className="w-4 h-4" />
                        ) : (
                          <Bookmark className="w-4 h-4" />
                        )}
                      </button>
                      <SplitApplyShare job={job} variant="light" fullWidth />
                    </div>
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
