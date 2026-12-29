"""Intelligent Task-Based AI Router with Rate-Limit Detection & Automatic Ollama Failover.

Priority chain per task:
- `search_parse`   (fast JSON)     : groq:llama-3.1-8b-instant -> groq:llama-3.3-70b-versatile -> ollama:qwen3:4b -> ollama:llama3:latest
- `jd_enrich`      (fast extract)  : groq:llama-3.1-8b-instant -> groq:llama-3.3-70b-versatile -> ollama:qwen3:4b -> ollama:llama3:latest
- `resume_extract` (accurate JSON) : groq:llama-3.3-70b-versatile -> groq:llama-3.1-8b-instant -> ollama:qwen3:4b -> ollama:llama3:latest
- `job_advice`     (deep coaching) : groq:llama-3.3-70b-versatile -> groq:llama-3.1-8b-instant -> ollama:qwen3:4b -> ollama:llama3:latest -> ollama:mistral:7b

When a cloud model returns HTTP 429 (rate limit), quota exhaustion, timeout, or 5xx:
- Records a cooldown window (honoring `Retry-After` when present, defaulting to 90s for 429).
- Immediately fails over to the next candidate in the chain — automatically triggering local Ollama
  when Groq rate limits are reached!
- Tracks live route hits, active cooldowns, and recent failover events for `/api/ai/status`.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from collections import deque
from dataclasses import dataclass
from typing import Any

import httpx

log = logging.getLogger(__name__)

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
PREFERRED_EMBED_MODELS = ("nomic-embed-text:latest", "nomic-embed-text")

DEFAULT_GROQ_FAST = os.getenv("GROQ_FAST_MODEL", "llama-3.1-8b-instant")
DEFAULT_GROQ_SMART = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
DEFAULT_OLLAMA_ORDER = ("qwen3:4b", "llama3:latest", "mistral:7b")

_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_JSON_BLOCK_RE = re.compile(r"\{.*\}", re.DOTALL)


@dataclass(frozen=True)
class RouteTarget:
    provider: str  # "groq" | "ollama"
    model: str

    @property
    def key(self) -> str:
        return f"{self.provider}:{self.model}"


TASK_ROUTES: dict[str, tuple[RouteTarget, ...]] = {
    "search_parse": (
        RouteTarget("groq", DEFAULT_GROQ_FAST),
        RouteTarget("groq", DEFAULT_GROQ_SMART),
        *(RouteTarget("ollama", m) for m in DEFAULT_OLLAMA_ORDER),
    ),
    "jd_enrich": (
        RouteTarget("groq", DEFAULT_GROQ_FAST),
        RouteTarget("groq", DEFAULT_GROQ_SMART),
        *(RouteTarget("ollama", m) for m in DEFAULT_OLLAMA_ORDER),
    ),
    "resume_extract": (
        RouteTarget("groq", DEFAULT_GROQ_SMART),
        RouteTarget("groq", DEFAULT_GROQ_FAST),
        *(RouteTarget("ollama", m) for m in DEFAULT_OLLAMA_ORDER),
    ),
    "job_advice": (
        RouteTarget("groq", DEFAULT_GROQ_SMART),
        RouteTarget("groq", DEFAULT_GROQ_FAST),
        *(RouteTarget("ollama", m) for m in DEFAULT_OLLAMA_ORDER),
    ),
}


class RateLimitError(RuntimeError):
    """Raised when a provider returns HTTP 429 or quota exhaustion."""

    def __init__(self, message: str, retry_after: float = 90.0) -> None:
        super().__init__(message)
        self.retry_after = retry_after


# In-memory routing state & telemetry
_COOLDOWNS: dict[str, float] = {}  # target.key -> unix timestamp when cooldown ends
_HITS: dict[str, int] = {}
_FAILOVERS: deque[dict[str, Any]] = deque(maxlen=25)


def reset_router_state() -> None:
    _COOLDOWNS.clear()
    _HITS.clear()
    _FAILOVERS.clear()


def _strip_think(text: str) -> str:
    return _THINK_RE.sub("", text or "").strip()


def _groq_key() -> str | None:
    key = (os.getenv("GROQ_API_KEY") or "").strip()
    return key or None


def _is_cooling_down(key: str) -> bool:
    until = _COOLDOWNS.get(key, 0.0)
    if until <= time.time():
        _COOLDOWNS.pop(key, None)
        return False
    return True


def _mark_cooldown(key: str, seconds: float, reason: str, task: str) -> None:
    _COOLDOWNS[key] = time.time() + max(5.0, min(seconds, 600.0))
    _FAILOVERS.appendleft(
        {
            "task": task,
            "target": key,
            "reason": reason[:160],
            "cooldown_s": round(seconds),
            "at": time.strftime("%H:%M:%S"),
        }
    )
    log.warning("AI Router [%s]: %s entered %.0fs cooldown (%s)", task, key, seconds, reason[:120])


async def _detect_ollama_models() -> tuple[bool, list[str], str | None]:
    try:
        async with httpx.AsyncClient(timeout=2.5) as client:
            resp = await client.get(f"{OLLAMA_BASE_URL}/api/tags")
            if resp.status_code != 200:
                return False, [], None
            names = [m["name"] for m in (resp.json().get("models") or []) if m.get("name")]
            chat = [n for n in names if "embed" not in n.lower()]
            embed = [n for n in names if "embed" in n.lower()]
            embed_model = next((p for p in PREFERRED_EMBED_MODELS if p in embed), embed[0] if embed else None)
            return True, chat, embed_model
    except Exception:
        return False, [], None


async def get_ollama_status() -> dict[str, Any]:
    """Return full status of the intelligent multi-provider AI router."""
    groq_enabled = bool(_groq_key())
    ollama_ok, ollama_models, embed_model = await _detect_ollama_models()
    now = time.time()
    active_cooldowns = {
        k: round(v - now) for k, v in _COOLDOWNS.items() if v > now
    }
    recommended = (
        f"groq:{DEFAULT_GROQ_SMART}"
        if groq_enabled and not _is_cooling_down(f"groq:{DEFAULT_GROQ_SMART}")
        else (
            next((m for m in DEFAULT_OLLAMA_ORDER if m in ollama_models), ollama_models[0] if ollama_models else None)
            if ollama_ok
            else None
        )
    )
    return {
        "available": groq_enabled or ollama_ok,
        "provider": "groq+ollama" if (groq_enabled and ollama_ok) else "groq" if groq_enabled else "ollama" if ollama_ok else "none",
        "groq_configured": groq_enabled,
        "ollama_available": ollama_ok,
        "ollama_url": OLLAMA_BASE_URL,
        "models": ([f"groq:{DEFAULT_GROQ_SMART}", f"groq:{DEFAULT_GROQ_FAST}"] if groq_enabled else []) + ollama_models,
        "embed_model": embed_model,
        "recommended_model": recommended,
        "task_routes": {task: [t.key for t in targets] for task, targets in TASK_ROUTES.items()},
        "active_cooldowns": active_cooldowns,
        "hits": dict(_HITS),
        "recent_failovers": list(_FAILOVERS)[:8],
    }


def _parse_retry_after(resp: httpx.Response) -> float:
    raw = (resp.headers.get("Retry-After") or "").strip()
    try:
        val = float(raw)
        if val > 0:
            return val
    except ValueError:
        pass
    return 90.0


async def _call_groq(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_mode: bool = False,
    timeout: float = 28.0,
) -> str:
    api_key = _groq_key()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not configured")
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(
            f"{GROQ_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
        )
        if resp.status_code == 429:
            raise RateLimitError(f"Groq 429 rate limit on {model}", retry_after=_parse_retry_after(resp))
        if resp.status_code >= 500:
            raise RuntimeError(f"Groq HTTP {resp.status_code}: {resp.text[:160]}")
        if resp.status_code != 200:
            raise RuntimeError(f"Groq HTTP {resp.status_code}: {resp.text[:160]}")
        content = (((resp.json().get("choices") or [{}])[0].get("message") or {}).get("content")) or ""
        return _strip_think(content)


async def _call_ollama(
    model: str,
    messages: list[dict[str, str]],
    *,
    json_mode: bool = False,
    timeout: float = 65.0,
) -> str:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": 0.2},
    }
    if json_mode:
        payload["format"] = "json"
    if "qwen3" in model.lower():
        payload["think"] = False
    async with httpx.AsyncClient(timeout=timeout) as client:
        resp = await client.post(f"{OLLAMA_BASE_URL}/api/chat", json=payload)
        if resp.status_code == 429:
            raise RateLimitError(f"Ollama 429 on {model}", retry_after=30.0)
        if resp.status_code != 200:
            raise RuntimeError(f"Ollama HTTP {resp.status_code}: {resp.text[:160]}")
        content = ((resp.json().get("message") or {}).get("content")) or ""
        return _strip_think(content)


async def route_chat(
    task: str,
    messages: list[dict[str, str]],
    *,
    preferred_model: str | None = None,
    json_mode: bool = False,
    timeout: float = 60.0,
) -> tuple[str, str, list[str]]:
    """Execute a task through its intelligent route chain with automatic rate-limit failover to Ollama.

    Returns `(content, used_model_key, failover_trace)`.
    """
    chain = list(TASK_ROUTES.get(task, TASK_ROUTES["job_advice"]))
    if preferred_model:
        if preferred_model.startswith("groq:"):
            chain.insert(0, RouteTarget("groq", preferred_model.removeprefix("groq:")))
        elif preferred_model.startswith("ollama:"):
            chain.insert(0, RouteTarget("ollama", preferred_model.removeprefix("ollama:")))
        else:
            chain.insert(0, RouteTarget("ollama", preferred_model))

    # Deduplicate preserving order
    seen: set[str] = set()
    ordered: list[RouteTarget] = []
    for t in chain:
        if t.key not in seen:
            seen.add(t.key)
            ordered.append(t)

    groq_ready = bool(_groq_key())
    ollama_ok, ollama_models, _ = await _detect_ollama_models()
    trace: list[str] = []
    last_err: Exception | None = None

    for target in ordered:
        if target.provider == "groq" and not groq_ready:
            continue
        if target.provider == "ollama":
            if not ollama_ok:
                trace.append(f"{target.key}: skipped (ollama offline)")
                continue
            if ollama_models and target.model not in ollama_models:
                continue
        if _is_cooling_down(target.key):
            rem = round(_COOLDOWNS[target.key] - time.time())
            trace.append(f"{target.key}: skipped (cooldown {rem}s)")
            continue

        try:
            if target.provider == "groq":
                out = await _call_groq(target.model, messages, json_mode=json_mode, timeout=min(timeout, 28.0))
            else:
                out = await _call_ollama(target.model, messages, json_mode=json_mode, timeout=timeout)
            _HITS[target.key] = _HITS.get(target.key, 0) + 1
            return out, target.key, trace
        except RateLimitError as exc:
            last_err = exc
            _mark_cooldown(target.key, exc.retry_after, str(exc), task)
            trace.append(f"{target.key}: rate-limited -> failing over")
        except Exception as exc:
            last_err = exc
            _mark_cooldown(target.key, 30.0, f"{type(exc).__name__}: {exc}", task)
            trace.append(f"{target.key}: error -> failing over")

    raise RuntimeError(f"All AI routes exhausted for '{task}': {last_err or 'no provider available'}")


def _safe_json(raw: str, fallback: dict[str, Any]) -> dict[str, Any]:
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else fallback
    except json.JSONDecodeError:
        m = _JSON_BLOCK_RE.search(raw)
        if m:
            try:
                parsed = json.loads(m.group(0))
                return parsed if isinstance(parsed, dict) else fallback
            except json.JSONDecodeError:
                pass
    return fallback


async def advise_on_job(
    job: dict[str, Any],
    profile: dict[str, Any],
    *,
    model: str | None = None,
) -> dict[str, Any]:
    user_prompt = f"""You are an expert Indian tech campus & fresher career mentor.
