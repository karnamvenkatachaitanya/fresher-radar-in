import React, { useEffect, useState } from 'react';
import { AlertTriangle, ExternalLink, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import type { ApplicationStage, TrackedApplication } from '../types';
import { FitScoreBadge, RoleBadge } from './badges';

interface TrackerViewProps {
  refreshToken: number;
  onSelectJob: (id: string) => void;
  onChanged: () => void;
}

const COLUMNS: { key: ApplicationStage; label: string; color: string }[] = [
  { key: 'saved', label: 'Saved', color: 'border-t-slate-400' },
  { key: 'applied', label: 'Applied', color: 'border-t-[#1A5D47]' },
  { key: 'oa', label: 'OA / Test', color: 'border-t-[#4A7C9B]' },
  { key: 'interview', label: 'Interview', color: 'border-t-[#C9A24B]' },
  { key: 'offer', label: 'Offer', color: 'border-t-[#2FD47A]' },
  { key: 'rejected', label: 'Rejected', color: 'border-t-rose-400' },
  { key: 'ghosted', label: 'Ghosted', color: 'border-t-slate-700' },
];

export default function TrackerView({ refreshToken, onSelectJob, onChanged }: TrackerViewProps) {
  const [items, setItems] = useState<TrackedApplication[]>([]);
  const [loading, setLoading] = useState(true);

  async function load() {
    setLoading(true);
    try {
      const res = await api.applications();
      setItems(res.data);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [refreshToken]);

  async function moveStage(app: TrackedApplication, next: ApplicationStage) {
    await api.upsertApplication(app.job_id, { stage: next, notes: app.notes });
    await load();
    onChanged();
  }

  async function remove(jobId: string) {
    await api.deleteApplication(jobId);
    await load();
    onChanged();
  }

  if (loading) {
    return <div className="py-16 text-center text-[#7A766E]">Loading application tracker...</div>;
  }

  const silentCount = items.filter((i) => i.is_silent).length;

  return (
    <div className="space-y-4">
      <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-bold text-[#141414]">Application Pipeline</h2>
          <p className="text-xs text-[#7A766E]">
            Track every internship &amp; fresher application. Silent applications past 21 days feed into the Ghost-Job Reality Signal.
          </p>
        </div>
        <div className="flex items-center gap-3 text-xs">
          <span className="px-3 py-1.5 rounded-full bg-slate-100 font-semibold text-[#3D3A34]">
            {items.length} Tracked
          </span>
          {silentCount > 0 && (
            <span className="inline-flex items-center gap-1 px-3 py-1.5 rounded-full bg-amber-50 border border-[#E5D09D] font-semibold text-amber-800">
              <AlertTriangle className="w-3.5 h-3.5" /> {silentCount} Gone Silent (&gt;21d)
            </span>
          )}
        </div>
      </div>

      {items.length === 0 ? (
        <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-14 text-center space-y-2">
          <div className="text-base font-bold text-[#141414]">No applications tracked yet</div>
          <p className="text-sm text-[#7A766E]">
            Click the bookmark icon on any role in <strong>Discover</strong> to add it to your pipeline.
          </p>
        </div>
      ) : (
        <div className="flex gap-3 overflow-x-auto pb-4 scrollbar-thin">
          {COLUMNS.map((col) => {
            const colItems = items.filter((i) => i.stage === col.key);
            return (
              <div
                key={col.key}
                className={`w-72 shrink-0 bg-slate-100/70 rounded-[22px] border border-[#141414]/12 border-t-4 ${col.color} p-3 flex flex-col gap-2.5 min-h-[260px]`}
              >
                <div className="flex items-center justify-between px-1">
                  <span className="text-xs font-bold uppercase tracking-wide text-[#3D3A34]">
                    {col.label}
                  </span>
                  <span className="text-xs font-bold bg-white px-2 py-0.5 rounded-full text-[#5C5850] border border-[#141414]/12">
                    {colItems.length}
                  </span>
                </div>
                <div className="space-y-2.5">
                  {colItems.map((app) => (
                    <div
                      key={app.job_id}
                      onClick={() => onSelectJob(app.job_id)}
                      className="bg-white rounded-xl border border-[#141414]/12 p-3 shadow-sm hover:border-[#2DC68F] cursor-pointer space-y-2"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="text-xs font-bold text-[#1A5D47]">{app.job.company}</div>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            remove(app.job_id);
                          }}
                          className="text-slate-400 hover:text-rose-600"
                          title="Remove from tracker"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <div className="text-sm font-semibold text-[#141414] leading-snug line-clamp-2">
                        {app.job.title}
                      </div>
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <RoleBadge role={app.job.role_type} />
                        <FitScoreBadge score={app.job.match.score} />
                      </div>
                      {app.is_silent && (
                        <div className="text-[11px] font-medium text-amber-800 bg-amber-50 border border-[#E5D09D] rounded px-2 py-1 flex items-center gap-1">
                          <AlertTriangle className="w-3 h-3" /> Silent for {app.silent_days}d — follow up!
                        </div>
                      )}
                      {app.notes && (
                        <div className="text-[11px] text-[#5C5850] line-clamp-2 bg-[#F6F4EE] rounded px-2 py-1">
                          {app.notes}
                        </div>
                      )}
                      <div
                        className="flex items-center justify-between pt-1 border-t border-slate-100 gap-2"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <select
                          value={app.stage}
                          onChange={(e) => moveStage(app, e.target.value as ApplicationStage)}
                          className="text-[11px] border border-[#141414]/12 rounded px-1.5 py-1 bg-white font-medium"
                        >
                          {COLUMNS.map((c) => (
                            <option key={c.key} value={c.key}>
                              {c.label}
                            </option>
                          ))}
                        </select>
                        <a
                          href={app.job.url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-[11px] font-semibold text-[#1A5D47] inline-flex items-center gap-0.5 hover:underline"
                        >
                          Link <ExternalLink className="w-3 h-3" />
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
