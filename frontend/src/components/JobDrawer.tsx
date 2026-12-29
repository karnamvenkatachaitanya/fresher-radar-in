import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Bookmark,
  Bot,
  Briefcase,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  Flag,
  GraduationCap,
  IndianRupee,
  MapPin,
  Share2,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import { getExperienceDisplay, inferWorkMode, shareJob } from '../services/shareFormatter';
import type { AIAdvice, ApplicationStage, Job } from '../types';
import { CATEGORY_LABELS, FitScoreBadge, GhostBadge, RoleBadge, SourceBadge, WorkModeBadge } from './badges';
import RoleOverview from './RoleOverview';

interface JobDrawerProps {
  jobId: string | null;
  onClose: () => void;
  onChanged: () => void;
  onGoProfile?: () => void;
}

const STAGES: { value: ApplicationStage; label: string }[] = [
  { value: 'saved', label: 'Saved' },
  { value: 'applied', label: 'Applied' },
  { value: 'oa', label: 'OA / Test' },
  { value: 'interview', label: 'Interview' },
  { value: 'offer', label: 'Offer' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'ghosted', label: 'Ghosted' },
];

export default function JobDrawer({ jobId, onClose, onChanged, onGoProfile }: JobDrawerProps) {
  const [job, setJob] = useState<Job | null>(null);
  const [loading, setLoading] = useState(false);
  const [stage, setStage] = useState<ApplicationStage>('saved');
  const [notes, setNotes] = useState('');
  const [saving, setSaving] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [aiAdvice, setAiAdvice] = useState<{ model: string; advice: AIAdvice } | null>(null);
  const [aiLoading, setAiLoading] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!jobId) {
      setJob(null);
      return;
    }
    setLoading(true);
    setFeedback(null);
    setAiAdvice(null);
    setAiError(null);
    api
      .jobDetail(jobId)
      .then((res) => {
        setJob(res.data);
        setStage(res.data.application?.stage || 'saved');
        setNotes(res.data.application?.notes || '');
      })
      .finally(() => setLoading(false));
  }, [jobId]);

  if (!jobId) return null;

  async function saveTracking(nextStage: ApplicationStage) {
    if (!job) return;
    setSaving(true);
    try {
      await api.upsertApplication(job.id, { stage: nextStage, notes });
      setStage(nextStage);
      setFeedback(`Saved to Tracker as "${nextStage.toUpperCase()}".`);
      const refreshed = await api.jobDetail(job.id);
      setJob(refreshed.data);
      onChanged();
    } finally {
      setSaving(false);
    }
  }

  async function handleAskAi() {
    if (!job) return;
    setAiLoading(true);
    setAiError(null);
    try {
      const res = await api.aiAdvise(job.id);
      setAiAdvice(res.data);
    } catch (err) {
      setAiError(err instanceof Error ? err.message : 'AI Career Coach unavailable');
    } finally {
      setAiLoading(false);
    }
  }

  async function handleReportGhost() {
    if (!job) return;
    const res = await api.reportGhost(job.id, 'Flagged via job inspector: no response / stale posting');
    setJob({ ...job, ghost_signal: res.data.ghost_signal });
    setFeedback('Ghost report recorded. Requires 2 distinct reporters to elevate to Likely Ghost.');
    onChanged();
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-[#0B120E]/40 backdrop-blur-[2px]">
      <div className="w-full max-w-2xl bg-white h-full shadow-2xl flex flex-col overflow-hidden animate-in slide-in-from-right">
        {/* Header */}
        <div className="px-6 py-4 border-b border-[#141414]/12 flex items-start justify-between gap-4 bg-[#F6F4EE]/80">
          <div className="min-w-0">
            {job && (
              <>
                <div className="flex items-center gap-2 flex-wrap mb-1.5">
                  <span className="text-sm font-semibold text-[#1A5D47]">{job.company}</span>
                  {job.company_tag && (
                    <span className="text-xs px-2 py-0.5 rounded bg-slate-200/80 text-[#3D3A34] font-medium">
                      {job.company_tag}
                    </span>
                  )}
                  <RoleBadge role={job.role_type} />
                </div>
                <h2 className="text-xl font-bold text-[#141414] leading-snug">{job.title}</h2>
              </>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-lg text-[#7A766E] hover:bg-slate-200/70 hover:text-[#1E1D1A] transition"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-6 py-5 space-y-6 scrollbar-thin">
          {loading || !job ? (
            <div className="py-16 text-center text-[#7A766E]">Loading role intelligence...</div>
          ) : (
            <>
              {/* Quick stats */}
              <div className="flex items-center gap-2 flex-wrap">
                {job.match.score !== null && (
                  <FitScoreBadge score={job.match.score} label={job.match.fit_label} />
                )}
                <WorkModeBadge mode={inferWorkMode(job)} />
                <GhostBadge signal={job.ghost_signal} />
                <SourceBadge source={job.source} isDirect={job.is_direct_ats} alsoSeenOn={job.also_seen_on} />
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-sm">
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <MapPin className="w-3.5 h-3.5" /> Location
                  </div>
                  <div className="font-medium text-[#1E1D1A] truncate" title={job.locations.join('; ')}>
                    {job.locations.join(', ') || 'India'}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <IndianRupee className="w-3.5 h-3.5" /> Stipend / CTC
                  </div>
                  <div className="font-semibold text-[#14533C]">
                    {job.stipend_label || 'Not disclosed'}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <Clock className="w-3.5 h-3.5" /> Posted Age
                  </div>
                  <div className="font-medium text-[#1E1D1A]">
                    {job.age_days === 0 ? 'Today' : job.age_days === 1 ? '1 day ago' : `${job.age_days} days ago`}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <GraduationCap className="w-3.5 h-3.5" /> Degree
                  </div>
                  <div className="font-medium text-[#1E1D1A] truncate" title={job.degree_label || 'Any'}>
                    {job.degree_label || 'Open / Unspecified'}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <Calendar className="w-3.5 h-3.5" /> Batch / Duration
                  </div>
                  <div className="font-medium text-[#1E1D1A]">
                    {job.eligible_batches.length ? job.eligible_batches.join(', ') : 'Any'}
                    {job.duration_months ? ` · ${job.duration_months} mo` : ''}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <Briefcase className="w-3.5 h-3.5" /> Experience
                  </div>
                  <div className={`font-semibold ${(getExperienceDisplay(job).min ?? 0) >= 3 ? 'text-rose-700' : 'text-[#1E1D1A]'}`}>
                    {getExperienceDisplay(job).label || 'Not specified'}
                  </div>
                </div>
                <div className="p-3 rounded-xl bg-[#F6F4EE] border border-[#141414]/10">
                  <div className="text-xs text-[#7A766E] flex items-center gap-1 mb-0.5">
                    <Briefcase className="w-3.5 h-3.5" /> Category
                  </div>
                  <div className="font-medium text-[#1E1D1A]">
                    {CATEGORY_LABELS[job.category] || job.category}
                  </div>
                </div>
              </div>

              {feedback && (
                <div className="px-4 py-2.5 rounded-lg bg-[#E8F6EE] border border-[#B6E0C6] text-sm text-emerald-800 flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  {feedback}
                </div>
              )}

              {/* Match Breakdown — hidden fake score when no profile is configured */}
              {job.match.score === null ? (
                <div className="p-4 rounded-xl bg-[#07140D] text-[#F4F1EA] border border-[#2FD47A]/25 flex flex-wrap items-center justify-between gap-3">
                  <div className="space-y-0.5 min-w-0">
                    <div className="text-xs font-bold text-[#2FD47A] uppercase tracking-wider font-mono">
                      Personalized Fit Score Locked
                    </div>
                    <p className="text-xs text-[#F4F1EA]/75">
                      Set your skills, degree, or batch inside <strong>Profile</strong> (stored only in your browser) to unlock your exact match %.
                    </p>
                  </div>
                  {onGoProfile && (
                    <button
                      onClick={onGoProfile}
                      className="px-4 py-1.5 rounded-full bg-[#2FD47A] text-[#04140B] text-xs font-bold hover:brightness-110 transition shrink-0"
                    >
                      Update Profile →
                    </button>
                  )}
                </div>
              ) : (
                <div className="p-4 rounded-xl border border-[#D6ECE0] bg-[#F0FAF4] space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="text-sm font-bold text-[#141414]">
                      Deterministic Fit Analysis — {job.match.fit_label}
                    </h3>
                    <span className="text-lg font-extrabold text-[#1A5D47]">
                      {job.match.score}%
                    </span>
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-3 gap-2.5">
                    {Object.entries(job.match.breakdown || {}).map(([key, item]) => (
                      <div key={key} className="bg-white rounded-lg p-2 border border-[#141414]/10">
                        <div className="flex justify-between text-[11px] font-medium text-[#5C5850] mb-1">
                          <span className="capitalize">{key.replace('_', ' ')}</span>
                          <span>
                            {item.score}/{item.max}
                          </span>
                        </div>
                        <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#1A442F] rounded-full"
                            style={{ width: `${Math.min(100, (item.score / item.max) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                  {(job.match.matched_skills.length > 0 || job.match.missing_skills.length > 0) && (
                    <div className="pt-1 space-y-2">
                      {job.match.matched_skills.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-semibold text-[#14533C] mr-1">Matched:</span>
                          {job.match.matched_skills.map((s) => (
                            <span
                              key={s}
                              className="px-2 py-0.5 rounded-md text-xs font-medium bg-emerald-100 text-emerald-800"
                            >
                              ✓ {s}
                            </span>
                          ))}
                        </div>
                      )}
                      {job.match.missing_skills.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="text-xs font-semibold text-amber-700 mr-1">Skill Gaps:</span>
                          {job.match.missing_skills.map((s) => (
                            <span
                              key={s}
                              className="px-2 py-0.5 rounded-md text-xs font-medium bg-amber-100 text-amber-900"
                            >
                              + {s}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}

              {/* AI Career Coach */}
              <div className="p-4 rounded-xl border border-[#B6E0C6] bg-gradient-to-br from-[#E8F6EE] to-white space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-[#141414] flex items-center gap-1.5">
                    <Bot className="w-4 h-4 text-[#1A5D47]" />
                    AI Career Coach
                  </h3>
                  <button
                    onClick={handleAskAi}
                    disabled={aiLoading}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#1A442F] text-white text-xs font-semibold hover:bg-[#103020] disabled:opacity-50 transition"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    {aiLoading ? 'Analyzing...' : aiAdvice ? 'Refresh Advice' : 'Get AI Advice'}
                  </button>
                </div>
                {aiError && (
                  <div className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                    {aiError}
                  </div>
                )}
                {aiAdvice ? (
                  <div className="space-y-2.5 text-xs">
                    <div className="text-[11px] font-semibold text-[#1A5D47]">
                      Powered by local model: {aiAdvice.model}
                    </div>
                    <p className="text-[#1E1D1A] font-medium bg-white rounded-lg p-2.5 border border-[#D6ECE0]">
                      {aiAdvice.advice.verdict}
                    </p>
                    {aiAdvice.advice.resume_bullets?.length > 0 && (
                      <div>
                        <div className="font-bold text-[#1E1D1A] mb-1">Tailored Resume Bullets</div>
                        <ul className="list-disc pl-4 space-y-1 text-[#3D3A34]">
                          {aiAdvice.advice.resume_bullets.map((b, i) => (
                            <li key={i}>{b}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {aiAdvice.advice.interview_questions?.length > 0 && (
                      <div>
                        <div className="font-bold text-[#1E1D1A] mb-1">Likely Interview Questions</div>
                        <ul className="list-decimal pl-4 space-y-1 text-[#3D3A34]">
                          {aiAdvice.advice.interview_questions.map((q, i) => (
                            <li key={i}>{q}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                ) : (
                  !aiLoading && (
                    <p className="text-xs text-[#7A766E]">
                      Get a personalized fit verdict, 3 tailored ATS resume bullets, and 3 likely interview questions. Configure your own free API key inside <strong>Profile</strong> for AI-powered responses — otherwise smart deterministic coaching runs automatically.
                    </p>
                  )
                )}
              </div>

              {/* Ghost Signal Two-Tier Panel */}
              <div className="p-4 rounded-xl border border-[#141414]/12 bg-white space-y-2.5">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-[#141414] flex items-center gap-1.5">
                    {job.ghost_signal.level === 'none' ? (
                      <ShieldCheck className="w-4 h-4 text-emerald-600" />
                    ) : (
                      <AlertTriangle className="w-4 h-4 text-amber-600" />
                    )}
                    Ghost-Job Reality Signal
                  </h3>
                  <span className="text-xs font-semibold text-[#5C5850]">
                    Trust {job.ghost_signal.trust_score}/100 · {job.ghost_signal.criteria_fired.length}/
                    {job.ghost_signal.criteria_total} signals
                  </span>
                </div>
                <p className="text-xs text-[#5C5850]">{job.ghost_signal.summary}</p>
                {job.ghost_signal.details.length > 0 && (
                  <ul className="space-y-1">
                    {job.ghost_signal.details.map((d) => (
                      <li
                        key={d.code}
                        className="text-xs flex items-start gap-2 px-2.5 py-1.5 rounded bg-[#F6F4EE] border border-[#141414]/10"
                      >
                        <span className="uppercase text-[10px] font-bold px-1.5 py-0.5 rounded bg-slate-200 text-[#3D3A34] shrink-0">
                          {d.tier}
                        </span>
                        <span className="text-[#3D3A34]">{d.label}</span>
                      </li>
                    ))}
                  </ul>
                )}
                <button
                  onClick={handleReportGhost}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-rose-700 hover:text-rose-800 hover:underline pt-1"
                >
                  <Flag className="w-3.5 h-3.5" /> Report no response / stale ghost listing
                </button>
              </div>

              {/* Description */}
              <div>
                <h3 className="text-sm font-bold text-[#141414] mb-2">Role Overview</h3>
                <RoleOverview description={job.description} />
              </div>

              {/* Tracker Controls */}
              <div className="p-4 rounded-xl border border-[#141414]/12 bg-[#F6F4EE]/80 space-y-3">
                <h3 className="text-sm font-bold text-[#141414] flex items-center gap-1.5">
                  <Bookmark className="w-4 h-4 text-[#1A5D47]" /> Track Application
                </h3>
                <div className="flex flex-wrap gap-1.5">
                  {STAGES.map((st) => (
                    <button
                      key={st.value}
                      disabled={saving}
                      onClick={() => saveTracking(st.value)}
                      className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition border ${
                        job.application?.stage === st.value || (stage === st.value && job.application)
                          ? 'bg-[#1A442F] text-white border-indigo-600'
                          : 'bg-white text-[#3D3A34] border-[#141414]/12 hover:border-[#2DC68F]'
                      }`}
                    >
                      {st.label}
                    </button>
                  ))}
                </div>
                <textarea
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Notes (referral name, OA date, interview prep links...)"
                  rows={2}
                  className="w-full rounded-lg border border-[#141414]/12 bg-white px-3 py-2 text-xs focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
                />
                <button
                  disabled={saving}
                  onClick={() => saveTracking(stage)}
                  className="px-4 py-1.5 rounded-lg bg-[#0B120E] text-white text-xs font-semibold hover:bg-[#2F2D28] transition"
                >
                  Save Notes & Stage
                </button>
                {job.events && job.events.length > 0 && (
                  <div className="pt-2 border-t border-[#141414]/12 space-y-1">
                    <div className="text-[11px] font-semibold text-[#7A766E] uppercase">Timeline</div>
                    {job.events.map((ev) => (
                      <div key={ev.id} className="text-xs text-[#5C5850] flex justify-between">
                        <span>{ev.detail}</span>
                        <span className="text-slate-400">{ev.created_at.slice(0, 10)}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          )}
        </div>

        {/* Footer CTA */}
        {job && (
          <div className="px-6 py-3.5 border-t border-[#141414]/12 bg-white flex items-center justify-between gap-3">
            <div className="text-xs text-[#7A766E]">
              {job.is_direct_ats
                ? 'Direct link to company’s official ATS portal.'
                : `Public ${job.source.charAt(0).toUpperCase() + job.source.slice(1)} opportunity link — verify details before applying.`}
            </div>
            <div className="inline-flex items-stretch rounded-full overflow-hidden bg-[#1A442F] text-[#FFFEFA] shadow-sm shrink-0">
              <a
                href={job.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-5 py-2.5 text-sm font-semibold hover:bg-[#103020] transition"
              >
                Apply Direct <ExternalLink className="w-4 h-4" />
              </a>
              <span className="w-[1px] bg-white/20" />
              <button
                onClick={async () => {
                  await shareJob(job);
                  setCopied(true);
                  setFeedback('Copied formatted job post — ready to paste on WhatsApp, Telegram, or LinkedIn!');
                  setTimeout(() => setCopied(false), 2000);
                }}
                className={`inline-flex items-center gap-1.5 px-4 py-2.5 text-sm font-semibold transition ${
                  copied ? 'bg-[#2FD47A] text-[#04140B]' : 'hover:bg-[#103020] text-[#A7F3D0]'
                }`}
              >
                {copied ? <Check className="w-4 h-4" /> : <Share2 className="w-4 h-4" />}
                {copied ? 'Copied' : 'Share'}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
