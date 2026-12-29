"""Core intelligence unit tests for FresherRadar IN."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.models import RawPosting, RoleType, WorkMode
from app.services.dedup import dedup_fingerprint, prefer_candidate
from app.services.enrich import enrich_posting
from app.services.filters import classify_category, classify_role_type, is_early_career, is_india_location
from app.services.ghost import GhostEvidence, classify_ghost, crosscheck_aggregator_batch
from app.services.matcher import compute_match, parse_resume_skills


def test_india_location_whole_word():
    assert is_india_location(["Bengaluru, Karnataka, India"])
    assert is_india_location(["Hyderabad"])
    assert is_india_location(["Pune, MH"])
    assert not is_india_location(["Indianapolis, Indiana, USA"])
    assert is_india_location([], is_remote=True)


def test_role_type_and_early_career_gate():
    assert classify_role_type("SDE I Intern, Amazon University Talent") == RoleType.internship
    assert classify_role_type("Graduate Engineer Trainee (GET)") == RoleType.fresher
    assert classify_role_type("Software Engineer - New Grad 2027") == RoleType.graduate
    assert classify_role_type("Apprentice - Technology") == RoleType.apprentice
    assert classify_role_type("Campus Hiring Challenge 2027") == RoleType.off_campus

    senior = RawPosting(company_slug="x", source="greenhouse", external_id="1", title="Senior Software Engineer", url="https://x.com/1")
    assert not is_early_career(senior)

    fresher = RawPosting(company_slug="x", source="greenhouse", external_id="2", title="Software Engineer - Fresher (0-1 years)", url="https://x.com/2")
    assert is_early_career(fresher)

    intern = RawPosting(company_slug="x", source="unstop", external_id="3", title="Frontend Developer Intern", employment_type="internship", url="https://unstop.com/3")
    assert is_early_career(intern)

    # Naukri URL-encoded high-experience range (even with empty description) must be blocked
    naukri_senior = RawPosting(
        company_slug="symphoni",
        source="naukri",
        external_id="4",
        title="Artificial Intelligence Engineer",
        description=None,
        url="https://www.naukri.com/job-listings-ai-engineer-symphoni-6-to-11-years-291226024556",
    )
    assert not is_early_career(naukri_senior)

    leader = RawPosting(company_slug="x", source="naukri", external_id="5", title="Software Engineering Leader", url="https://www.naukri.com/x-15-to-22-years-1")
    assert not is_early_career(leader)

    naukri_fresher = RawPosting(
        company_slug="acme",
        source="naukri",
        external_id="6",
        title="Software Developer Trainee",
        description="Experience: 0-2 Yrs",
        url="https://www.naukri.com/job-listings-dev-trainee-acme-0-to-2-years-291226024557",
    )
    assert is_early_career(naukri_fresher)

    enr_url = enrich_posting(
        title="Artificial Intelligence Engineer",
        description=None,
        locations=["Bengaluru, India"],
        is_remote=False,
        work_mode=WorkMode.unknown,
        role_type="fresher",
        url="https://www.naukri.com/job-listings-ai-engineer-symphoni-6-to-11-years-291226024556",
    )
    assert (enr_url["experience_min"], enr_url["experience_max"]) == (6, 11)

    paytm_3_6 = RawPosting(
        company_slug="paytm",
        source="lever",
        external_id="7",
        title="Risk Management - BOD/EOD",
        description="Paytm Money Limited | Risk Management | Mumbai | 3-6 years",
        url="https://jobs.lever.co/paytm/7",
    )
    assert not is_early_career(paytm_3_6)

    founded_ok = RawPosting(
        company_slug="acme",
        source="greenhouse",
        external_id="8",
        title="Software Engineer Intern",
        description="Founded 10 years ago, we build cloud tools for developers.",
        employment_type="internship",
        url="https://boards.greenhouse.io/acme/jobs/8",
    )
    assert is_early_career(founded_ok)


def test_enrichment_extracts_batches_degrees_salary_skills():
    enr = enrich_posting(
        title="Backend Developer Intern - Summer 2027",
        description="Eligible for B.Tech / B.E. and MCA students from 2027 and 2028 batch. Stipend: ₹35,000 per month. Duration: 6 months. Must know Python, FastAPI, PostgreSQL, Docker, and DSA.",
        locations=["Bengaluru, India"],
        is_remote=False,
        work_mode=WorkMode.unknown,
        role_type="internship",
    )
    assert enr["eligible_batches"] == [2027, 2028]
    assert "B.Tech / B.E." in enr["degrees"]
    assert "MCA" in enr["degrees"]
    assert enr["duration_months"] == 6
    assert enr["term"] == "summer"
    assert enr["stipend_label"] == "₹35k/mo"
    assert {"Python", "FastAPI", "PostgreSQL", "Docker", "DSA"}.issubset(set(enr["skills"]))


def test_enrichment_lpa_extraction():
    enr = enrich_posting(
        title="Associate Software Engineer",
        description="CTC: 8.5 - 12 LPA for 2026 batch freshers. Java, Spring Boot, SQL.",
        locations=["Remote, India"],
        is_remote=True,
        work_mode=WorkMode.unknown,
        role_type="fresher",
    )
    assert enr["stipend_label"] == "₹8.5L–₹12L/yr"
    assert enr["work_mode"] == "remote"
    assert "Java" in enr["skills"]


def test_dedup_prefers_direct_ats():
    fp1 = dedup_fingerprint("Acme Technologies Pvt Ltd", "SDE Intern - Bangalore")
    fp2 = dedup_fingerprint("Acme", "SDE Intern")
    assert fp1 == fp2
    assert prefer_candidate("unstop", "greenhouse") is True
    assert prefer_candidate("greenhouse", "unstop") is False


def test_ghost_signal_structural_never_likely():
    now = datetime.now(UTC)
    res = classify_ghost(
        GhostEvidence(
            age_days=140,
            status="open",
            ats_absent=True,
            ats_absent_checked_at=now - timedelta(days=1),
            silent_count=0,
            report_count=0,
            distinct_contributors=0,
        ),
        now=now,
    )
    assert res["level"] == "possible"
    assert set(res["criteria_fired"]) == {"evergreen_posting", "ats_absent"}


def test_ghost_signal_likely_requires_contributor_gate():
    now = datetime.now(UTC)
    res_single = classify_ghost(
        GhostEvidence(
            age_days=120,
            status="open",
            report_count=1,
            distinct_contributors=1,
        ),
        now=now,
    )
    assert res_single["level"] == "none"

    res_corroborated = classify_ghost(
        GhostEvidence(
            age_days=120,
            status="open",
            report_count=2,
            distinct_contributors=2,
        ),
        now=now,
    )
    assert res_corroborated["level"] == "likely"


def test_ghost_crosscheck_corroboration_gate():
    direct = [
        {"id": "gh:acme:1", "company": "Acme", "title": "Software Engineer Intern"},
        {"id": "gh:acme:2", "company": "Acme", "title": "Data Science Intern"},
    ]
    agg = [
        {"id": "unstop:acme:1", "company": "Acme", "title": "Software Engineer Intern"},
        {"id": "unstop:acme:9", "company": "Acme", "title": "Blockchain Wizard Intern"},
    ]
    absent = crosscheck_aggregator_batch(direct, agg)
    assert absent == {"unstop:acme:9"}


def test_matcher_and_resume_parser():
    parsed = parse_resume_skills("B.Tech CS 2027 student skilled in Python, React, TypeScript, SQL, Docker, and Git.")
    assert parsed["detected_batch"] == 2027
    assert parsed["detected_degree"] == "B.Tech / B.E."
    assert {"Python", "React", "TypeScript", "SQL", "Docker", "Git"}.issubset(set(parsed["skills"]))

    profile = {
        "skills": parsed["skills"],
        "degree": parsed["detected_degree"],
        "batch_year": 2027,
        "preferred_locations": ["Bengaluru"],
        "target_role_types": ["internship"],
    }
    job = {
        "skills": ["Python", "React", "Kubernetes"],
        "role_type": "internship",
        "eligible_batches": [2027],
        "degrees": ["B.Tech / B.E."],
        "locations": ["Bengaluru, India"],
        "is_remote": False,
        "work_mode": "onsite",
        "age_days": 3,
        "ghost_signal": {"level": "none"},
    }
    m = compute_match(profile, job)
    assert m["score"] >= 75
    assert "Python" in m["matched_skills"]
    assert "Kubernetes" in m["missing_skills"]
