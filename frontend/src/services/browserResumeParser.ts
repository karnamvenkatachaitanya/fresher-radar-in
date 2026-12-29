import * as pdfjsLib from 'pdfjs-dist';
import pdfWorkerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';
import mammoth from 'mammoth';

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

const PDF_NOISE_RE = /^(?:endobj|obj|stream|endstream|xref|trailer|startxref|flatedecode|pdf-\d|creator|producer|mediabox)$/i;
const SKIP_HEADER_RE = /\b(?:resume|curriculum|vitae|cv|profile|summary|objective|education|contact|skills|experience|projects|certifications|achievements|declaration|languages|hobbies|internships?|endobj|stream|xref|font)\b/i;

export async function extractTextFromResumeFile(file: File): Promise<string> {
  const lower = (file.name || '').toLowerCase();
  const buf = await file.arrayBuffer();

  if (lower.endsWith('.pdf')) {
    const pdf = await pdfjsLib.getDocument({ data: new Uint8Array(buf) }).promise;
    const pages: string[] = [];
    for (let i = 1; i <= pdf.numPages; i++) {
      const page = await pdf.getPage(i);
      const tc = await page.getTextContent();
      // Preserve rough line breaks using Y coordinate deltas so the candidate name sits cleanly on line 1
      let lastY: number | null = null;
      const lines: string[] = [];
      let currentLine: string[] = [];
      for (const item of tc.items) {
        if (!('str' in item)) continue;
        const y = Array.isArray(item.transform) ? item.transform[5] : null;
        if (lastY !== null && y !== null && Math.abs(y - lastY) > 4) {
          if (currentLine.length) lines.push(currentLine.join(' ').trim());
          currentLine = [];
        }
        if (item.str.trim()) currentLine.push(item.str);
        lastY = y;
      }
      if (currentLine.length) lines.push(currentLine.join(' ').trim());
      pages.push(lines.filter(Boolean).join('\n'));
    }
    return pages.join('\n').trim();
  }

  if (lower.endsWith('.docx')) {
    const res = await mammoth.extractRawText({ arrayBuffer: buf });
    return (res.value || '').trim();
  }

  return new TextDecoder('utf-8', { fatal: false }).decode(buf).trim();
}

