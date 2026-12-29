import React from 'react';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  Globe,
  Laptop,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import type { GhostSignal } from '../types';

export const ROLE_LABELS: Record<string, string> = {
  internship: 'Internship',
  fresher: 'Fresher · 0–1y',
  graduate: 'New Grad',
  undergrad: 'Undergrad',
  apprentice: 'Apprentice',
  off_campus: 'Off-Campus',
  other: 'Early Career',
};

export const CATEGORY_LABELS: Record<string, string> = {
  swe: 'Software Eng',
  data_ml: 'Data & AI/ML',
  quant: 'Quant & Trading',
  hardware: 'Hardware & VLSI',
  security: 'Cybersecurity',
  cloud_devops: 'Cloud & DevOps',
  product: 'Product & Design',
  core: 'Core Eng',
  finance: 'Finance',
  hr: 'HR & Talent',
  marketing: 'Marketing',
  business: 'Sales & Ops',
  non_tech: 'Non-Tech',
  other: 'General',
};

export function DomainBadge({ domain }: { domain?: string }) {
  const isNonIt = domain === 'Non-IT';
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded-full font-mono text-[10px] font-semibold tracking-wider uppercase border ${
        isNonIt
          ? 'bg-[#FDF4DE] text-[#6B4E08] border-[#E7CFA0]'
          : 'bg-[#E6F5EC] text-[#14533C] border-[#B6E0C6]'
      }`}
    >
      {isNonIt ? 'NON-IT' : 'IT'}
    </span>
  );
}

export function RoleBadge({ role }: { role: string }) {
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded-full font-mono text-[10px] font-medium tracking-wide bg-[#F2EFE8] text-[#4A4741] border border-[#E2DDD2]">
      {ROLE_LABELS[role] || role}
    </span>
  );
}

export function WorkModeBadge({ mode }: { mode: 'remote' | 'hybrid' | 'onsite' | null }) {
  if (!mode) return null;
  if (mode === 'remote') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-semibold bg-[#E6F5EC] text-[#14533C] border border-[#B6E0C6]">
        <Globe className="w-2.5 h-2.5" />
        Remote
      </span>
    );
  }
  if (mode === 'hybrid') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-semibold bg-[#EEF3F8] text-[#1D3557] border border-[#CBD8E6]">
        <Laptop className="w-2.5 h-2.5" />
        Hybrid
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-medium bg-[#F4F1EA] text-[#5C5850] border border-[#E2DDD2]">
      <Building2 className="w-2.5 h-2.5" />
      Onsite
    </span>
  );
}

export function FitScoreBadge({ score, label }: { score: number | null; label?: string }) {
  if (score === null || score === undefined) return null;
  const tone =
    score >= 80
      ? 'bg-[#1A442F] text-[#A7F3D0] border-[#1A442F]'
      : score >= 62
        ? 'bg-[#E8F6EE] text-[#14533C] border-[#B7DFC7]'
        : score >= 45
          ? 'bg-[#FEF6E2] text-[#7A5600] border-[#E9D199]'
          : 'bg-[#F2EFE8] text-[#5C5850] border-[#E0DBD0]';
  return (
    <div
      className={`inline-flex items-center px-2.5 py-1 rounded-full font-mono text-[11px] font-bold tabular-nums border ${tone}`}
      title={label || 'Match Score'}
    >
      {score}% FIT
    </div>
  );
}

export function GhostBadge({ signal }: { signal: GhostSignal }) {
  if (signal.level === 'likely') {
    return (
      <span
        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-semibold bg-[#FDECE9] text-[#A12B1C] border border-[#F2C5BC]"
        title={signal.summary}
      >
        <ShieldAlert className="w-3 h-3" />
        GHOST RISK
      </span>
    );
  }
  if (signal.level === 'possible') {
    return (
      <span
        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-semibold bg-[#FDF5E3] text-[#7A5506] border border-[#EAD4A1]"
        title={signal.summary}
      >
        <AlertTriangle className="w-3 h-3" />
        VERIFY AGE
      </span>
    );
  }
  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-medium bg-transparent text-[#1F6B45]"
      title={signal.summary}
    >
      <ShieldCheck className="w-3 h-3" />
      VERIFIED
    </span>
  );
}

export function SourceBadge({
  source,
  isDirect,
  alsoSeenOn,
}: {
  source: string;
  isDirect: boolean;
  alsoSeenOn: string[];
}) {
  return (
    <div className="inline-flex items-center gap-1.5 flex-wrap">
      <span
        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-mono text-[10px] font-semibold uppercase tracking-wider ${
          isDirect
            ? 'bg-[#141414] text-[#F4F1EA]'
            : 'bg-[#F2EFE8] text-[#4A4741]'
        }`}
      >
        {isDirect ? <CheckCircle2 className="w-2.5 h-2.5 text-[#2FD47A]" /> : null}
        {isDirect ? `ATS · ${source}` : source}
      </span>
      {alsoSeenOn?.length > 0 && (
        <span className="font-mono text-[10px] text-[#7A766E]">
          +{alsoSeenOn.join(', ')}
        </span>
      )}
    </div>
  );
}
