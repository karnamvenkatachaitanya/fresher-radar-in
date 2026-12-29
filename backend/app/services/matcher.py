"""Deterministic CV/Profile <-> Vacancy Fit & Skill-Gap Matching Engine.

Transparently computes a 0-100 score across:
- Skills overlap (45 pts)
- Role Type fit (15 pts)
- Graduation Batch eligibility (15 pts)
- Degree match (10 pts)
- Location / Remote match (10 pts)
- Freshness & Trust bonus (5 pts)

Optionally supports LLM-generated tailored advice when an API key is configured.
"""

from __future__ import annotations

from typing import Any

from app.services.skills import extract_skills, normalize_skill_list


def compute_match(profile: dict[str, Any] | None, job: dict[str, Any]) -> dict[str, Any]:
    if not profile:
        return {
            "score": None,
            "matched_skills": [],
            "missing_skills": job.get("skills") or [],
            "breakdown": {},
            "fit_label": "Complete profile to score",
        }

    user_skills = normalize_skill_list(profile.get("skills") or [])
    user_skills_low = {s.lower(): s for s in user_skills}
    job_skills = job.get("skills") or []

    # 1. Skills (45 pts)
    matched: list[str] = []
    missing: list[str] = []
    for sk in job_skills:
        if sk.lower() in user_skills_low:
            matched.append(sk)
        else:
            missing.append(sk)

    if job_skills:
        skill_ratio = len(matched) / len(job_skills)
        skill_pts = round(45 * min(1.0, skill_ratio * 1.15))  # slight generosity when covering core stack
    else:
        # Neutral baseline when JD didn't list explicit skills
        skill_pts = 30 if user_skills else 22

    # 2. Role Type fit (15 pts)
    target_roles = {r.lower() for r in (profile.get("target_role_types") or [])}
    job_role = (job.get("role_type") or "").lower()
    if not target_roles or job_role in target_roles:
        role_pts = 15
    elif job_role == "apprentice" and "internship" in target_roles:
        role_pts = 12
    elif job_role == "graduate" and "fresher" in target_roles:
        role_pts = 13
    else:
        role_pts = 4

    # 3. Batch eligibility (15 pts)
    user_batch = profile.get("batch_year")
    job_batches = job.get("eligible_batches") or []
    if not user_batch or not job_batches:
        batch_pts = 12  # open / unspecified batch
        batch_ok = True
    elif user_batch in job_batches:
        batch_pts = 15
        batch_ok = True
    else:
        batch_pts = 2
        batch_ok = False

    # 4. Degree match (10 pts)
    user_degree = (profile.get("degree") or "").lower()
    job_degrees = [d.lower() for d in (job.get("degrees") or [])]
    if not user_degree or not job_degrees:
        degree_pts = 8
        degree_ok = True
    elif any(user_degree in d or d in user_degree for d in job_degrees):
        degree_pts = 10
        degree_ok = True
    else:
        degree_pts = 3
        degree_ok = False

    # 5. Location match (10 pts)
    pref_locs = [l.lower() for l in (profile.get("preferred_locations") or [])]
    job_locs = " ".join(job.get("locations") or []).lower()
    if job.get("is_remote") or job.get("work_mode") == "remote":
        loc_pts = 10
    elif not pref_locs:
        loc_pts = 8
    elif any(p in job_locs for p in pref_locs) or "multiple" in job_locs or "pan india" in job_locs:
        loc_pts = 10
    else:
        loc_pts = 3

    # 6. Freshness & Trust (5 pts)
    age = job.get("age_days", 30)
    ghost = (job.get("ghost_signal") or {}).get("level", "none")
    trust_pts = 5 if (age <= 14 and ghost == "none") else 3 if (age <= 45 and ghost == "none") else 1 if ghost == "possible" else 0

    total = max(0, min(100, skill_pts + role_pts + batch_pts + degree_pts + loc_pts + trust_pts))
    if total >= 80:
        label = "Strong Fit"
    elif total >= 62:
        label = "Good Fit"
    elif total >= 45:
        label = "Partial Fit"
    else:
        label = "Stretch"

    return {
        "score": total,
        "fit_label": label,
        "matched_skills": matched,
        "missing_skills": missing,
        "batch_match": batch_ok,
        "degree_match": degree_ok,
        "breakdown": {
            "skills": {"score": skill_pts, "max": 45},
            "role_type": {"score": role_pts, "max": 15},
            "batch": {"score": batch_pts, "max": 15},
            "degree": {"score": degree_pts, "max": 10},
            "location": {"score": loc_pts, "max": 10},
            "freshness_trust": {"score": trust_pts, "max": 5},
        },
    }


