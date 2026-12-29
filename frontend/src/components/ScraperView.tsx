import React, { useEffect, useState } from 'react';
import {
  Activity,
  Bot,
  CalendarClock,
  CheckCircle2,
  ExternalLink,
  Globe,
  Link2,
  Play,
  Plus,
  RefreshCw,
  Search,
  Server,
  Terminal,
  Trash2,
  XCircle,
} from 'lucide-react';
import { api } from '../services/api';
import type {
  CompanyRow,
  CustomSource,
  HealthSummary,
  OllamaStatus,
  SchedulerStatus,
  ScrapeRun,
} from '../types';
import { DomainBadge } from './badges';

interface ScraperViewProps {
  health: HealthSummary | null;
  onRefreshGlobal: () => void;
}

const SCRAPE_GROUPS = [
  {
    key: 'internshala',
    title: 'Internshala (IT + Non-IT)',
    desc: 'CS, Web, Data, Marketing, Finance, HR & Sales internships + fresher jobs.',
    speed: '~10–25s',
    accent: 'border-[#141414]/12 bg-[#FBF9F3]',
  },
  {
    key: 'jobspy_all',
    title: 'LinkedIn + Indeed + Naukri + Glassdoor',
    desc: 'Multi-board JobSpy scraper pulling both IT and Non-IT early-career openings.',
    speed: '~45–90s',
    accent: 'border-[#141414]/12 bg-[#F6FCF8]',
  },
  {
    key: 'startups',
    title: 'Startups & Remote (Instahyre + Remotive)',
    desc: 'Indian product startups (Instahyre) plus India/Worldwide remote roles.',
    speed: '~10–25s',
    accent: 'border-[#141414]/12 bg-[#F3FAF6]',
  },
  {
    key: 'unstop',
    title: 'Unstop Public API',
    desc: 'Student internships, fresher jobs & off-campus challenges with stipends.',
    speed: '~5–10s',
    accent: 'border-[#141414]/12 bg-[#F7F5EE]',
  },
  {
    key: 'fast_ats',
    title: 'Fast Direct ATS (100+ Start/MNC)',
    desc: 'Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Keka, Zoho & Freshteam.',
    speed: '~20–40s',
    accent: 'border-[#B6E0C6] bg-[#E8F6EE]/40',
  },
  {
    key: 'custom',
    title: 'Big Tech Custom Portals',
    desc: 'Google, Amazon, Apple, Atlassian, AMD, Barclays, Goldman Sachs, Juspay, Quadeye.',
    speed: '~20–35s',
    accent: 'border-[#E5D09D] bg-[#FDF8EC]',
  },
];

