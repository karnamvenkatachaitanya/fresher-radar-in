"""Two-tier Ghost-Job Reality Signal engine (ported from freehire's internal/job/ghost).

Core invariants preserved:
1. Two evidence tiers:
   - Structural: `evergreen_posting` (open > 90 days) and `ats_absent` (aggregator listing
     missing from the employer's own crawled ATS board, only when board coverage passes
     corroboration gate).
   - Outcome: `silent_applications` (tracked applications silent past stage threshold) and
     `user_reports` (explicit ghost reports).
2. Structural evidence ALONE can NEVER produce `likely` — only `none` or `possible`.
3. `CONTRIBUTOR_GATE = 2` distinct reporters/applicants are required before surfacing outcome
   evidence counts or elevating a verdict to `likely`.
4. Closed jobs carry no active warning signal.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from app.models import GhostLevel
from app.services.dedup import normalize_company_key, normalize_title_key, title_stem_set

EVERGREEN_AGE_DAYS = 90
CONVERGENCE = 2
CONTRIBUTOR_GATE = 2
SILENT_APPLIED_DAYS = 21
ABSENCE_STAMP_MAX_AGE_DAYS = 14
MIN_BOARD_TITLES = 2
MAX_ABSENT_SHARE = 0.50

CRITERION_CODES = (
    "evergreen_posting",
    "ats_absent",
    "silent_applications",
    "user_reports",
)


@dataclass
class GhostEvidence:
    age_days: int
    status: str = "open"
    ats_absent: bool = False
    ats_absent_checked_at: datetime | None = None
    silent_count: int = 0
    report_count: int = 0
    distinct_contributors: int = 0


def classify_ghost(ev: GhostEvidence, *, now: datetime | None = None) -> dict[str, Any]:
    """Compute hedged ghost-job signal (`none` / `possible` / `likely`) on read."""
    now = now or datetime.now(UTC)
    if ev.status != "open":
        return {
            "level": GhostLevel.none.value,
            "score": 0,
            "criteria_fired": [],
            "criteria_total": len(CRITERION_CODES),
            "summary": "Listing is closed.",
            "details": [],
        }

    fired: list[str] = []
    details: list[dict[str, str]] = []

    # Structural tier
    if ev.age_days >= EVERGREEN_AGE_DAYS:
        fired.append("evergreen_posting")
        details.append(
            {
                "code": "evergreen_posting",
                "tier": "structural",
                "label": f"Open for {ev.age_days} days (evergreen threshold: {EVERGREEN_AGE_DAYS}d)",
            }
        )

    if ev.ats_absent and ev.ats_absent_checked_at:
        stamp_age = (now - ev.ats_absent_checked_at.astimezone(UTC)).days
        if stamp_age <= ABSENCE_STAMP_MAX_AGE_DAYS:
            fired.append("ats_absent")
            details.append(
                {
                    "code": "ats_absent",
                    "tier": "structural",
                    "label": "Listed on aggregator but not found on employer's crawled ATS board",
                }
            )

    # Outcome tier (privacy + anti-abuse contributor gate)
    outcome_fired = False
    if ev.silent_count >= CONTRIBUTOR_GATE:
        fired.append("silent_applications")
        outcome_fired = True
        details.append(
            {
                "code": "silent_applications",
                "tier": "outcome",
                "label": f"{ev.silent_count} tracked applications have gone silent past {SILENT_APPLIED_DAYS}d",
            }
        )
    if ev.report_count >= CONTRIBUTOR_GATE:
        fired.append("user_reports")
        outcome_fired = True
        details.append(
            {
                "code": "user_reports",
                "tier": "outcome",
                "label": f"{ev.report_count} distinct applicants reported no response / ghost listing",
            }
        )

    structural_only = not outcome_fired
    if len(fired) == 0:
        level = GhostLevel.none
        summary = "No ghost-job signals detected."
    elif structural_only:
        level = GhostLevel.possible if len(fired) >= CONVERGENCE else GhostLevel.none
        if level == GhostLevel.possible:
            summary = "Possible evergreen/unverified listing (structural signals only; never marks likely)."
        else:
            summary = "1 structural note — verify posting recency before applying."
    else:
        if ev.distinct_contributors >= CONTRIBUTOR_GATE and len(fired) >= CONVERGENCE:
            level = GhostLevel.likely
            summary = "Likely ghost listing — corroborated by multiple applicants."
        else:
            level = GhostLevel.possible
            summary = "Possible ghost listing — applicant silence/reports noted."

    # Trust score (100 = cleanest, lower = more cautionary)
    penalty = 0
    if "evergreen_posting" in fired:
        penalty += 18
    if "ats_absent" in fired:
        penalty += 22
    if "silent_applications" in fired:
        penalty += 25
    if "user_reports" in fired:
        penalty += 30

    return {
        "level": level.value,
        "score": penalty,
        "trust_score": max(10, 100 - penalty),
        "criteria_fired": fired,
        "criteria_total": len(CRITERION_CODES),
        "summary": summary,
        "details": details,
        "structural_note_count": len(fired),
    }


def _titles_match(agg_title: str, board_titles: list[tuple[str, set[str]]]) -> bool:
    key = normalize_title_key(agg_title)
    if not key:
        return True  # never stamp an unreadable title
    agg_stems = title_stem_set(agg_title)
    for b_key, b_stems in board_titles:
        if key == b_key:
            return True
        shorter = min(len(agg_stems), len(b_stems))
        if shorter >= 2:
            overlap = len(agg_stems & b_stems)
            if overlap / shorter >= (2 / 3):
                return True
    return False


def crosscheck_aggregator_batch(
    direct_ats_jobs: list[dict[str, Any]],
    aggregator_jobs: list[dict[str, Any]],
) -> set[str]:
    """Return aggregator job IDs absent from the employer's crawled direct ATS board.

    Follows freehire's gating rules:
    - Company must have >= MIN_BOARD_TITLES open direct ATS postings.
    - At least 1 aggregator posting must match the direct board (corroboration gate).
    - At most MAX_ABSENT_SHARE of a company's batch may be marked absent.
    """
    boards: dict[str, list[tuple[str, set[str]]]] = {}
    for j in direct_ats_jobs:
        ck = normalize_company_key(j["company"])
        t = j["title"]
        boards.setdefault(ck, []).append((normalize_title_key(t), title_stem_set(t)))

    by_company: dict[str, list[dict[str, Any]]] = {}
    for j in aggregator_jobs:
        ck = normalize_company_key(j["company"])
        if ck in boards and len(boards[ck]) >= MIN_BOARD_TITLES:
            by_company.setdefault(ck, []).append(j)

    absent_ids: set[str] = set()
    for ck, jobs in by_company.items():
        board_titles = boards[ck]
        corroborated = 0
        candidates_absent: list[str] = []
        for j in jobs:
            if _titles_match(j["title"], board_titles):
                corroborated += 1
            else:
                candidates_absent.append(j["id"])
        if corroborated >= 1 and candidates_absent:
            if len(candidates_absent) / len(jobs) <= MAX_ABSENT_SHARE:
                absent_ids.update(candidates_absent)
    return absent_ids


def days_open(date_posted: str | None, first_seen: str | None, *, today: date | None = None) -> int:
    today = today or date.today()
    for raw in (date_posted, first_seen):
        if not raw:
            continue
        try:
            d = date.fromisoformat(raw[:10])
            return max(0, (today - d).days)
        except ValueError:
            continue
    return 0
