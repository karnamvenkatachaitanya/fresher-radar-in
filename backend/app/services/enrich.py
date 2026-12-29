"""Deterministic enrichment engine for Indian fresher/graduate/intern postings.

Extracts:
- role_type (internship, fresher, graduate, undergrad, apprentice, off_campus)
- eligible_batches (e.g. [2026, 2027])
- degrees (normalized list: B.Tech/B.E., M.Tech/M.E., MCA, BCA, B.Sc, M.Sc, MBA, PhD)
- term (summer, winter, six_month, full_time, unknown)
- duration_months
- stipend / CTC formatted display + normalized INR bounds
- work_mode (remote, hybrid, onsite)
- skills (from curated dictionary)
- experience_min / experience_max (years)
"""

from __future__ import annotations

import re
from typing import Any

from app.models import WorkMode
from app.services.skills import extract_skills

_BATCH_YEAR_RE = re.compile(
    r"(?:batch\s*(?:of)?|class\s*(?:of)?|graduat(?:ing|es|ion)\s*(?:in|year)?|pass(?:ing)?\s*out\s*(?:in)?|eligible(?:\s*batches?)?[:\s]*)"
    r"[^.\n]{0,40}?\b(202[4-9]|2030)\b",
    re.IGNORECASE,
)
_BARE_BATCH_RE = re.compile(
    r"\b((?:202[4-9]|2030)(?:\s*(?:,|/|&|and|or|-|–)\s*(?:202[4-9]|2030))*)\s*(?:batch|passout|graduates?|grads?)\b",
    re.IGNORECASE,
)
_ALL_YEARS_NEAR_BATCH_RE = re.compile(
    r"(?:batch|class\s+of|graduat\w+|pass(?:ing)?\s*out)[^.\n]{0,50}", re.IGNORECASE
)
_YEAR_RE = re.compile(r"\b(202[4-9]|2030)\b")

_DURATION_RE = re.compile(
    r"\b(\d{1,2})\s*(?:-|to)?\s*(?:months?|mos?\.?)\b", re.IGNORECASE
)
_WEEK_DURATION_RE = re.compile(r"\b(\d{1,2})\s*weeks?\b", re.IGNORECASE)

_DEGREE_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("B.Tech / B.E.", re.compile(r"\b(?:b\.?\s*tech|b\.?\s*e\.?|bachelor(?:'s)?\s+(?:of\s+)?(?:technology|engineering|science\s+in\s+cs)|b\.?\s*s\.?\s+in\s+computer)\b", re.IGNORECASE)),
    ("M.Tech / M.E.", re.compile(r"\b(?:m\.?\s*tech|m\.?\s*e\.?|master(?:'s)?\s+(?:of\s+)?(?:technology|engineering)|ms\s+by\s+research)\b", re.IGNORECASE)),
    ("MCA", re.compile(r"\b(?:m\.?\s*c\.?\s*a\.?|master\s+of\s+computer\s+applications?)\b", re.IGNORECASE)),
    ("BCA", re.compile(r"\b(?:b\.?\s*c\.?\s*a\.?|bachelor\s+of\s+computer\s+applications?)\b", re.IGNORECASE)),
    ("B.Sc", re.compile(r"\b(?:b\.?\s*sc\.?|bachelor\s+of\s+science)\b", re.IGNORECASE)),
    ("M.Sc", re.compile(r"\b(?:m\.?\s*sc\.?|master\s+of\s+science)\b", re.IGNORECASE)),
    ("MBA", re.compile(r"\b(?:m\.?\s*b\.?\s*a\.?|pgdm|management\s+program)\b", re.IGNORECASE)),
    ("PhD", re.compile(r"\b(?:ph\.?\s*d\.?|doctorate|doctoral)\b", re.IGNORECASE)),
]