export default function ScraperView({ health, onRefreshGlobal }: ScraperViewProps) {
  const [runs, setRuns] = useState<ScrapeRun[]>([]);
  const [companies, setCompanies] = useState<CompanyRow[]>([]);
  const [customSources, setCustomSources] = useState<CustomSource[]>([]);
  const [scheduler, setScheduler] = useState<SchedulerStatus | null>(null);
  const [ollama, setOllama] = useState<OllamaStatus | null>(null);
  const [searchCo, setSearchCo] = useState('');
  const [onlyEnabled, setOnlyEnabled] = useState(true);
  const [starting, setStarting] = useState<string | null>(null);
  const [customQuery, setCustomQuery] = useState(
    'software engineer intern, software engineer fresher, marketing intern, finance hr intern'
  );
  const [customLocation, setCustomLocation] = useState('India');
  const [resultsWanted, setResultsWanted] = useState(15);
  const [actionBanner, setActionBanner] = useState<{ type: 'ok' | 'info' | 'err'; text: string; linkUrl?: string; linkLabel?: string } | null>(null);
  const isStatic = import.meta.env.VITE_STATIC_MODE === 'true';

  // Add Custom Career Page form
  const [newName, setNewName] = useState('');
  const [newUrl, setNewUrl] = useState('');
  const [newTag, setNewTag] = useState('MNC');
  const [newDomain, setNewDomain] = useState<'IT' | 'Non-IT'>('IT');
  const [newAts, setNewAts] = useState('auto');
  const [formMsg, setFormMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [scrapingId, setScrapingId] = useState<number | null>(null);

  async function loadAll() {
    const [r, c, cs, sc, ai] = await Promise.all([
      api.scrapeRuns(),
      api.companies(onlyEnabled),
      api.customSources(),
      api.schedulerStatus(),
      api.aiStatus().catch(() => ({ data: null })),
    ]);
    setRuns(r.data);
    setCompanies(c.data);
    setCustomSources(cs.data);
    setScheduler(sc.data);
    if (ai.data) setOllama(ai.data);
  }

  useEffect(() => {
    loadAll();
  }, [onlyEnabled]);

  useEffect(() => {
    const isRunning = health?.active_scrape?.running || runs.some((r) => r.status === 'running');
    if (!isRunning) return;
    const id = setInterval(() => {
      loadAll();
      onRefreshGlobal();
    }, 2000);
    return () => clearInterval(id);
  }, [health?.active_scrape?.running, runs]);

  async function trigger(group: string) {
    setStarting(group);
    setActionBanner(null);
    try {
      const queries = customQuery
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);
      const res = await api.triggerScrape(group, {
        unstopPages: 2,
        queries: queries.length ? queries : undefined,
        resultsWanted,
        location: customLocation || 'India',
      });
      if (!res.data.started) {
        setActionBanner({
          type: 'info',
          text:
            res.data.reason ||
            'Could not start scrape right now. Try again shortly.',
          linkUrl: isStatic
            ? 'https://github.com/karnamvenkatachaitanya/fresher-radar-in/actions/workflows/scrape.yml'
            : undefined,
          linkLabel: isStatic ? 'Open GitHub Actions → Run Workflow' : undefined,
        });
      } else {
        setActionBanner({
          type: 'ok',
          text: `Started '${group}' scrape! Live progress & logs are streaming below.`,
        });
      }
      await loadAll();
      onRefreshGlobal();
    } catch (err) {
      setActionBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Failed to start scrape.',
      });
    } finally {
      setStarting(null);
    }
  }

  async function handleToggleScheduler() {
    if (!scheduler) return;
    setActionBanner(null);
    const res = await api.toggleScheduler(!scheduler.enabled);
    setScheduler(res.data);
    if (isStatic) {
      setActionBanner({
        type: 'info',
        text: 'Schedule runs on GitHub Actions at 11:00 AM & 11:00 PM IST. Manage or trigger it directly in GitHub Actions.',
        linkUrl: 'https://github.com/karnamvenkatachaitanya/fresher-radar-in/actions/workflows/scrape.yml',
        linkLabel: 'Open GitHub Actions',
      });
    }
    onRefreshGlobal();
  }

  async function handleRunScheduledNow() {
    setActionBanner(null);
    setStarting('scheduled_all');
    try {
      const res = await api.runSchedulerNow();
      if (!res.data.started) {
        setActionBanner({
          type: 'info',
          text:
            res.data.reason ||
            'Static hosting has no backend server. Auto-scrapes run every 12h (11 AM & 11 PM IST) via GitHub Actions.',
          linkUrl: isStatic
            ? 'https://github.com/karnamvenkatachaitanya/fresher-radar-in/actions/workflows/scrape.yml'
            : undefined,
          linkLabel: isStatic ? 'Trigger Fresh Scrape on GitHub Actions' : undefined,
        });
      } else {
        setActionBanner({
          type: 'ok',
          text: 'Full 12-hour IT + Non-IT scrape cycle started! Watch live logs below.',
        });
      }
      await loadAll();
      onRefreshGlobal();
    } catch (err) {
      setActionBanner({
        type: 'err',
        text: err instanceof Error ? err.message : 'Could not trigger full scrape cycle.',
      });
    } finally {
      setStarting(null);
    }
  }

  function buildSubmissionIssueUrl(name: string, url: string, domain: 'IT' | 'Non-IT', tag: string): string {
    const title = `[Career Page] ${name.trim()}`;
    const body = [
      `Company: ${name.trim()}`,
      `URL: ${url.trim()}`,
      `Domain: ${domain}`,
      `Sector: ${tag.trim() || 'Community'}`,
      '',
      'Submitted from FresherRadar IN (auto-verified by GitHub Actions Career Page Agent).',
    ].join('\n');
    const params = new URLSearchParams({
      title,
      body,
      labels: 'career-page-submission',
    });
    return `https://github.com/karnamvenkatachaitanya/fresher-radar-in/issues/new?${params.toString()}`;
  }

  async function handleAddCustom(e: React.FormEvent) {
    e.preventDefault();
    setFormMsg(null);
    const submittedName = newName.trim();
    const submittedUrl = newUrl.trim();
    const submittedDomain = newDomain;
    const submittedTag = newTag.trim() || 'Community';
    try {
      const created = await api.addCustomSource({
        name: submittedName,
        url: submittedUrl,
        tag: submittedTag,
        domain: submittedDomain,
        ats_hint: newAts,
      });
      setNewName('');
      setNewUrl('');

      if (isStatic) {
        const issueUrl = buildSubmissionIssueUrl(submittedName, submittedUrl, submittedDomain, submittedTag);
        setFormMsg({
          type: 'ok',
          text: `Saved "${created.data.name}" locally (${created.data.detected_ats}). Click "Verify & Submit to Database" below — our automated agent verifies if it is a real career page (skips if not) and adds it to our shared 12-hour scraper!`,
        });
        setActionBanner({
          type: 'info',
          text: `Ready to verify "${submittedName}" for everyone in our database? Our agent automatically checks if the URL is a real career page before adding it.`,
          linkUrl: issueUrl,
          linkLabel: 'Verify & Submit to Shared DB',
        });
        await loadAll();
        onRefreshGlobal();
        return;
      }

      setFormMsg({
        type: 'ok',
        text: `Verified & added "${created.data.name}" (detected: ${created.data.detected_ats}). Scraping now...`,
      });
      await loadAll();
      setScrapingId(created.data.id);
      const scrapeRes = await api.scrapeCustomSource(created.data.id);
      setFormMsg({
        type: 'ok',
        text: `Scraped "${created.data.name}" via ${scrapeRes.data.mode}: ${scrapeRes.data.fetched} found (${scrapeRes.data.new_jobs} new).`,
      });
      await loadAll();
      onRefreshGlobal();
    } catch (err) {
      setFormMsg({
        type: 'err',
        text: err instanceof Error ? err.message : 'Failed to verify career page.',
      });
    } finally {
      setScrapingId(null);
    }
  }

  async function handleScrapeOne(id: number, name: string) {
    setScrapingId(id);
    setFormMsg(null);
    try {
      const res = await api.scrapeCustomSource(id);
      setFormMsg({
        type: 'ok',
        text: `Scraped "${name}" (${res.data.mode}): ${res.data.fetched} found, ${res.data.new_jobs} new, ${res.data.deduped_jobs} deduped.`,
      });
      await loadAll();
      onRefreshGlobal();
    } catch (err) {
      setFormMsg({ type: 'err', text: err instanceof Error ? err.message : 'Scrape failed.' });
      await loadAll();
    } finally {
      setScrapingId(null);
    }
  }

  async function handleDeleteCustom(id: number) {
    await api.deleteCustomSource(id);
    await loadAll();
    onRefreshGlobal();
  }

  const latestRun = runs[0];
  const runningNow = Boolean(health?.active_scrape?.running || latestRun?.status === 'running');
  const filteredCompanies = companies.filter((c) => {
    const q = searchCo.trim().toLowerCase();
    if (!q) return true;
    return (
      c.name.toLowerCase().includes(q) ||
      c.ats.toLowerCase().includes(q) ||
      (c.tag || '').toLowerCase().includes(q)
    );
  });

  return (
    <div className="space-y-6">
      {actionBanner && (
        <div
          className={`px-4 py-3 rounded-[16px] border text-xs sm:text-sm font-medium flex flex-wrap items-center justify-between gap-3 ${
            actionBanner.type === 'ok'
              ? 'bg-[#E8F6EE] border-[#B6E0C6] text-[#14533C]'
              : actionBanner.type === 'info'
                ? 'bg-[#FDF4DE] border-[#E7CFA0] text-[#6B4E08]'
                : 'bg-[#FDECE9] border-[#F2C5BC] text-[#A12B1C]'
          }`}
        >
          <span>{actionBanner.text}</span>
          {actionBanner.linkUrl && (
            <a
              href={actionBanner.linkUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-[#1A442F] text-[#FFFEFA] text-xs font-bold hover:bg-[#103020] transition shrink-0"
            >
              {actionBanner.linkLabel || 'Open Link'} <ExternalLink className="w-3.5 h-3.5" />
            </a>
          )}
        </div>
      )}

      {/* Row 1: Public Freshness Banner OR Admin Scheduler + Ollama Status */}
      {isStatic ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 bg-gradient-to-br from-[#07140D] to-[#0E261B] text-white rounded-[22px] p-6 shadow-md flex flex-col justify-between gap-4">
            <div className="space-y-1.5">
              <div className="inline-flex items-center gap-1.5 font-mono text-[11px] font-bold uppercase tracking-wider text-[#2FD47A]">
                <CalendarClock className="w-4 h-4" /> Public Career Portal Directory
              </div>
              <h2 className="text-xl font-extrabold">
                Updated Twice Daily · 11:00 AM &amp; 11:00 PM IST
              </h2>
              <p className="text-xs text-slate-300 leading-relaxed">
                Aggregating verified IT &amp; Non-IT internships, fresher openings, and graduate roles directly from official company career pages, Unstop, Internshala, LinkedIn, Indeed, Naukri, Glassdoor, and Instahyre.
              </p>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-white/10 text-xs">
              <div className="text-slate-300 font-mono text-[11px]">
                <strong className="text-[#2FD47A]">{health?.open_jobs ?? 0}</strong> live roles ·{' '}
                <strong className="text-white">{health?.distinct_sources ?? 0}</strong> platforms ·{' '}
                <strong className="text-white">{health?.companies_enabled ?? 0}</strong> company boards
              </div>
              <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#2FD47A]/15 text-[#2FD47A] font-mono text-[11px] font-bold border border-[#2FD47A]/30">
                ● Live · Free Forever
              </span>
            </div>
          </div>

          <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-6 flex flex-col justify-between gap-3">
            <div className="space-y-2">
              <div className="w-10 h-10 rounded-xl bg-[#E8F6EE] text-[#1A5D47] flex items-center justify-center">
                <Bot className="w-5 h-5" />
              </div>
              <div className="text-sm font-bold text-[#141414]">Private Client-Side Profile</div>
              <p className="text-xs text-[#5C5850] leading-relaxed">
                Your resume, skills, saved jobs, and tracker stay strictly in <strong>your own browser</strong> — zero login required and zero data shared with anyone else.
              </p>
            </div>
            <div className="font-mono text-[10px] text-[#1A5D47] font-semibold uppercase tracking-wider">
              Optional BYOK AI Keys inside Profile
            </div>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <div className="lg:col-span-2 bg-gradient-to-br from-[#07140D] to-[#0E261B] text-white rounded-[22px] p-5 shadow-md flex flex-col justify-between gap-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="space-y-1">
                <div className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-[#2FD47A]">
                  <CalendarClock className="w-4 h-4" /> Automated 12-Hour Trigger
                </div>
                <h2 className="text-lg font-extrabold">
                  11:00 AM &amp; 11:00 PM IST Daily
                </h2>
                <p className="text-xs text-slate-300">
                  Automatically scrapes IT &amp; Non-IT roles from Unstop, Internshala, LinkedIn, Indeed, Naukri, Startups, Direct ATS, and all your custom career pages.
                </p>
              </div>
              <button
                onClick={handleToggleScheduler}
                className={`px-3.5 py-1.5 rounded-full text-xs font-bold border transition ${
                  scheduler?.enabled
                    ? 'bg-[#2DC68F]/20 text-emerald-300 border-emerald-400/40'
                    : 'bg-[#4A4741] text-slate-300 border-slate-600'
                }`}
              >
                {scheduler?.enabled ? '● Auto-Run ON' : '○ Auto-Run PAUSED'}
              </button>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-white/10 text-xs">
              <div className="space-x-4 text-slate-300">
                <span>
                  Next Run:{' '}
                  <strong className="text-white">{scheduler?.next_run_ist || 'Calculating...'}</strong>
                </span>
                {scheduler?.last_run_at && (
                  <span>
                    Last: <strong className="text-emerald-300">{scheduler.last_run_at}</strong>
                  </span>
                )}
              </div>
              <button
                onClick={handleRunScheduledNow}
                disabled={runningNow}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white text-[#141414] font-bold hover:bg-emerald-400 disabled:opacity-50 transition"
              >
                <Play className="w-3.5 h-3.5" /> Run Full Cycle Now
              </button>
            </div>
          </div>

          <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-5 flex flex-col justify-between gap-3">
            <div className="flex items-center gap-3">
              <div
                className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${
                  ollama?.available ? 'bg-[#E8F6EE] text-[#1A5D47]' : 'bg-slate-100 text-slate-400'
                }`}
              >
                <Bot className="w-5 h-5" />
              </div>
              <div>
                <div className="text-sm font-bold text-[#141414]">Local Ollama AI</div>
                <div className="text-xs font-semibold text-[#14533C]">
                  {ollama?.available ? `Active · ${ollama.recommended_model}` : 'Offline'}
                </div>
              </div>
            </div>
            <div className="text-xs text-[#5C5850] space-y-1">
              {ollama?.available ? (
                <>
                  <div>Models: {ollama.models.join(', ')}</div>
                  {ollama.embed_model && <div className="text-[#7A766E]">Embed: {ollama.embed_model}</div>}
                </>
              ) : (
                <div>Run `ollama serve` to enable local AI Search &amp; Career Coach.</div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Row 2: Add Your Own Career Page (Available in BOTH Public & Local Mode) */}
      <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 shadow-sm p-5 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div>
            <h3 className="text-base font-bold text-[#141414] flex items-center gap-2">
              <Link2 className="w-4 h-4 text-[#1A5D47]" /> Add a Career Page
            </h3>
            <p className="text-xs text-[#7A766E]">
              {isStatic
                ? 'Paste any company career page or ATS link. Our automated verification agent checks if it is a real career page (skips non-career links automatically) and adds verified pages to our shared database scraped every 12 hours.'
                : 'Paste ANY company’s career portal URL. Our verification agent checks if it is a real career page, auto-detects Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Keka, Zoho, or Freshteam — or scrapes JSON-LD / HTML job links automatically!'}
            </p>
          </div>
          {isStatic && (
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-[#E8F6EE] text-[#14533C] font-mono text-[10px] font-bold shrink-0">
              ● Agent Auto-Verified
            </span>
          )}
        </div>

        <form onSubmit={handleAddCustom} className="grid grid-cols-1 md:grid-cols-12 gap-2.5">
          <input
            type="text"
            required
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            placeholder="Company Name (e.g. Razorpay)"
            className="md:col-span-3 px-3 py-2 rounded-xl border border-[#141414]/12 text-xs focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
          />
          <input
            type="url"
            required
            value={newUrl}
            onChange={(e) => setNewUrl(e.target.value)}
            placeholder="https://company.com/careers or Greenhouse/Lever URL"
            className="md:col-span-4 px-3 py-2 rounded-xl border border-[#141414]/12 text-xs focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
          />
          <select
            value={newDomain}
            onChange={(e) => setNewDomain(e.target.value as 'IT' | 'Non-IT')}
            className="md:col-span-2 px-2.5 py-2 rounded-xl border border-[#141414]/12 text-xs bg-white font-medium"
          >
            <option value="IT">Domain: IT</option>
            <option value="Non-IT">Domain: Non-IT</option>
          </select>
          <input
            type="text"
            value={newTag}
            onChange={(e) => setNewTag(e.target.value)}
            placeholder="Sector (MNC / Startup)"
            className="md:col-span-1 px-2.5 py-2 rounded-xl border border-[#141414]/12 text-xs"
          />
          <button
            type="submit"
            disabled={scrapingId !== null}
            className="md:col-span-2 inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl bg-[#1A442F] text-white text-xs font-bold hover:bg-[#103020] disabled:opacity-50 transition"
          >
            <Plus className="w-4 h-4" /> {isStatic ? 'Verify & Add' : 'Add & Scrape'}
          </button>
        </form>

        {formMsg && (
          <div
            className={`px-3.5 py-2 rounded-xl text-xs font-medium border ${
              formMsg.type === 'ok'
                ? 'bg-[#E8F6EE] border-[#B6E0C6] text-emerald-800'
                : 'bg-rose-50 border-rose-200 text-rose-700'
            }`}
          >
            {formMsg.text}
          </div>
        )}

        {customSources.length > 0 && (
          <div className="divide-y divide-slate-100 border border-[#141414]/12 rounded-xl overflow-hidden">
            {customSources.map((src) => (
              <div
                key={src.id}
                className="px-4 py-3 flex flex-wrap items-center justify-between gap-3 bg-[#F6F4EE]/50 hover:bg-white transition"
              >
                <div className="min-w-0 space-y-0.5">
                  <div className="flex items-center gap-2 flex-wrap">
                    <span className="text-sm font-bold text-[#141414]">{src.name}</span>
                    <DomainBadge domain={src.domain} />
                    <span className="px-1.5 py-0.5 rounded bg-slate-200/80 text-[10px] font-bold font-mono text-[#3D3A34]">
                      {src.detected_ats || 'auto'}
                    </span>
                    <span className="text-[11px] font-semibold text-[#14533C]">
                      {src.last_count} roles
                    </span>
                  </div>
                  <a
                    href={src.url}
                    target="_blank"
                    rel="noreferrer"
                    className="text-xs text-[#7A766E] hover:text-[#1A5D47] truncate block max-w-lg"
                  >
                    {src.url}
                  </a>
                  {src.last_error && (
                    <div className="text-[11px] text-rose-600">{src.last_error}</div>
                  )}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {isStatic ? (
                    <a
                      href={buildSubmissionIssueUrl(src.name, src.url, src.domain, src.tag || 'Community')}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#1A442F] text-white text-xs font-semibold hover:bg-[#103020] transition"
                    >
                      <ExternalLink className="w-3 h-3" /> Submit for Auto-Verify
                    </a>
                  ) : (
                    <button
                      onClick={() => handleScrapeOne(src.id, src.name)}
                      disabled={scrapingId === src.id}
                      className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#0B120E] text-white text-xs font-semibold hover:bg-[#1A442F] disabled:opacity-50 transition"
                    >
                      {scrapingId === src.id ? (
                        <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                      ) : (
                        <Play className="w-3 h-3" />
                      )}
                      Scrape
                    </button>
                  )}
                  <button
                    onClick={() => handleDeleteCustom(src.id)}
                    className="p-1.5 rounded-lg border border-[#141414]/12 text-slate-400 hover:text-rose-600 hover:border-rose-200"
                    title="Remove custom page"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Row 3: Manual Multi-Source Scrape Triggers (local mode only) */}
      {!isStatic && (
      <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 shadow-sm p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div>
            <h3 className="text-base font-bold text-[#141414] flex items-center gap-2">
              <Server className="w-4 h-4 text-[#1A5D47]" /> Run Individual Sources
            </h3>
            <p className="text-xs text-[#7A766E]">
              Trigger any board or ATS group on demand with custom IT &amp; Non-IT search queries.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={customQuery}
              onChange={(e) => setCustomQuery(e.target.value)}
              placeholder="Comma-separated queries..."
              className="w-64 sm:w-80 px-3 py-1.5 rounded-lg border border-[#141414]/12 text-xs"
            />
            <input
              type="text"
              value={customLocation}
              onChange={(e) => setCustomLocation(e.target.value)}
              className="w-24 px-2.5 py-1.5 rounded-lg border border-[#141414]/12 text-xs"
            />
            <input
              type="number"
              min={5}
              max={50}
              value={resultsWanted}
              onChange={(e) => setResultsWanted(Math.min(50, Math.max(5, Number(e.target.value) || 15)))}
              className="w-16 px-2 py-1.5 rounded-lg border border-[#141414]/12 text-xs"
              title="Max results per query"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          {SCRAPE_GROUPS.map((g) => (
            <div
              key={g.key}
              className={`rounded-xl border p-4 flex flex-col justify-between gap-3 ${g.accent}`}
            >
              <div>
                <div className="flex items-start justify-between gap-2 mb-1">
                  <span className="text-sm font-bold text-[#141414] leading-snug">{g.title}</span>
                  <span className="text-[10px] font-bold bg-white/90 px-1.5 py-0.5 rounded text-[#5C5850] shrink-0">
                    {g.speed}
                  </span>
                </div>
                <p className="text-xs text-[#5C5850] leading-relaxed">{g.desc}</p>
              </div>
              <button
                onClick={() => trigger(g.key)}
                disabled={runningNow || starting !== null}
                className="w-full inline-flex items-center justify-center gap-1.5 px-3 py-2 rounded-lg bg-white border border-[#141414]/12 text-xs font-bold text-[#1E1D1A] hover:bg-[#0B120E] hover:text-white disabled:opacity-50 transition"
              >
                {runningNow && latestRun?.group_name === g.key ? (
                  <>
                    <RefreshCw className="w-3.5 h-3.5 animate-spin" /> Running...
                  </>
                ) : (
                  <>
                    <Play className="w-3.5 h-3.5" /> Scrape Now
                  </>
                )}
              </button>
            </div>
          ))}
        </div>
      </div>
      )}

      {/* Live Terminal Console (local mode only) */}
      {!isStatic && latestRun && (
        <div className="bg-[#050505] rounded-[22px] border border-slate-800 p-5 text-slate-100 space-y-3">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <div className="flex items-center gap-2">
              <Terminal className="w-4 h-4 text-[#2FD47A]" />
              <span className="text-sm font-bold">
                Run #{latestRun.id} · {latestRun.group_name}
              </span>
              <span
                className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                  latestRun.status === 'running'
                    ? 'bg-[#C9A24B]/20 text-amber-300'
                    : 'bg-[#2DC68F]/20 text-emerald-300'
                }`}
              >
                {latestRun.status}
              </span>
            </div>
            <div className="text-xs text-slate-400 tabular-nums">
              {latestRun.companies_done}/{latestRun.companies_total} ·{' '}
              <span className="text-emerald-300">{latestRun.new_jobs} new</span> ·{' '}
              <span className="text-sky-300">{latestRun.updated_jobs} upd</span> ·{' '}
              <span className="text-indigo-300">{latestRun.deduped_jobs} dedup</span> ·{' '}
              <span className="text-rose-300">{latestRun.errors_count} err</span>
            </div>
          </div>
          {latestRun.companies_total > 0 && (
            <div className="h-1.5 bg-[#2F2D28] rounded-full overflow-hidden">
              <div
                className="h-full bg-[#2DC68F] transition-all duration-300"
                style={{
                  width: `${Math.min(100, (latestRun.companies_done / latestRun.companies_total) * 100)}%`,
                }}
              />
            </div>
          )}
          <div className="bg-black/40 rounded-xl p-3 font-mono text-[11px] max-h-48 overflow-y-auto space-y-1 scrollbar-thin">
            {(latestRun.logs || []).map((line, i) => (
              <div key={i} className={line.includes('FAILED') ? 'text-rose-300' : 'text-slate-300'}>
                {line}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* 270+ Built-in MNC & Startup ATS Registry */}
      <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 shadow-sm overflow-hidden">
        <div className="p-4 border-b border-[#141414]/12 flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-base font-bold text-[#141414] flex items-center gap-2">
            <Activity className="w-4 h-4 text-emerald-600" /> Built-In MNC &amp; Startup Career Pages ({filteredCompanies.length})
          </h3>
          <div className="flex items-center gap-3">
            <label className="text-xs text-[#5C5850] inline-flex items-center gap-1.5 cursor-pointer">
              <input
                type="checkbox"
                checked={onlyEnabled}
                onChange={(e) => setOnlyEnabled(e.target.checked)}
                className="rounded border-slate-300"
              />
              Enabled only
            </label>
            <div className="relative">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchCo}
                onChange={(e) => setSearchCo(e.target.value)}
                placeholder="Search company or ATS..."
                className="pl-8 pr-3 py-1.5 rounded-lg border border-[#141414]/12 text-xs"
              />
            </div>
          </div>
        </div>

        <div className="overflow-x-auto max-h-[420px] scrollbar-thin">
          <table className="w-full text-xs text-left">
            <thead className="bg-[#F6F4EE] text-[#7A766E] uppercase tracking-wide sticky top-0 border-b border-[#141414]/12">
              <tr>
                <th className="px-4 py-2.5">Company</th>
                <th className="px-4 py-2.5">Sector</th>
                <th className="px-4 py-2.5">ATS</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Open</th>
                <th className="px-4 py-2.5">Careers</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredCompanies.map((c) => {
                const st = c.health_status || 'unknown';
                return (
                  <tr key={c.slug} className="hover:bg-[#F6F4EE]">
                    <td className="px-4 py-2.5 font-semibold text-[#141414]">{c.name}</td>
                    <td className="px-4 py-2.5 text-[#5C5850]">{c.tag || '—'}</td>
                    <td className="px-4 py-2.5">
                      <span className="px-2 py-0.5 rounded bg-slate-100 font-mono text-[11px] text-[#3D3A34]">
                        {c.ats}
                      </span>
                    </td>
                    <td className="px-4 py-2.5">
                      {st === 'ok' ? (
                        <span className="inline-flex items-center gap-1 text-[#14533C] font-semibold">
                          <CheckCircle2 className="w-3.5 h-3.5" /> Healthy
                        </span>
                      ) : st === 'error' ? (
                        <span className="inline-flex items-center gap-1 text-rose-700 font-semibold" title={c.last_error || ''}>
                          <XCircle className="w-3.5 h-3.5" /> Error ({c.consecutive_failures})
                        </span>
                      ) : st === 'empty' ? (
                        <span className="text-[#7A766E]">0 roles</span>
                      ) : (
                        <span className="text-slate-400">{c.enabled ? 'Ready' : 'Disabled'}</span>
                      )}
                    </td>
                    <td className="px-4 py-2.5 text-right font-bold tabular-nums">{c.open_jobs}</td>
                    <td className="px-4 py-2.5">
                      {c.careers_url ? (
                        <a
                          href={c.careers_url}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-[#1A5D47] hover:underline"
                        >
                          <Globe className="w-3 h-3" /> Open <ExternalLink className="w-2.5 h-2.5" />
                        </a>
                      ) : (
                        '—'
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