Analyze how well this candidate fits this role and give concise, concrete advice.

CANDIDATE PROFILE:
- Name: {profile.get('name', 'Student')}
- Degree: {profile.get('degree') or 'Unspecified'}
- Batch Year: {profile.get('batch_year') or 'Unspecified'}
- Skills: {', '.join(profile.get('skills') or ['None listed'])}
- Target Roles: {', '.join(profile.get('target_role_types') or ['internship', 'fresher'])}
- Preferred Cities: {', '.join(profile.get('preferred_locations') or ['India'])}

JOB POSTING:
- Company: {job.get('company')} ({job.get('company_tag') or 'Employer'})
- Title: {job.get('title')}
- Domain: {job.get('domain', 'IT')}
- Role Type: {job.get('role_type')}
- Locations: {', '.join(job.get('locations') or ['India'])}
- Stipend/CTC: {job.get('stipend_label') or 'Not disclosed'}
- Source: {job.get('source')}
- Required/Detected Skills: {', '.join(job.get('skills') or ['Not listed'])}
- Deterministic Fit Score: {job.get('match', {}).get('score')}%
- Missing Skills: {', '.join(job.get('match', {}).get('missing_skills') or ['None'])}
- Description snippet: {(job.get('description') or '')[:1800]}

Return STRICT JSON with keys:
- "verdict": short 1-sentence recommendation (apply immediately / worth trying / stretch)
- "strengths": list of 2-3 short strengths
- "gaps_to_close": list of 2-3 actionable things to learn or highlight
- "resume_bullets": list of 3 crisp ATS-friendly resume bullets tailored to this job
- "interview_questions": list of 3 likely technical/HR interview questions for this role
"""
    raw, used_model, trace = await route_chat(
        "job_advice",
        [
            {"role": "system", "content": "Always reply with valid JSON only. No markdown fences."},
            {"role": "user", "content": user_prompt},
        ],
        preferred_model=model,
        json_mode=True,
        timeout=90.0,
    )
    parsed = _safe_json(raw, {"verdict": raw[:300], "strengths": [], "gaps_to_close": [], "resume_bullets": [], "interview_questions": []})
    return {"model": used_model, "failover_trace": trace, "advice": parsed}


async def parse_natural_search(query: str, *, model: str | None = None) -> dict[str, Any]:
    prompt = f"""Convert this Indian job search query into structured filter JSON.
