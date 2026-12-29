import type { Job } from '../types';

function formatQualification(job: Job): string {
  if (job.degree_label && job.degree_label.trim()) {
    return job.degree_label.trim();
  }
  if (job.degrees && job.degrees.length > 0) {
    return `Students or graduates (${job.degrees.join(' / ')})`;
  }
  if (job.eligible_batches && job.eligible_batches.length > 0) {
    return `Batch ${job.eligible_batches.join(' / ')} students or recent graduates`;
  }
  return job.domain === 'Non-IT'
    ? 'Final-year students or recent graduates (Any Graduate / MBA)'
    : 'Final-year students or recent graduates (B.Tech / B.E. / MCA or equivalent)';
}

/**
 * Parse true experience range from structured fields, URL slug (Naukri), or text.
 */
export function getExperienceDisplay(job: Job): { min: number | null; max: number | null; label: string | null } {
  let min = job.experience_min;
  let max = job.experience_max;

  if (min === null && job.url) {
    const mu = job.url.match(/[-/](\d{1,2})-to-(\d{1,2})-years?(?:[-/?#]|$)/i);
    if (mu) {
      min = Number(mu[1]);
      max = Number(mu[2]);
    }
  }
  if (min === null) {
    const blob = `${job.title || ''}\n${(job.description || '').slice(0, 1200)}`;
    const m = blob.match(/experience\s*[:\-]\s*(\d{1,2})\s*(?:[-–to]+\s*(\d{1,2}))?\s*\+?\s*(?:yrs?|years?)/i);
    if (m) {
      min = Number(m[1]);
      max = m[2] ? Number(m[2]) : null;
    }
  }

  if (min !== null && max !== null) {
    return { min, max, label: `${min}–${max} ${max === 1 ? 'yr' : 'yrs'}` };
  }
  if (min !== null) {
    return { min, max: null, label: `${min}+ ${min === 1 ? 'yr' : 'yrs'}` };
  }
  if (job.role_type === 'internship' || job.role_type === 'undergrad') {
    return { min: 0, max: 1, label: '0–1 yr · Intern' };
  }
  if (job.role_type === 'fresher' || job.role_type === 'apprentice') {
    return { min: 0, max: 1, label: '0–1 yr · Fresher' };
  }
  return { min: null, max: null, label: null };
}

function formatExperience(job: Job): string {
  const exp = getExperienceDisplay(job);
  if (exp.label) return exp.label;
  return 'Not specified';
}

function formatPackage(job: Job): string {
  if (job.stipend_label && job.stipend_label.trim()) {
    return job.stipend_label.trim();
  }
  return 'Not disclosed';
}

function formatLocation(job: Job): string {
  if (job.locations && job.locations.length > 0) {
    return job.locations.slice(0, 3).join(', ');
  }
  return job.is_remote ? 'Remote, India' : 'India';
}

/**
 * Format any job posting in the exact requested bold Unicode style
 * ready for WhatsApp, Telegram, LinkedIn, or clipboard sharing.
 */
export function buildShareText(job: Job): string {
  return [
    `𝗖𝗼𝗺𝗽𝗮𝗻𝘆 𝗡𝗮𝗺𝗲: ${job.company}`,
    `𝗥𝗼𝗹𝗲: ${job.title}`,
    `𝗤𝘂𝗮𝗹𝗶𝗳𝗶𝗰𝗮𝘁𝗶𝗼𝗻: ${formatQualification(job)}`,
    `𝗣𝗮𝗰𝗸𝗮𝗴𝗲/𝗦𝘁𝗶𝗽𝗲𝗻𝗱: ${formatPackage(job)}`,
    `𝗘𝘅𝗽𝗲𝗿𝗶𝗲𝗻𝗰𝗲: ${formatExperience(job)}`,
    `𝗟𝗼𝗰𝗮𝘁𝗶𝗼𝗻: ${formatLocation(job)}`,
    '',
    `📌 𝗔𝗽𝗽𝗹𝘆 𝗟𝗶𝗻𝗸: ${job.url}`,
  ].join('\n');
}

export async function shareJob(job: Job): Promise<'shared' | 'copied'> {
  const text = buildShareText(job);

  // Copy to clipboard first so user always has the formatted text immediately
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
    } else {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.select();
      document.execCommand('copy');
      document.body.removeChild(ta);
    }
  } catch {
    /* ignore clipboard refusal */
  }

  // Trigger native share sheet on supported mobile/desktop browsers
  if (typeof navigator.share === 'function') {
    try {
      await navigator.share({
        title: `${job.company} — ${job.title}`,
        text,
      });
      return 'shared';
    } catch {
      return 'copied';
    }
  }
  return 'copied';
}

/**
 * Infer clean work mode from structured fields or explicit location/title text.
 * Returns null if the posting genuinely does not specify remote/hybrid/onsite.
 */
export function inferWorkMode(job: Job): 'remote' | 'hybrid' | 'onsite' | null {
  const wm = (job.work_mode || '').toLowerCase();
  if (wm === 'remote' || wm === 'hybrid' || wm === 'onsite') return wm;
  if (job.is_remote) return 'remote';

  const loc = (job.locations || []).join(' ').toLowerCase();
  const title = (job.title || '').toLowerCase();
  const combined = `${title} ${loc}`;

  if (/\b(?:remote|work from home|wfh)\b/.test(combined)) return 'remote';
  if (/\bhybrid\b/.test(combined)) return 'hybrid';
  if (/\b(?:on[- ]?site|in[- ]?office|work from office|wfo)\b/.test(combined)) return 'onsite';

  const descHead = (job.description || '').slice(0, 350).toLowerCase();
  if (/\b(?:100% remote|fully remote|work from home)\b/.test(descHead)) return 'remote';
  if (/\bhybrid\b/.test(descHead)) return 'hybrid';
  if (/\b(?:on[- ]?site|in[- ]?office|work from office)\b/.test(descHead)) return 'onsite';

  return null;
}

/**
 * Format location cleanly without awkward mid-word truncation.
 */
export function formatLocationShort(job: Job): { primary: string; extra: number; full: string } {
  const list = (job.locations || []).map((l) => l.trim()).filter(Boolean);
  if (list.length === 0) {
    return job.is_remote
      ? { primary: 'Remote, India', extra: 0, full: 'Remote, India' }
      : { primary: 'India', extra: 0, full: 'India' };
  }
  const primary = list[0].replace(/,\s*India$/i, '').trim() || list[0];
  return { primary, extra: Math.max(0, list.length - 1), full: list.join(', ') };
}

const SENIOR_TITLE_RE =
  /\b(?:head of|vp\b|vice president|director|distinguished|principal|staff engineer|staff software|staff developer|senior\b|sr\.?\s|chief\b|avp\b|general manager|senior manager|regional manager|finance controller|architect\b|lead engineer|tech lead|engineering lead|team lead|country head|founding engineer|leader\b)\b/i;

const EARLY_ALLOW_RE = /\b(?:intern|internship|trainee|apprentice|fresher|new grad|graduate|undergrad|campus)\b/i;

/**
 * Exclude senior/executive & 3+ year roles from curated fresher/early-career collections.
 */
export function isEarlyCareerRole(job: Job): boolean {
  const exp = getExperienceDisplay(job);
  if (exp.min !== null && exp.min >= 3) return false;
  if (SENIOR_TITLE_RE.test(job.title || '')) return false;
  if (EARLY_ALLOW_RE.test(job.title || '')) return true;
  if (job.role_type === 'internship' || job.role_type === 'fresher' || job.role_type === 'graduate' || job.role_type === 'undergrad' || job.role_type === 'apprentice') {
    return true;
  }
  return true;
}

/**
 * Annualize INR salary/stipend for apples-to-apples "High Pay" ranking.
 */
export function annualizeSalaryINR(job: Job): number {
  const raw = job.salary_max || job.salary_min || 0;
  if (!raw || raw <= 0) return 0;
  if (job.salary_currency && job.salary_currency.toUpperCase() !== 'INR') return 0;
  if (job.salary_period === 'month') return raw * 12;
  if (job.salary_period === 'year') return raw;
  // Heuristic when period is missing
  return raw < 150_000 ? raw * 12 : raw;
}

const MNC_NAMES = new Set([
  'google', 'microsoft', 'amazon', 'apple', 'adobe', 'atlassian', 'uber', 'salesforce',
  'oracle', 'servicenow', 'nvidia', 'qualcomm', 'intel', 'amd', 'goldman sachs', 'barclays',
  'jpmorgan', 'morgan stanley', 'citi', 'paypal', 'mastercard', 'visa', 'airbus', 'boeing',
  'ge vernova', 'siemens', 'bosch', 'honeywell', 'emerson', 'thales', 'target', 'walmart',
  'hewlett packard enterprise', 'hpe', 'motorola solutions', 'micron', 'marvell', 'f5',
  's&p global', 'stryker', 'sap', 'cisco', 'ibm', 'accenture', 'deloitte', 'ey', 'pwc',
  'kpmg', 'tcs', 'infosys', 'wipro', 'hcl', 'samsung', 'sony', 'philips', 'abb', 'eaton',
]);

export function isTopMNC(job: Job): boolean {
  const tag = (job.company_tag || '').toLowerCase();
  if (['big tech', 'bank', 'finance', 'semiconductor', 'industrial', 'consulting'].includes(tag)) {
    return true;
  }
  const lowCo = (job.company || '').toLowerCase();
  for (const name of MNC_NAMES) {
    if (lowCo === name || lowCo.includes(name)) return true;
  }
  return false;
}

export function isTopStartup(job: Job): boolean {
  if (isTopMNC(job)) return false;
  const tag = (job.company_tag || '').toLowerCase();
  if (['startup', 'saas', 'fintech', 'ai', 'quant', 'consumer', 'edtech'].includes(tag)) {
    return true;
  }
  if (['instahyre', 'ashby', 'lever', 'greenhouse', 'workable', 'freshteam'].includes(job.source)) {
    return true;
  }
  const lowCo = (job.company || '').toLowerCase();
  return ['paytm', 'juspay', 'cloudsek', 'enterpret', 'certa', 'quadeye', 'razorpay', 'swiggy', 'zomato', 'cred', 'meesho', 'zepto', 'groww', 'slice', 'sarvam', 'krutrim', 'nudge', 'richpanel', 'enveu'].some((s) => lowCo.includes(s));
}
