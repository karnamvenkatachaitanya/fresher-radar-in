import React, { useEffect, useState } from 'react';
import { BarChart3, CheckCircle2, Send, ShieldCheck } from 'lucide-react';
import { api } from '../services/api';
import type { AnalyticsData } from '../types';
import { CATEGORY_LABELS, ROLE_LABELS } from './badges';

function BarList({
  title,
  items,
  color = 'bg-[#1A442F]',
  labelMap,
}: {
  title: string;
  items: { name: string; count: number }[];
  color?: string;
  labelMap?: Record<string, string>;
}) {
  const max = Math.max(1, ...items.map((i) => i.count));
  return (
    <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-5 space-y-3">
      <h3 className="text-sm font-bold text-[#141414]">{title}</h3>
      <div className="space-y-2">
        {items.length === 0 ? (
          <div className="text-xs text-slate-400">No data yet</div>
        ) : (
          items.map((item) => (
            <div key={item.name} className="space-y-1">
              <div className="flex justify-between text-xs">
                <span className="font-medium text-[#3D3A34] truncate">
                  {labelMap?.[item.name] || item.name}
                </span>
                <span className="font-bold text-[#141414] tabular-nums">{item.count}</span>
              </div>
              <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full ${color}`}
                  style={{ width: `${(item.count / max) * 100}%` }}
                />
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}

export default function InsightsView({ refreshToken }: { refreshToken: number }) {
  const [data, setData] = useState<AnalyticsData | null>(null);
  const [botToken, setBotToken] = useState('');
  const [chatId, setChatId] = useState('');
  const [digestPreview, setDigestPreview] = useState<string | null>(null);
  const [digestMsg, setDigestMsg] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api.analytics().then(setData);
  }, [refreshToken]);

  async function handleDigest() {
    setSending(true);
    try {
      const res = await api.sendTelegramDigest({
        bot_token: botToken || undefined,
        chat_id: chatId || undefined,
        limit: 8,
      });
      setDigestPreview(res.data.preview);
      setDigestMsg(
        res.data.sent
          ? 'Digest sent live to your Telegram chat!'
          : res.data.message || res.data.error || 'Preview generated.'
      );
    } finally {
      setSending(false);
    }
  }

  if (!data) {
    return <div className="py-16 text-center text-[#7A766E]">Loading market insights...</div>;
  }

  return (
    <div className="space-y-5">
      {/* KPI strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        {[
          { label: 'Open Indian Roles', value: data.summary.total_open, tone: 'text-[#141414]' },
          { label: 'Posted Last 7 Days', value: data.summary.fresh_7d, tone: 'text-[#14533C]' },
          { label: 'Companies Hiring Now', value: data.summary.unique_companies_hiring, tone: 'text-[#1A5D47]' },
          { label: 'Average Fit Score', value: `${data.summary.avg_fit_score}%`, tone: 'text-sky-700' },
        ].map((k) => (
          <div key={k.label} className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-4">
            <div className="text-xs font-medium text-[#7A766E]">{k.label}</div>
            <div className={`text-2xl font-extrabold tabular-nums mt-1 ${k.tone}`}>{k.value}</div>
          </div>
        ))}
      </div>

      {/* Charts Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <BarList title="Top In-Demand Skills" items={data.top_skills.slice(0, 12)} color="bg-[#1A442F]" />
        <BarList title="Hiring by City" items={data.cities} color="bg-[#1A5D47]" />
        <BarList
          title="Role Tiers"
          items={data.role_types}
          color="bg-[#2C5F54]"
          labelMap={ROLE_LABELS}
        />
        <BarList
          title="Engineering Categories"
          items={data.categories}
          color="bg-[#2F2D28]"
          labelMap={CATEGORY_LABELS}
        />
        <BarList title="Eligible Batch Years" items={data.batches} color="bg-[#C9A24B]" />
        <BarList title="Sources & ATS Breakdown" items={data.sources} color="bg-[#2DC68F]" />
      </div>

      {/* Ghost Trust + Telegram Alerts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-5 space-y-3">
          <h3 className="text-sm font-bold text-[#141414] flex items-center gap-2">
            <ShieldCheck className="w-4 h-4 text-emerald-600" /> Ghost-Job Trust Distribution
          </h3>
          <div className="grid grid-cols-3 gap-3">
            {data.ghost_levels.map((g) => (
              <div
                key={g.name}
                className="p-3 rounded-xl border border-[#141414]/12 bg-[#F6F4EE] text-center"
              >
                <div className="text-xl font-extrabold tabular-nums text-[#141414]">{g.count}</div>
                <div className="text-xs font-semibold text-[#5C5850]">
                  {g.name === 'none' ? 'Verified / Clean' : g.name === 'possible' ? 'Verify Recency' : 'Likely Ghost'}
                </div>
              </div>
            ))}
          </div>
          <BarList title="Companies by Sector" items={data.company_tags.slice(0, 8)} color="bg-[#4A4741]" />
        </div>

        <div className="bg-[#FFFEFA] rounded-[22px] border border-[#141414]/12 p-5 space-y-3">
          <h3 className="text-sm font-bold text-[#141414] flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-[#1A5D47]" /> Telegram Job Digest Alerts
          </h3>
          <p className="text-xs text-[#7A766E]">
            Generate a formatted alert digest of your top-matching verified roles. Leave token empty to preview locally, or enter your Telegram Bot credentials to send immediately.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <input
              type="text"
              value={botToken}
              onChange={(e) => setBotToken(e.target.value)}
              placeholder="Bot Token (optional)"
              className="px-3 py-2 rounded-lg border border-[#141414]/12 text-xs"
            />
            <input
              type="text"
              value={chatId}
              onChange={(e) => setChatId(e.target.value)}
              placeholder="Chat / Channel ID (optional)"
              className="px-3 py-2 rounded-lg border border-[#141414]/12 text-xs"
            />
          </div>
          <button
            onClick={handleDigest}
            disabled={sending}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#0B120E] text-white text-xs font-semibold hover:bg-[#1A442F] transition"
          >
            <Send className="w-3.5 h-3.5" />
            {sending ? 'Building Digest...' : 'Preview / Send Telegram Digest'}
          </button>
          {digestMsg && (
            <div className="text-xs text-emerald-800 bg-[#E8F6EE] border border-[#B6E0C6] px-3 py-2 rounded-lg flex items-center gap-1.5">
              <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> {digestMsg}
            </div>
          )}
          {digestPreview && (
            <pre className="bg-[#050505] text-slate-200 p-3 rounded-xl text-[11px] overflow-x-auto whitespace-pre-wrap max-h-56 scrollbar-thin">
              {digestPreview}
            </pre>
          )}
        </div>
      </div>
    </div>
  );
}