Query: "{query}"

Allowed values:
- role_type: "" | "internship" | "fresher" | "graduate" | "undergrad" | "apprentice" | "off_campus"
- category: "" | "swe" | "data_ml" | "quant" | "hardware" | "security" | "cloud_devops" | "product" | "core" | "marketing" | "finance" | "hr" | "business"
- work_mode: "" | "remote" | "hybrid" | "onsite"
- location: "" or Indian city name (Bengaluru, Hyderabad, Pune, Mumbai, Noida, Gurugram, Chennai, Delhi, Remote)
- batch: "" or 4-digit year string (2025, 2026, 2027, 2028, 2029)
- q: short remaining keyword(s) like "python" or "react" or "" (do not repeat role_type/city)

Return STRICT JSON with keys: q, role_type, category, work_mode, location, batch, summary."""
    raw, used_model, trace = await route_chat(
        "search_parse",
        [
            {"role": "system", "content": "Always reply with valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        preferred_model=model,
        json_mode=True,
        timeout=45.0,
    )
    return {"model": used_model, "failover_trace": trace, "filters": _safe_json(raw, {"q": query})}


async def enrich_job_with_ollama(job: dict[str, Any], *, model: str | None = None) -> dict[str, Any]:
    prompt = f"""Analyze this Indian job posting and extract clean structured intelligence.
