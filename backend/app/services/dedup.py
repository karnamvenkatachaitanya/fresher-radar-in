"""Cross-source canonical deduplication (inspired by freehire's jobhash / jobdedup).

Collapses reposts of the same role across Unstop and official ATS boards into a single
canonical key, always preferring the direct official ATS link over an aggregator link.
"""

from __future__ import annotations

import re

from app.models import AGGREGATOR_SOURCES

_PUNCT_RE = re.compile(r"[^a-z0-9\s]+")
_WS_RE = re.compile(r"\s+")
_COMPANY_SUFFIX_RE = re.compile(
    r"\b(?:pvt|private|ltd|limited|inc|llc|corp|corporation|india|technologies|technology|software|solutions|labs|services|group|global|co)\b"
)
_NOISE_WORDS = frozenset(
    {
        "the", "and", "for", "with", "in", "at", "of", "to", "a", "an", "on", "by",
        "india", "bangalore", "bengaluru", "hyderabad", "pune", "mumbai", "noida",
        "gurgaon", "gurugram", "chennai", "delhi", "kolkata", "remote", "onsite",
        "hybrid", "urgent", "hiring", "immediate", "opening", "openings", "job",
    }
)


def normalize_company_key(company_name: str) -> str:
    cleaned = _PUNCT_RE.sub(" ", (company_name or "").lower())
    cleaned = _COMPANY_SUFFIX_RE.sub(" ", cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    return re.sub(r"\s+", "-", cleaned) or "unknown"


def _simple_stem(word: str) -> str:
    if len(word) <= 3:
        return word
    for suffix in ("ing", "tion", "ment", "ers", "er", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def normalize_title_key(title: str) -> str:
    """Punctuation-blind, trailing-clause-trimmed canonical title key."""
    # Strip trailing parentheticals or dash location tags like "SDE Intern - Bangalore"
    base = re.split(r"\s+[–—|]\s+|\s+-\s+(?=(?:bangalore|bengaluru|hyderabad|pune|mumbai|noida|gurgaon|gurugram|chennai|india|remote|onsite|hybrid)\b)", title, flags=re.IGNORECASE)[0]
    cleaned = _PUNCT_RE.sub(" ", base.lower())
    tokens = [t for t in cleaned.split() if t and t not in _NOISE_WORDS]
    if not tokens:
        tokens = [t for t in cleaned.split() if t]
    return " ".join(tokens)


def title_stem_set(title: str) -> set[str]:
    return {_simple_stem(w) for w in normalize_title_key(title).split() if len(w) >= 2}


def dedup_fingerprint(company_name: str, title: str) -> str:
    ck = normalize_company_key(company_name)
    tk = normalize_title_key(title)
    return f"{ck}::{tk}"


def is_direct_ats(source: str) -> bool:
    return source not in AGGREGATOR_SOURCES


def prefer_candidate(existing_source: str, new_source: str) -> bool:
    """Return True if the new posting's URL/metadata should replace the canonical row."""
    if is_direct_ats(new_source) and not is_direct_ats(existing_source):
        return True
    return False