_LPA_RE = re.compile(
    r"(?:₹|rs\.?|inr)?\s*(\d{1,2}(?:\.\d{1,2})?)\s*(?:(?:-|to|–)\s*(\d{1,2}(?:\.\d{1,2})?))?\s*(?:lpa|lakhs?\s*(?:per\s*annum|p\.?a\.?))",
    re.IGNORECASE,
)
_MONTHLY_INR_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*(\d{1,2}[,\d]{2,6})\s*(?:(?:-|to|–)\s*(?:₹|rs\.?|inr)?\s*(\d{1,2}[,\d]{2,6}))?\s*(?:/\s*mo(?:nth)?|per\s*month|pm|p\.m\.)",
    re.IGNORECASE,
)
_K_MONTHLY_RE = re.compile(
    r"(?:₹|rs\.?|inr)\s*(\d{1,3})\s*k\s*(?:(?:-|to|–)\s*(\d{1,3})\s*k?)?\s*(?:/\s*mo(?:nth)?|per\s*month|pm)?",
    re.IGNORECASE,
)
_EXP_RANGE_RE = re.compile(
    r"\b([0-9])\s*(?:-|to|–)\s*([0-9]{1,2})\s*\+?\s*(?:years?|yrs?)\b", re.IGNORECASE
)
_EXP_MIN_RE = re.compile(r"\b([0-5])\s*\+\s*(?:years?|yrs?)\s*(?:of\s+)?exp", re.IGNORECASE)


def extract_batches(title: str, description: str | None = None) -> list[int]:
    text = f"{title}\n{description or ''}"
    years: set[int] = set()
    for m in _ALL_YEARS_NEAR_BATCH_RE.finditer(text):
        for y in _YEAR_RE.findall(m.group(0)):
            years.add(int(y))
    for m in _BARE_BATCH_RE.finditer(text):
        for y in _YEAR_RE.findall(m.group(1)):
            years.add(int(y))
    for m in _BATCH_YEAR_RE.finditer(text):
        years.add(int(m.group(1)))
    return sorted(years)


def extract_degrees(title: str, description: str | None = None) -> list[str]:
    text = f"{title}\n{description or ''}"
    matched: list[str] = []
    for label, pattern in _DEGREE_RULES:
        if pattern.search(text):
            matched.append(label)
    return matched


def extract_term(title: str, duration_months: int | None = None, role_type: str = "") -> str:
    low = title.lower()
    if "summer 2027" in low or "summer 2026" in low or "summer" in low:
        return "summer"
    if "winter" in low:
        return "winter"
    if "6 month" in low or "6-month" in low or duration_months == 6:
        return "six_month"
    if role_type in ("fresher", "graduate", "off_campus"):
        return "full_time"
    return "unknown"


def extract_duration_months(title: str, description: str | None = None) -> int | None:
    for text in (title, (description or "")[:1500]):
        m = _DURATION_RE.search(text)
        if m:
            val = int(m.group(1))
            if 1 <= val <= 24:
                return val
        w = _WEEK_DURATION_RE.search(text)
        if w:
            weeks = int(w.group(1))
            if 4 <= weeks <= 52:
                return max(1, round(weeks / 4))
    return None


def format_inr_salary(
    sal_min: int | None,
    sal_max: int | None,
    currency: str | None,
    period: str | None,
) -> str | None:
    if currency != "INR" or (not sal_min and not sal_max):
        return None
    if period == "year":
        def _lpa(v: int) -> str:
            lpa = v / 100_000
            return f"₹{lpa:.1f}L".replace(".0L", "L")
        if sal_min and sal_max and sal_min != sal_max:
            return f"{_lpa(sal_min)}–{_lpa(sal_max)}/yr"
        return f"{_lpa(sal_min or sal_max or 0)}/yr"
    if period == "month":
        def _k(v: int) -> str:
            if v >= 1000:
                val = v / 1000
                return f"₹{val:.1f}k".replace(".0k", "k")
            return f"₹{v:,}"
        if sal_min and sal_max and sal_min != sal_max:
            return f"{_k(sal_min)}–{_k(sal_max)}/mo"
        return f"{_k(sal_min or sal_max or 0)}/mo"
    return None