Company: {job.get('company')}
Title: {job.get('title')}
Description: {(job.get('description') or '')[:2600]}

Return STRICT JSON with keys:
- "summary": 1-2 crisp sentences explaining what the role actually does
- "skills": list of up to 10 concrete technical/tool skills
- "eligible_batches": list of integer graduation years if mentioned (else [])
- "degree": short string if mentioned (else "")
- "stipend_or_ctc": short string if mentioned (else "")
- "red_flags": list of any scam/unpaid/bond/suspicious warnings (empty list if clean)
"""
    raw, used_model, trace = await route_chat(
        "jd_enrich",
        [
            {"role": "system", "content": "Always reply with valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        preferred_model=model,
        json_mode=True,
        timeout=60.0,
    )
    return {"model": used_model, "failover_trace": trace, "enrichment": _safe_json(raw, {"summary": raw[:250]})}


async def extract_resume_profile_ollama(text: str, *, model: str | None = None) -> dict[str, Any]:
    prompt = f"""Extract student/fresher profile details from this resume text.
Allowed degrees: "B.Tech / B.E.", "M.Tech / M.E.", "MCA", "BCA", "B.Sc", "M.Sc", "MBA", "PhD" (or null).
Allowed cities: "Bengaluru", "Hyderabad", "Pune", "Mumbai", "Noida", "Gurugram", "Chennai", "Delhi", "Remote".
Allowed target_role_types: "internship", "fresher", "graduate", "undergrad", "apprentice", "off_campus".

RESUME TEXT:
{text[:4000]}

Return STRICT JSON with keys:
- "name": candidate's full name string (or null)
- "degree": one allowed degree string (or null)
- "batch_year": integer graduation year between 2024 and 2030 (or null)
- "skills": list of up to 20 concrete technical/domain skills mentioned
- "preferred_locations": list of matching allowed cities from the resume (empty list if none)
- "target_role_types": list of suitable allowed role types
"""
    raw, used_model, trace = await route_chat(
        "resume_extract",
        [
            {"role": "system", "content": "Always reply with valid JSON only. Never invent skills or info not present in the resume."},
            {"role": "user", "content": prompt},
        ],
        preferred_model=model,
        json_mode=True,
        timeout=35.0,
    )
    return {"model": used_model, "failover_trace": trace, "profile": _safe_json(raw, {})}
