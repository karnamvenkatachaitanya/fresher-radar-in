import React, { useCallback, useEffect, useState } from 'react';
import { CalendarClock, Menu, RefreshCw, X } from 'lucide-react';
import { api } from './services/api';
import type { HealthSummary } from './types';
import DiscoverView from './components/DiscoverView';
import InsightsView from './components/InsightsView';
import JobDrawer from './components/JobDrawer';
import ProfileView from './components/ProfileView';
import ScraperView from './components/ScraperView';
import TrackerView from './components/TrackerView';

type Tab = 'discover' | 'tracker' | 'profile' | 'scraper' | 'insights';

const NAV_ITEMS: { key: Tab; label: string }[] = [
  { key: 'discover', label: 'DISCOVER' },
  { key: 'tracker', label: 'TRACKER' },
  { key: 'profile', label: 'PROFILE' },
  { key: 'scraper', label: 'SOURCES' },
  { key: 'insights', label: 'INSIGHTS' },
];

export default function App() {
  const [tab, setTab] = useState<Tab>('discover');
  const [health, setHealth] = useState<HealthSummary | null>(null);
  const [selectedJobId, setSelectedJobId] = useState<string | null>(null);
  const [refreshToken, setRefreshToken] = useState(0);
  const [mobileMenu, setMobileMenu] = useState(false);

  const loadHealth = useCallback(() => {
    api.health().then(setHealth).catch(() => {});
  }, []);

  const triggerRefresh = useCallback(() => {
    setRefreshToken((n) => n + 1);
    loadHealth();
  }, [loadHealth]);

  useEffect(() => {
    loadHealth();
    const id = setInterval(loadHealth, 10000);
    return () => clearInterval(id);
  }, [loadHealth]);

  return (
    <div className="min-h-screen flex flex-col">
      {/* Nirvaha + Studlyf Translucent Mint-Paper Sticky Navbar */}
      <header
        className="sticky top-0 z-40 h-[72px] border-b border-[#1A5D47]/10"
        style={{
          background:
            'linear-gradient(90deg, rgba(232,246,238,0.86) 0%, rgba(246,252,248,0.88) 50%, rgba(246,244,238,0.88) 100%)',
          backdropFilter: 'blur(14px)',
          WebkitBackdropFilter: 'blur(14px)',
        }}
      >
        <div className="max-w-[1380px] mx-auto h-full px-5 sm:px-8 flex items-center justify-between gap-6">
          {/* Minimalist geometric brand mark */}
          <button
            onClick={() => setTab('discover')}
            className="flex items-center gap-2.5 group shrink-0"
          >
            <span className="w-8 h-8 rounded-full bg-[#141414] flex items-center justify-center shadow-[0_6px_20px_rgba(26,93,71,0.22)]">
              <span className="w-2.5 h-2.5 rounded-full bg-[#2FD47A] shadow-[0_0_10px_#2FD47A]" />
            </span>
            <span className="flex items-baseline gap-1.5">
              <span className="font-sans font-extrabold tracking-[-0.04em] text-[19px] text-[#141414]">
                FresherRadar
              </span>
              <span className="font-mono text-[10px] font-bold tracking-widest uppercase text-[#1A5D47]">
                IN
              </span>
            </span>
          </button>

          {/* Centered Editorial Uppercase Links (Nirvaha style) */}
          <nav className="hidden md:flex items-center gap-7">
            {NAV_ITEMS.map((item) => {
              const active = tab === item.key;
              const badge =
                item.key === 'discover'
                  ? health?.open_jobs
                  : item.key === 'tracker' && health?.tracked_applications
                    ? health.tracked_applications
                    : item.key === 'scraper'
                      ? health?.distinct_sources
                      : undefined;
              return (
                <button
                  key={item.key}
                  onClick={() => setTab(item.key)}
                  className={`relative py-2 text-[12px] font-semibold tracking-[0.14em] transition-colors flex items-center gap-1.5 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#2DC68F] rounded-sm ${
                    active ? 'text-[#141414]' : 'text-[#5C5850] hover:text-[#1A5D47]'
                  }`}
                >
                  <span>{item.label}</span>
                  {badge !== undefined && badge > 0 && (
                    <span className="font-mono text-[10px] text-[#1A5D47]/80 font-semibold">
                      {badge}
                    </span>
                  )}
                  {active && (
                    <span className="absolute inset-x-0 -bottom-[2px] h-[2px] rounded-full bg-[#1A5D47]" />
                  )}
                </button>
              );
            })}
          </nav>

          {/* Right Pill Action / Live 12h Pulse */}
          <div className="flex items-center gap-3 shrink-0">
            {health?.active_scrape?.running ? (
              <span className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#141414] text-[#2FD47A] font-mono text-[11px] font-semibold">
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                {health.active_scrape.done ?? 0}/{health.active_scrape.total ?? 0}
              </span>
            ) : (
              <button
                onClick={() => setTab('scraper')}
                className="hidden sm:inline-flex items-center gap-2 px-4 py-2 rounded-full bg-[#1A442F] hover:bg-[#113122] text-[#F6F4EE] text-[12px] font-semibold tracking-wide transition shadow-[0_10px_24px_-10px_rgba(26,68,47,0.55)]"
                title={health?.scheduler?.schedule_label || '12-Hour Scheduler'}
              >
                <CalendarClock className="w-3.5 h-3.5 text-[#2FD47A]" />
                <span className="font-mono text-[11px]">
                  {health?.scheduler?.next_run_ist
                    ? health.scheduler.next_run_ist.replace('2026-', '').slice(6)
                    : '11 AM / PM IST'}
                </span>
              </button>
            )}
            <button
              onClick={() => setMobileMenu(!mobileMenu)}
              className="md:hidden p-2 rounded-full border border-[#141414]/15 text-[#141414]"
            >
              {mobileMenu ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Nav Dropdown */}
        {mobileMenu && (
          <div className="md:hidden px-5 py-3 bg-[#F6FCF8] border-b border-[#1A5D47]/15 flex flex-col gap-1 shadow-lg">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.key}
                onClick={() => {
                  setTab(item.key);
                  setMobileMenu(false);
                }}
                className={`text-left px-3 py-2.5 rounded-xl text-xs font-bold tracking-[0.14em] ${
                  tab === item.key ? 'bg-[#1A442F] text-[#F6F4EE]' : 'text-[#4A4741]'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        )}
      </header>

      {/* Main Content */}
      <main className="flex-1 w-full">
        {tab === 'discover' && (
          <DiscoverView
            health={health}
            refreshToken={refreshToken}
            onSelectJob={setSelectedJobId}
            onChanged={triggerRefresh}
            onGoSources={() => setTab('scraper')}
            onGoProfile={() => setTab('profile')}
          />
        )}
        {tab !== 'discover' && (
          <div className="max-w-[1380px] mx-auto px-5 sm:px-8 py-10">
            {tab === 'tracker' && (
              <TrackerView
                refreshToken={refreshToken}
                onSelectJob={setSelectedJobId}
                onChanged={triggerRefresh}
              />
            )}
            {tab === 'profile' && <ProfileView onSaved={triggerRefresh} />}
            {tab === 'scraper' && (
              <ScraperView health={health} onRefreshGlobal={triggerRefresh} />
            )}
            {tab === 'insights' && <InsightsView refreshToken={refreshToken} />}
          </div>
        )}
      </main>

      {/* Studlyf-inspired Deep Obsidian Minimal Footer */}
      <footer className="bg-[#050505] text-[#F4F1EA]/70 mt-16">
        <div className="max-w-[1380px] mx-auto px-5 sm:px-8 py-8 flex flex-wrap items-center justify-between gap-4 text-xs">
          <div className="flex items-center gap-3">
            <span className="font-sans font-extrabold text-[#F4F1EA] tracking-[-0.03em] text-sm">
              FresherRadar IN
            </span>
            <span className="font-mono text-[10px] text-[#2FD47A] uppercase tracking-widest">
              · {health?.companies_enabled ?? 243} Official Pages · {health?.distinct_sources ?? 22} Sources
            </span>
          </div>
          <div className="font-mono text-[11px] text-[#F4F1EA]/50">
            {import.meta.env.VITE_STATIC_MODE === 'true'
              ? 'Auto-updated 11:00 AM & 11:00 PM IST · Profiles stay private in your browser'
              : 'Auto-scrapes 11:00 AM & 11:00 PM IST · Local AI powered by Ollama / Groq'}
          </div>
        </div>
      </footer>

      {/* Slide-over Job Detail Drawer */}
      <JobDrawer
        jobId={selectedJobId}
        onClose={() => setSelectedJobId(null)}
        onChanged={triggerRefresh}
        onGoProfile={() => {
          setSelectedJobId(null);
          setTab('profile');
        }}
      />
    </div>
  );
}
