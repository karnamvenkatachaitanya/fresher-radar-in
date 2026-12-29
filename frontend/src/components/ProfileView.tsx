import React, { useEffect, useRef, useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  KeyRound,
  Mail,
  Phone,
  RefreshCw,
  Save,
  ShieldCheck,
  Sparkles,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { api } from '../services/api';
import {
  clearAllBrowserUserData,
  STORAGE_GEMINI_KEY,
  STORAGE_GROQ_KEY,
} from '../services/staticEngine';
import type { UserProfile } from '../types';

interface ProfileViewProps {
  onSaved: () => void;
}

const DEGREES = ['B.Tech / B.E.', 'M.Tech / M.E.', 'MCA', 'BCA', 'B.Sc', 'M.Sc', 'MBA', 'PhD'];
const CITIES = ['Bengaluru', 'Hyderabad', 'Pune', 'Mumbai', 'Noida', 'Gurugram', 'Chennai', 'Delhi', 'Remote'];
const ROLE_TYPES = [
  { key: 'internship', label: 'Internships' },
  { key: 'fresher', label: 'Freshers (0–1y)' },
  { key: 'graduate', label: 'New Grads' },
  { key: 'undergrad', label: 'Undergrads' },
  { key: 'apprentice', label: 'Apprentices' },
  { key: 'off_campus', label: 'Off-Campus Drives' },
];

export default function ProfileView({ onSaved }: ProfileViewProps) {
  const [profile, setProfile] = useState<UserProfile>({
    name: '',
    degree: null,
    batch_year: null,
    skills: [],
    preferred_locations: [],
    target_role_types: ['internship', 'fresher', 'graduate', 'undergrad'],
    resume_text: '',
  });
  const [knownSkills, setKnownSkills] = useState<string[]>([]);
  const [skillInput, setSkillInput] = useState('');
  const [savedMsg, setSavedMsg] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);
  const [parsing, setParsing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [useAi, setUseAi] = useState(true);
  const [dragging, setDragging] = useState(false);
  const [showPasteBox, setShowPasteBox] = useState(false);
  const [showKeyGuide, setShowKeyGuide] = useState(false);
  const [saving, setSaving] = useState(false);

  const [groqKey, setGroqKey] = useState(() => {
    try {
      return localStorage.getItem(STORAGE_GROQ_KEY) || '';
    } catch {
      return '';
    }
  });
  const [geminiKey, setGeminiKey] = useState(() => {
    try {
      return localStorage.getItem(STORAGE_GEMINI_KEY) || '';
    } catch {
      return '';
    }
  });

  const [uploadSummary, setUploadSummary] = useState<{
    filename: string;
    parser_mode: string;
    email: string | null;
    phone: string | null;
    skills_count: number;
    degree: string | null;
    batch_year: number | null;
  } | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    Promise.all([api.profile(), api.facets()]).then(([p, f]) => {
      setProfile(p.data);
      setKnownSkills(f.all_known_skills || []);
    });
  }, []);

  const hasAnyKey = groqKey.trim().startsWith('gsk_') || geminiKey.trim().startsWith('AIza');

  function updateStoredKey(storageKey: string, val: string, setter: (v: string) => void) {
    setter(val);
    try {
      if (val.trim()) localStorage.setItem(storageKey, val.trim());
      else localStorage.removeItem(storageKey);
    } catch {
      /* ignore */
    }
  }

  async function processUploadedFile(file: File) {
    setUploading(true);
    setSavedMsg(null);
    try {
      const res = await api.uploadResume(file, useAi);
      const { profile: updated, extracted, filename, parser_mode } = res.data;
      setProfile(updated);
      setUploadSummary({
        filename,
        parser_mode,
        email: extracted.email,
        phone: extracted.phone,
        skills_count: extracted.skills_count,
        degree: extracted.degree,
        batch_year: extracted.batch_year,
      });
      setSavedMsg({
        type: 'ok',
        text: `Auto-filled & saved privately in your browser from "${filename}" (${extracted.skills_count} skills${
          extracted.degree ? `, ${extracted.degree}` : ''
        }${extracted.batch_year ? `, Batch ${extracted.batch_year}` : ''}). Personalized Top 5 matches are now unlocked!`,
      });
      onSaved();
    } catch (err) {
      setSavedMsg({
        type: 'err',
        text: err instanceof Error ? err.message : 'Failed to parse resume file.',
      });
    } finally {
      setUploading(false);
    }
  }

  function handleFileSelect(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (file) processUploadedFile(file);
    e.target.value = '';
  }

  function handleDrop(e: React.DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragging(false);
    const file = e.dataTransfer.files?.[0];
    if (file) processUploadedFile(file);
  }

  async function handleParseResume() {
    if (!profile.resume_text?.trim()) return;
    setParsing(true);
    setSavedMsg(null);
    try {
      const res = await api.parseResume(profile.resume_text);
      const mergedSkills = Array.from(new Set([...(profile.skills || []), ...res.data.skills]));
      setProfile({
        ...profile,
        name: res.data.detected_name || profile.name,
        skills: mergedSkills,
        batch_year: res.data.detected_batch || profile.batch_year,
        degree: res.data.detected_degree || profile.degree,
        preferred_locations: res.data.detected_locations?.length
          ? res.data.detected_locations
          : profile.preferred_locations,
        target_role_types: res.data.detected_role_types?.length
          ? res.data.detected_role_types
          : profile.target_role_types,
      });
      setSavedMsg({
        type: 'ok',
        text: `Extracted ${res.data.skills.length} skills${
          res.data.detected_batch ? `, Batch ${res.data.detected_batch}` : ''
        }${res.data.detected_degree ? `, ${res.data.detected_degree}` : ''}. Click Save Profile to apply!`,
      });
    } finally {
      setParsing(false);
    }
  }

  async function handleSave() {
    setSaving(true);
    setSavedMsg(null);
    try {
      const res = await api.updateProfile(profile);
      setProfile(res.data);
      setSavedMsg({
        type: 'ok',
        text: 'Profile saved privately in your browser! Your personalized Top 5 picks and all job fit scores have updated.',
      });
      onSaved();
    } finally {
      setSaving(false);
    }
  }

  function handleClearLocal() {
    clearAllBrowserUserData();
    setProfile({
      name: '',
      degree: null,
      batch_year: null,
      skills: [],
      preferred_locations: [],
      target_role_types: ['internship', 'fresher', 'graduate', 'undergrad'],
      resume_text: '',
    });
    setGroqKey('');
    setGeminiKey('');
    setUploadSummary(null);
    setSavedMsg({
      type: 'ok',
      text: 'Cleared all your saved profile data, tracker items, and API keys from this browser.',
    });
    onSaved();
  }

  function addSkill(sk: string) {
    const clean = sk.trim();
    if (!clean) return;
    if (!profile.skills.some((s) => s.toLowerCase() === clean.toLowerCase())) {
      setProfile({ ...profile, skills: [...profile.skills, clean] });
    }
    setSkillInput('');
  }

  function toggleItem(arr: string[], val: string): string[] {
    return arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val];
  }

  const filteredSuggestions = skillInput.trim()
    ? knownSkills
        .filter((s) => s.toLowerCase().includes(skillInput.toLowerCase()) && !profile.skills.includes(s))
        .slice(0, 8)
    : knownSkills.filter((s) => !profile.skills.includes(s)).slice(0, 12);

  return (
    <div className="space-y-6">
      {/* High-Visibility Privacy & Security Notice */}
      <div className="rounded-[20px] bg-gradient-to-r from-[#07140D] via-[#0E261B] to-[#1A442F] text-[#F4F1EA] border border-[#2FD47A]/35 px-5 py-4 shadow-md flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="w-9 h-9 rounded-xl bg-[#2FD47A]/20 text-[#2FD47A] flex items-center justify-center shrink-0">
            <ShieldCheck className="w-5 h-5" />
          </div>
          <div>
            <div className="text-xs sm:text-sm font-extrabold text-[#2FD47A] uppercase tracking-wider font-mono">
              High Security &amp; Privacy Guarantee
            </div>
            <p className="text-xs sm:text-sm text-[#F4F1EA]/90 mt-0.5 leading-relaxed">
              Your resume, profile details, tracker, and optional API keys are <strong>NOT stored in our database</strong>. Everything stays strictly inside <strong>your own browser</strong> — never uploaded to our servers or visible to anyone else.
            </p>
          </div>
        </div>
        <button
          onClick={handleClearLocal}
          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full bg-white/10 hover:bg-rose-500/25 border border-white/20 text-[11px] font-bold text-[#F4F1EA] transition shrink-0"
        >
          <Trash2 className="w-3.5 h-3.5" /> Clear My Browser Data
        </button>
      </div>

      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="font-mono text-[11px] uppercase tracking-[0.18em] text-[#1A5D47] font-semibold mb-1">
            PERSONALIZED RANKING · BROWSER ONLY
          </div>
          <h1 className="font-display font-light text-4xl sm:text-5xl text-[#141414] leading-none">
            Student <span className="text-[#1A5D47]">Profile</span>
          </h1>
          <p className="text-sm text-[#5C5850] mt-2">
            Update your profile or upload your resume to unlock <strong>Today’s five strongest matches</strong> (3 IT + 2 Non-IT) personalized just for you.
          </p>
        </div>
        <button
          onClick={handleSave}
          disabled={saving}
          className="inline-flex items-center gap-2 px-6 py-2.5 rounded-full bg-[#1A442F] hover:bg-[#103020] text-[#FFFEFA] text-sm font-bold shadow-[0_10px_24px_-10px_rgba(26,68,47,0.5)] transition disabled:opacity-50"
        >
          <Save className="w-4 h-4" />
          {saving ? 'Saving...' : 'Save Profile'}
        </button>
      </div>

      {savedMsg && (
        <div
          className={`px-4 py-3 rounded-[16px] text-xs sm:text-sm font-medium border flex items-center gap-2.5 ${
            savedMsg.type === 'ok'
              ? 'bg-[#E8F6EE] border-[#B6E0C6] text-[#14533C]'
              : 'bg-[#FDECE9] border-[#F2C5BC] text-[#A12B1C]'
          }`}
        >
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{savedMsg.text}</span>
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* LEFT: Upload Resume + Bring Your Own AI Key Setup */}
        <div className="lg:col-span-5 space-y-4">
          <div className="rounded-[24px] bg-[#07140D] text-[#F4F1EA] p-6 border border-[#2FD47A]/20 shadow-xl space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div>
                <div className="font-mono text-[10px] tracking-[0.18em] uppercase text-[#2FD47A]">
                  INSTANT IN-BROWSER PARSER
                </div>
                <h2 className="font-sans text-lg font-bold tracking-[-0.02em] mt-0.5">
                  Upload Your Resume
                </h2>
              </div>
              <label className="inline-flex items-center gap-1.5 text-[11px] font-mono text-[#F4F1EA]/75 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={useAi}
                  onChange={(e) => setUseAi(e.target.checked)}
                  className="accent-[#2FD47A] rounded"
                />
                Use my AI key
              </label>
            </div>

            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
              onClick={() => fileInputRef.current?.click()}
              className={`rounded-[18px] border-2 border-dashed p-8 text-center cursor-pointer transition-all ${
                dragging
                  ? 'border-[#2FD47A] bg-[#2FD47A]/10 scale-[1.01]'
                  : 'border-white/20 hover:border-[#2FD47A]/70 bg-white/[0.03]'
              }`}
            >
              <input
                ref={fileInputRef}
                type="file"
                accept=".pdf,.docx,.txt,.md"
                onChange={handleFileSelect}
                className="hidden"
              />
              {uploading ? (
                <div className="space-y-2.5">
                  <RefreshCw className="w-8 h-8 text-[#2FD47A] mx-auto animate-spin" />
                  <div className="text-sm font-bold text-white">Extracting details in your browser...</div>
                  <div className="font-mono text-[11px] text-[#F4F1EA]/55">
                    {useAi && hasAnyKey
                      ? 'Parsing PDF/DOCX + enhancing with your AI key'
                      : 'Running private client-side PDF.js / DOCX parser'}
                  </div>
                </div>
              ) : (
                <div className="space-y-3">
                  <div className="w-12 h-12 rounded-2xl bg-[#2FD47A]/15 border border-[#2FD47A]/30 text-[#2FD47A] mx-auto flex items-center justify-center">
                    <Upload className="w-6 h-6" />
                  </div>
                  <div>
                    <div className="text-sm font-bold text-white">
                      Drop your resume here, or click to browse
                    </div>
                    <div className="font-mono text-[11px] text-[#F4F1EA]/55 mt-1">
                      Supports PDF, DOCX, TXT, MD (max 10 MB)
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1.5 px-4 py-1.5 rounded-full bg-[#2FD47A] text-[#04140B] text-xs font-bold">
                    <Sparkles className="w-3.5 h-3.5" /> Auto-Fill My Profile
                  </span>
                </div>
              )}
            </div>

            {uploadSummary && (
              <div className="rounded-[14px] bg-white/[0.06] border border-white/10 p-4 space-y-2 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-white truncate flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 text-[#2FD47A] shrink-0" />
                    {uploadSummary.filename}
                  </span>
                  <span className="font-mono text-[10px] px-2 py-0.5 rounded-full bg-[#2FD47A]/20 text-[#2FD47A] shrink-0">
                    {uploadSummary.parser_mode}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px] text-[#F4F1EA]/75 pt-1">
                  <div>Skills: <strong className="text-white">{uploadSummary.skills_count}</strong></div>
                  <div>Batch: <strong className="text-white">{uploadSummary.batch_year || '—'}</strong></div>
                  <div className="col-span-2 truncate">
                    Degree: <strong className="text-white">{uploadSummary.degree || '—'}</strong>
                  </div>
                  {uploadSummary.email && (
                    <div className="col-span-2 flex items-center gap-1.5 truncate text-[#A7F3D0]">
                      <Mail className="w-3 h-3 shrink-0" /> {uploadSummary.email}
                    </div>
                  )}
                  {uploadSummary.phone && (
                    <div className="col-span-2 flex items-center gap-1.5 text-[#A7F3D0]">
                      <Phone className="w-3 h-3 shrink-0" /> {uploadSummary.phone}
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>

          {/* Bring Your Own API Key (Browser-Side Smart Routing) */}
          <div className="rounded-[22px] bg-[#FFFEFA] border border-[#141414]/12 p-5 space-y-3.5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="w-8 h-8 rounded-lg bg-[#E8F6EE] text-[#1A5D47] flex items-center justify-center">
                  <KeyRound className="w-4 h-4" />
                </span>
                <div>
                  <h3 className="text-sm font-bold text-[#141414]">Optional: Configure Your Own AI Keys</h3>
                  <p className="text-[11px] text-[#7A766E]">
                    Browser-side smart routing with auto 429 failover
                  </p>
                </div>
              </div>
              <span
                className={`px-2 py-0.5 rounded-full font-mono text-[10px] font-bold ${
                  hasAnyKey
                    ? 'bg-[#E8F6EE] text-[#14533C]'
                    : 'bg-[#F2EFE8] text-[#7A766E]'
                }`}
              >
                {hasAnyKey ? 'ACTIVE' : 'OPTIONAL'}
              </span>
            </div>

            <div className="space-y-2.5">
              <div>
                <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C5850] block mb-1">
                  Provider 1 Key (Primary · Fast)
                </label>
                <input
                  type="password"
                  value={groqKey}
                  onChange={(e) => updateStoredKey(STORAGE_GROQ_KEY, e.target.value, setGroqKey)}
                  placeholder="Paste key starting with gsk_... (stored only in this browser)"
                  className="w-full px-3 py-2 rounded-xl border border-[#141414]/12 bg-[#FBF9F3] text-xs focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
                />
              </div>
              <div>
                <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#5C5850] block mb-1">
                  Provider 2 Key (Automatic Backup on Rate Limit)
                </label>
                <input
                  type="password"
                  value={geminiKey}
                  onChange={(e) => updateStoredKey(STORAGE_GEMINI_KEY, e.target.value, setGeminiKey)}
                  placeholder="Paste key starting with AIza... (stored only in this browser)"
                  className="w-full px-3 py-2 rounded-xl border border-[#141414]/12 bg-[#FBF9F3] text-xs focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
                />
              </div>
            </div>

            <p className="text-[11px] text-[#5C5850] leading-relaxed bg-[#F6F4EE] rounded-xl p-2.5 border border-[#141414]/8">
              <strong>How browser routing works:</strong> Requests go directly from your browser to the AI provider using <em>your</em> key. If Provider 1 hits a rate limit (HTTP 429), it automatically fails over to Provider 2 — and if neither key is added, built-in smart matching works seamlessly.
            </p>

            {/* Step-by-Step Key Generation Guide */}
            <button
              onClick={() => setShowKeyGuide(!showKeyGuide)}
              className="w-full flex items-center justify-between text-xs font-bold text-[#1A5D47] hover:underline pt-1"
            >
              <span>How to generate a free API key (2-minute guide)</span>
              {showKeyGuide ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {showKeyGuide && (
              <div className="space-y-3 pt-2 border-t border-[#141414]/10 text-xs text-[#3D3A34]">
                <div className="space-y-1">
                  <div className="font-bold text-[#141414] flex items-center gap-1.5">
                    1. Free Key Option A (Fast — starts with <code>gsk_</code>)
                  </div>
                  <ol className="list-decimal pl-5 space-y-0.5 text-[#5C5850]">
                    <li>
                      Open{' '}
                      <a
                        href="https://console.groq.com/keys"
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#1A5D47] font-semibold inline-flex items-center gap-0.5 hover:underline"
                      >
                        console.groq.com/keys <ExternalLink className="w-3 h-3" />
                      </a>{' '}
                      and sign in free.
                    </li>
                    <li>Click <strong>Create API Key</strong>, give it any name, and copy it.</li>
                    <li>Paste it into <strong>Provider 1 Key</strong> above.</li>
                  </ol>
                </div>
                <div className="space-y-1">
                  <div className="font-bold text-[#141414] flex items-center gap-1.5">
                    2. Free Key Option B (Backup — starts with <code>AIza</code>)
                  </div>
                  <ol className="list-decimal pl-5 space-y-0.5 text-[#5C5850]">
                    <li>
                      Open{' '}
                      <a
                        href="https://aistudio.google.com/apikey"
                        target="_blank"
                        rel="noreferrer"
                        className="text-[#1A5D47] font-semibold inline-flex items-center gap-0.5 hover:underline"
                      >
                        aistudio.google.com/apikey <ExternalLink className="w-3 h-3" />
                      </a>{' '}
                      with your Google account.
                    </li>
                    <li>Click <strong>Create API Key</strong> and copy it.</li>
                    <li>Paste it into <strong>Provider 2 Key</strong> above for automatic failover.</li>
                  </ol>
                </div>
                <p className="text-[11px] text-[#7A766E]">
                  Your keys are stored exclusively inside <code>localStorage</code> on this device — never sent to our servers.
                </p>
              </div>
            )}
          </div>

          {/* Collapsible Paste Text Fallback */}
          <div className="rounded-[20px] bg-[#FFFEFA] border border-[#141414]/10 overflow-hidden">
            <button
              onClick={() => setShowPasteBox(!showPasteBox)}
              className="w-full px-5 py-3.5 flex items-center justify-between text-xs font-bold text-[#141414] hover:bg-[#F6F4EE]/70 transition"
            >
              <span className="inline-flex items-center gap-2">
                <FileText className="w-4 h-4 text-[#1A5D47]" /> Or paste resume text manually
              </span>
              {showPasteBox ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>
            {showPasteBox && (
              <div className="px-5 pb-5 space-y-3 border-t border-[#141414]/10 pt-4">
                <textarea
                  rows={7}
                  value={profile.resume_text || ''}
                  onChange={(e) => setProfile({ ...profile, resume_text: e.target.value })}
                  placeholder="Paste your resume summary, education, skills..."
                  className="w-full rounded-xl border border-[#141414]/12 bg-[#FBF9F3] p-3 text-xs focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
                />
                <button
                  onClick={handleParseResume}
                  disabled={parsing || !profile.resume_text?.trim()}
                  className="w-full inline-flex items-center justify-center gap-2 px-4 py-2 rounded-full bg-[#1A442F] text-[#FFFEFA] text-xs font-bold hover:bg-[#103020] disabled:opacity-50 transition"
                >
                  <Sparkles className="w-3.5 h-3.5" />
                  {parsing ? 'Extracting...' : 'Extract from Pasted Text'}
                </button>
              </div>
            )}
          </div>
        </div>

        {/* RIGHT: Auto-Filled Editable Student Details */}
        <div className="lg:col-span-7 rounded-[24px] bg-[#FFFEFA] border border-[#141414]/10 p-6 sm:p-7 space-y-6 shadow-sm">
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <div>
              <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#7A766E] block mb-1.5">
                Full Name
              </label>
              <input
                type="text"
                value={profile.name}
                onChange={(e) => setProfile({ ...profile, name: e.target.value })}
                placeholder="Your full name"
                className="w-full px-3.5 py-2.5 rounded-xl border border-[#141414]/12 bg-[#FBF9F3] text-sm font-medium focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
              />
            </div>
            <div>
              <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#7A766E] block mb-1.5">
                Degree
              </label>
              <select
                value={profile.degree || ''}
                onChange={(e) => setProfile({ ...profile, degree: e.target.value || null })}
                className="w-full px-3.5 py-2.5 rounded-xl border border-[#141414]/12 bg-[#FBF9F3] text-sm font-medium focus:bg-white focus:outline-none"
              >
                <option value="">Any / Unspecified</option>
                {DEGREES.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#7A766E] block mb-1.5">
                Graduation Batch
              </label>
              <select
                value={profile.batch_year || ''}
                onChange={(e) =>
                  setProfile({ ...profile, batch_year: e.target.value ? Number(e.target.value) : null })
                }
                className="w-full px-3.5 py-2.5 rounded-xl border border-[#141414]/12 bg-[#FBF9F3] text-sm font-medium focus:bg-white focus:outline-none"
              >
                <option value="">Any Batch</option>
                {[2024, 2025, 2026, 2027, 2028, 2029, 2030].map((y) => (
                  <option key={y} value={y}>
                    {y}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Skills */}
          <div className="space-y-2.5">
            <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#7A766E] block">
              Your Skills ({profile.skills.length})
            </label>
            <div className="flex flex-wrap gap-1.5 min-h-[44px] p-3 rounded-2xl bg-[#F6F4EE] border border-[#141414]/10">
              {profile.skills.length === 0 ? (
                <span className="text-xs text-[#8A867C]">
                  Upload a resume or add skills below to unlock personalized Top 5 matches.
                </span>
              ) : (
                profile.skills.map((s) => (
                  <span
                    key={s}
                    className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-[#1A442F] text-[#F6F4EE] font-mono text-[11px] font-semibold"
                  >
                    {s}
                    <button
                      onClick={() => setProfile({ ...profile, skills: profile.skills.filter((x) => x !== s) })}
                      className="text-[#A7F3D0] hover:text-white"
                    >
                      <X className="w-3 h-3" />
                    </button>
                  </span>
                ))
              )}
            </div>
            <div className="flex gap-2">
              <input
                type="text"
                value={skillInput}
                onChange={(e) => setSkillInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    addSkill(skillInput);
                  }
                }}
                placeholder="Add skill (React, Python, SQL, Marketing, Finance...) & press Enter"
                className="flex-1 px-3.5 py-2 rounded-xl border border-[#141414]/12 bg-[#FFFEFA] text-xs focus:outline-none focus:ring-2 focus:ring-[#2DC68F]"
              />
              <button
                onClick={() => addSkill(skillInput)}
                className="px-4 py-2 rounded-xl bg-[#F2EFE8] hover:bg-[#141414] hover:text-[#F6F4EE] text-xs font-bold text-[#141414] transition"
              >
                Add
              </button>
            </div>
            <div className="flex flex-wrap gap-1.5 pt-1">
              {filteredSuggestions.map((s) => (
                <button
                  key={s}
                  onClick={() => addSkill(s)}
                  className="px-2.5 py-0.5 rounded-full border border-dashed border-[#141414]/20 font-mono text-[10px] text-[#5C5850] hover:border-[#1A5D47] hover:text-[#1A5D47]"
                >
                  + {s}
                </button>
              ))}
            </div>
          </div>

          {/* Target Roles */}
          <div className="space-y-2.5">
            <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#7A766E] block">
              Target Role Types
            </label>
            <div className="flex flex-wrap gap-2">
              {ROLE_TYPES.map((r) => {
                const active = profile.target_role_types.includes(r.key);
                return (
                  <button
                    key={r.key}
                    onClick={() =>
                      setProfile({
                        ...profile,
                        target_role_types: toggleItem(profile.target_role_types, r.key),
                      })
                    }
                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition ${
                      active
                        ? 'bg-[#E8F6EE] border-[#2DC68F] text-[#14533C]'
                        : 'bg-[#FFFEFA] border-[#141414]/12 text-[#5C5850]'
                    }`}
                  >
                    {active ? '✓ ' : ''}
                    {r.label}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Preferred Cities */}
          <div className="space-y-2.5">
            <label className="font-mono text-[10px] font-bold uppercase tracking-wider text-[#7A766E] block">
              Preferred Cities
            </label>
            <div className="flex flex-wrap gap-2">
              {CITIES.map((c) => {
                const active = profile.preferred_locations.includes(c);
                return (
                  <button
                    key={c}
                    onClick={() =>
                      setProfile({
                        ...profile,
                        preferred_locations: toggleItem(profile.preferred_locations, c),
                      })
                    }
                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition ${
                      active
                        ? 'bg-[#141414] border-[#141414] text-[#F6F4EE]'
                        : 'bg-[#FFFEFA] border-[#141414]/12 text-[#5C5850]'
                    }`}
                  >
                    {active ? '✓ ' : ''}
                    {c}
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