export const BROWSER_SKILL_MATCHERS: [string, RegExp][] = [
  ['Python', /\bpython\b/i],
  ['Java', /\bjava\b(?!script)/i],
  ['JavaScript', /\b(?:javascript|es6|js)\b/i],
  ['TypeScript', /\btypescript\b/i],
  ['C++', /c\+\+|\bcpp\b/i],
  ['C', /(?<![a-z+#])c(?![a-z+#.])/i],
  ['C#', /c#|\.net\b/i],
  ['Go', /\bgolang\b/i],
  ['Rust', /\brust\b/i],
  ['Kotlin', /\bkotlin\b/i],
  ['Swift', /\bswift\b/i],
  ['PHP', /\bphp\b/i],
  ['SQL', /\bsql\b|t-sql|pl\/sql/i],
  ['HTML/CSS', /\b(?:html5?|css3?)\b/i],
  ['React', /\breact(?:\.js|js)?\b/i],
  ['Next.js', /\bnext\.?js\b/i],
  ['Vue.js', /\bvue(?:\.js|js)?\b/i],
  ['Angular', /\bangular\b/i],
  ['Node.js', /\bnode\.?js\b/i],
  ['Express', /\bexpress\.?js\b|\bexpressjs\b/i],
  ['FastAPI', /\bfastapi\b/i],
  ['Django', /\bdjango\b/i],
  ['Flask', /\bflask\b/i],
  ['Spring Boot', /\bspring boot\b/i],
  ['GraphQL', /\bgraphql\b/i],
  ['REST API', /\brest(?:ful)?\s*apis?\b/i],
  ['Tailwind CSS', /\btailwind(?:\s*css)?\b/i],
  ['React Native', /\breact native\b/i],
  ['Flutter', /\bflutter\b/i],
  ['Android', /\bandroid\b/i],
  ['PostgreSQL', /\bpostgres(?:ql)?\b/i],
  ['MySQL', /\bmysql\b/i],
  ['MongoDB', /\bmongodb?\b/i],
  ['Redis', /\bredis\b/i],
  ['Firebase', /\bfirebase\b/i],
  ['AWS', /\baws\b|amazon web services/i],
  ['Azure', /\bazure\b/i],
  ['GCP', /\b(?:gcp|google cloud)\b/i],
  ['Docker', /\bdocker\b/i],
  ['Kubernetes', /\b(?:kubernetes|k8s)\b/i],
  ['Terraform', /\bterraform\b/i],
  ['CI/CD', /\bci\/cd\b|github actions|jenkins/i],
  ['Linux', /\blinux\b/i],
  ['Git', /\bgit(?:hub|lab)?\b/i],
  ['Machine Learning', /\bmachine learning\b|\bml\b/i],
  ['Deep Learning', /\bdeep learning\b/i],
  ['NLP', /\bnlp\b|natural language processing/i],
  ['LLMs / GenAI', /\b(?:llms?|genai|generative ai|langchain|rag)\b/i],
  ['Computer Vision', /\b(?:computer vision|opencv)\b/i],
  ['PyTorch', /\bpytorch\b/i],
  ['TensorFlow', /\btensorflow\b/i],
  ['Scikit-learn', /\b(?:scikit-learn|sklearn)\b/i],
  ['Pandas', /\bpandas\b/i],
  ['NumPy', /\bnumpy\b/i],
  ['Power BI', /\bpower\s*bi\b/i],
  ['Tableau', /\btableau\b/i],
  ['Excel', /\bexcel\b/i],
  ['DSA', /\b(?:dsa|data structures|algorithms)\b/i],
  ['System Design', /\b(?:system design|distributed systems|microservices)\b/i],
  ['OOP', /\b(?:oop|object[- ]oriented)\b/i],
  ['DBMS', /\bdbms\b/i],
  ['OS', /\boperating systems\b/i],
  ['Cybersecurity', /\b(?:cyber\s*security|infosec|owasp)\b/i],
  ['Selenium', /\bselenium\b/i],
  ['Playwright', /\bplaywright\b/i],
  ['Figma', /\bfigma\b/i],
  ['UI/UX', /\bui\/ux\b/i],
  ['Product Management', /\bproduct management\b/i],
  ['Jira / Agile', /\b(?:jira|agile|scrum)\b/i],
];

export function parseResumeDetailsClient(text: string) {
  const skills = BROWSER_SKILL_MATCHERS.filter(([, re]) => re.test(text)).map(([name]) => name);
  const batchMatches = text.match(/\b(202[4-9]|2030)\b/g);
  const detected_batch = batchMatches ? Math.max(...batchMatches.map(Number)) : null;
  const email = (text.match(/[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}/) || [])[0] || null;
  const phone = (text.match(/(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b/) || [])[0] || null;

  let detected_degree: string | null = null;
  const degRules: [string, RegExp][] = [
    ['B.Tech / B.E.', /b\.?\s*tech|b\.?\s*e\.?\b|bachelor of (?:engineering|technology)/i],
    ['M.Tech / M.E.', /m\.?\s*tech|m\.?\s*e\.?\b|master of (?:engineering|technology)/i],
    ['MCA', /\bm\.?\s*c\.?\s*a\.?\b|master of computer application/i],
    ['BCA', /\bb\.?\s*c\.?\s*a\.?\b|bachelor of computer application/i],
    ['B.Sc', /\bb\.?\s*sc\.?\b|bachelor of science/i],
    ['M.Sc', /\bm\.?\s*sc\.?\b|master of science/i],
    ['MBA', /\bm\.?\s*b\.?\s*a\.?\b|pgdm/i],
    ['PhD', /\bph\.?\s*d\.?\b|doctorate/i],
  ];
  for (const [label, re] of degRules) {
    if (re.test(text)) {
      detected_degree = label;
      break;
    }
  }

  let detected_name: string | null = null;
  for (const line of text.split(/\r?\n/).slice(0, 12)) {
    const clean = line.trim().replace(/\s+/g, ' ').replace(/[|•:]+/g, '').trim();
    if (clean.length < 3 || clean.length > 48) continue;
    if (PDF_NOISE_RE.test(clean) || SKIP_HEADER_RE.test(clean)) continue;
    if (/@|\d|\//.test(clean)) continue;
    const words = clean.split(' ').filter(Boolean);
    if (words.length >= 1 && words.length <= 4 && words.every((w) => /^[A-Za-z.']+$/.test(w))) {
      detected_name = clean === clean.toUpperCase()
        ? words.map((w) => w[0].toUpperCase() + w.slice(1).toLowerCase()).join(' ')
        : clean;
      break;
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
    ['Delhi', /\b(?:new delhi|delhi|ncr)\b/i],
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
    detected_locations: detected_locations.length ? detected_locations : ['Bengaluru', 'Hyderabad', 'Pune', 'Remote'],
    detected_role_types: ['internship', 'fresher', 'graduate', 'undergrad'],
  };
}
