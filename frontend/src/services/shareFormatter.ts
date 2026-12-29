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

function formatExperience(job: Job): string {
  if (job.experience_min !== null && job.experience_max !== null) {
    return `${job.experience_min}-${job.experience_max} year${job.experience_max === 1 ? '' : 's'}`;
  }
  if (job.experience_min !== null) {
    return `${job.experience_min}+ years`;
  }
  if (job.role_type === 'internship' || job.role_type === 'undergrad') {
    return '0-1 year (Freshers / Interns)';
  }
  return '0-1 year';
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