def extract_text_from_file(filename: str, content: bytes) -> str:
    """Extract plain text from uploaded PDF, DOCX, TXT, or Markdown resume files."""
    import io

    low = (filename or "").lower()
    if low.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()

    if low.endswith(".docx"):
        from docx import Document

        doc = Document(io.BytesIO(content))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(c.text.strip() for c in row.cells if c.text.strip()))
        return "\n".join(parts).strip()

    if low.endswith((".txt", ".md")):
        return content.decode("utf-8", errors="ignore").strip()

    raise ValueError("Unsupported file type. Please upload a PDF, DOCX, TXT, or MD resume.")


def parse_resume_skills(text: str) -> dict[str, Any]:
    """Extract name, email, phone, skills, degree, batch, cities & role types from resume text."""
    import re

    skills = extract_skills(text)
    email_match = re.search(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}", text)
    phone_match = re.search(r"(?:\+91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}\b", text)

    # Heuristic candidate name: first clean non-header line with 2-4 title/alpha words
    detected_name = None
    skip_words = ("resume", "curriculum", "vitae", "cv", "profile", "summary", "objective", "education", "contact", "skills", "experience", "projects")
    for line in text.splitlines()[:12]:
        clean = re.sub(r"\s+", " ", line).strip(" |-–—•:")
        if not clean or len(clean) < 3 or len(clean) > 48:
            continue
        if any(w in clean.lower() for w in skip_words) or "@" in clean or any(ch.isdigit() for ch in clean):
            continue
        words = clean.split()
        if 1 <= len(words) <= 4 and all(re.match(r"^[A-Za-z.\']+$", w) for w in words):
            detected_name = clean.title() if clean.isupper() else clean
            break

    # Prefer latest graduation-like year (2024-2030)
    batch_candidates = [int(y) for y in re.findall(r"\b(202[4-9]|2030)\b", text)]
    detected_batch = max(batch_candidates) if batch_candidates else None

    degree = None
    for label, pat in (
        ("B.Tech / B.E.", r"b\.?\s*tech|b\.?\s*e\.?\b|bachelor of engineering|bachelor of technology|computer science engineering|bachelor of science in computer"),
        ("M.Tech / M.E.", r"m\.?\s*tech|m\.?\s*e\.?\b|master of technology|master of engineering"),
        ("MCA", r"\bm\.?\s*c\.?\s*a\.?\b|master of computer application"),
        ("BCA", r"\bb\.?\s*c\.?\s*a\.?\b|bachelor of computer application"),
        ("B.Sc", r"\bb\.?\s*sc\.?\b|bachelor of science"),
        ("M.Sc", r"\bm\.?\s*sc\.?\b|master of science"),
        ("MBA", r"\bm\.?\s*b\.?\s*a\.?\b|pgdm"),
        ("PhD", r"\bph\.?\s*d\.?\b|doctorate"),
    ):
        if re.search(pat, text, re.IGNORECASE):
            degree = label
            break

    # Preferred Indian cities mentioned in resume
    city_map = {
        "Bengaluru": r"\b(?:bengaluru|bangalore)\b",
        "Hyderabad": r"\bhyderabad\b",
        "Pune": r"\bpune\b",
        "Mumbai": r"\bmumbai\b",
        "Noida": r"\bnoida\b",
        "Gurugram": r"\b(?:gurugram|gurgaon)\b",
        "Chennai": r"\bchennai\b",
        "Delhi": r"\b(?:new delhi|delhi|ncr)\b",
        "Remote": r"\bremote\b",
    }
    cities = [city for city, pat in city_map.items() if re.search(pat, text, re.IGNORECASE)]

    # Target role types inferred from resume seniority / keywords
    low = text.lower()
    target_roles: list[str] = ["internship", "fresher", "graduate", "undergrad"]
    if "apprentice" in low:
        target_roles.append("apprentice")

    return {
        "detected_name": detected_name,
        "detected_email": email_match.group(0) if email_match else None,
        "detected_phone": phone_match.group(0) if phone_match else None,
        "skills": skills,
        "detected_batch": detected_batch,
        "detected_degree": degree,
        "detected_locations": cities or ["Bengaluru", "Hyderabad", "Pune", "Remote"],
        "detected_role_types": target_roles,
    }