def extract_salary(
    description: str | None,
    existing_min: int | None = None,
    existing_max: int | None = None,
    existing_currency: str | None = None,
    existing_period: str | None = None,
) -> tuple[int | None, int | None, str | None, str | None, str | None]:
    if existing_min or existing_max:
        label = format_inr_salary(existing_min, existing_max, existing_currency, existing_period)
        return existing_min, existing_max, existing_currency, existing_period, label
    if not description:
        return None, None, None, None, None

    m_lpa = _LPA_RE.search(description)
    if m_lpa:
        lo = int(float(m_lpa.group(1)) * 100_000)
        hi = int(float(m_lpa.group(2)) * 100_000) if m_lpa.group(2) else lo
        return lo, hi, "INR", "year", format_inr_salary(lo, hi, "INR", "year")

    m_mo = _MONTHLY_INR_RE.search(description)
    if m_mo:
        lo = int(m_mo.group(1).replace(",", ""))
        hi = int(m_mo.group(2).replace(",", "")) if m_mo.group(2) else lo
        if 1000 <= lo <= 500_000:
            return lo, hi, "INR", "month", format_inr_salary(lo, hi, "INR", "month")

    m_k = _K_MONTHLY_RE.search(description)
    if m_k:
        lo = int(m_k.group(1)) * 1000
        hi = int(m_k.group(2)) * 1000 if m_k.group(2) else lo
        if 1000 <= lo <= 300_000:
            return lo, hi, "INR", "month", format_inr_salary(lo, hi, "INR", "month")

    return None, None, None, None, None


_URL_EXP_RANGE_RE = re.compile(r"[-/](\d{1,2})-to-(\d{1,2})-years?(?:[-/?#]|$)", re.IGNORECASE)
_URL_EXP_MIN_RE = re.compile(r"[-/](\d{1,2})-years?-plus(?:[-/?#]|$)", re.IGNORECASE)


def extract_experience(
    title: str,
    description: str | None = None,
    url: str | None = None,
) -> tuple[int | None, int | None]:
    # 1. URL slug (Naukri encodes exact range like "-6-to-11-years-" even when description is empty)
    if url:
        mu = _URL_EXP_RANGE_RE.search(url)
        if mu:
            lo, hi = int(mu.group(1)), int(mu.group(2))
            if 0 <= lo <= hi <= 40:
                return lo, hi
        mu2 = _URL_EXP_MIN_RE.search(url)
        if mu2:
            lo = int(mu2.group(1))
            if 0 <= lo <= 40:
                return lo, None

    text = f"{title}\n{(description or '')[:1500]}"
    m = _EXP_RANGE_RE.search(text)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if 0 <= lo <= hi <= 40:
            return lo, hi
    m2 = _EXP_MIN_RE.search(text)
    if m2:
        lo = int(m2.group(1))
        if 0 <= lo <= 40:
            return lo, None
    if re.search(r"\b(?:fresher|no experience|0 exp|zero experience|entry[- ]level)\b", text, re.I):
        return 0, 1
    return None, None


def infer_work_mode(locations: list[str], title: str, is_remote: bool, current: WorkMode) -> WorkMode:
    if current != WorkMode.unknown:
        return current
    joined = f"{title} {' '.join(locations)}".lower()
    if is_remote or "remote" in joined or "work from home" in joined or "wfh" in joined:
        return WorkMode.remote
    if "hybrid" in joined:
        return WorkMode.hybrid
    if "onsite" in joined or "on-site" in joined or "in office" in joined or "in-office" in joined:
        return WorkMode.onsite
    return WorkMode.unknown


def enrich_posting(
    *,
    title: str,
    description: str | None,
    locations: list[str],
    is_remote: bool,
    work_mode: WorkMode,
    role_type: str,
    url: str | None = None,
    salary_min: int | None = None,
    salary_max: int | None = None,
    salary_currency: str | None = None,
    salary_period: str | None = None,
) -> dict[str, Any]:
    batches = extract_batches(title, description)
    degrees = extract_degrees(title, description)
    duration = extract_duration_months(title, description)
    term = extract_term(title, duration, role_type)
    sal_min, sal_max, sal_curr, sal_period, sal_label = extract_salary(
        description, salary_min, salary_max, salary_currency, salary_period
    )
    exp_min, exp_max = extract_experience(title, description, url)
    mode = infer_work_mode(locations, title, is_remote, work_mode)
    skills = extract_skills(f"{title}\n{description or ''}")

    return {
        "eligible_batches": batches,
        "degrees": degrees,
        "degree_label": ", ".join(degrees) if degrees else None,
        "duration_months": duration,
        "term": term,
        "salary_min": sal_min,
        "salary_max": sal_max,
        "salary_currency": sal_curr,
        "salary_period": sal_period,
        "stipend_label": sal_label,
        "experience_min": exp_min,
        "experience_max": exp_max,
        "work_mode": mode.value,
        "is_remote": mode == WorkMode.remote or is_remote,
        "skills": skills,
    }
