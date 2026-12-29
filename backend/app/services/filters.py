"""India location matching, early-career role detection, and category classification.

All matching is whole-word and case-insensitive so "India" never matches "Indiana",
"intern" never matches "internal" or "international", and "ai" never matches "paid".
"""

from __future__ import annotations

import re

from app.models import Category, RawPosting, RoleType


def _words(*phrases: str) -> re.Pattern[str]:
    alternation = "|".join(re.escape(p) if "(" in p or "+" in p else p for p in sorted(phrases, key=len, reverse=True))
    return re.compile(rf"(?<![^\W_])(?:{alternation})(?![^\W_])", re.IGNORECASE)


INDIA = _words(
    "india",
    "ind",
    "bengaluru",
    "bangalore",
    "hyderabad",
    "pune",
    "mumbai",
    "navi mumbai",
    "thane",
    "gurugram",
    "gurgaon",
    "noida",
    "greater noida",
    "delhi",
    "new delhi",
    "ncr",
    "delhi ncr",
    "chennai",
    "kolkata",
    "ahmedabad",
    "gandhinagar",
    "sanand",
    "kochi",
    "cochin",
    "thiruvananthapuram",
    "trivandrum",
    "jaipur",
    "indore",
    "chandigarh",
    "mohali",
    "panchkula",
    "coimbatore",
    "mysuru",
    "mysore",
    "nagpur",
    "bhopal",
    "bhubaneswar",
    "visakhapatnam",
    "vizag",
    "vadodara",
    "surat",
    "lucknow",
    "patna",
    "dehradun",
    "mangaluru",
    "mangalore",
    "pan india",
    "pan-india",
)

INTERNSHIP = _words(
    "intern",
    "interns",
    "internship",
    "internships",
    "summer analyst",
    "summer associate",
    "co-op",
    "coop",
    "industrial trainee",
    "winter intern",
    "summer intern",
    "research intern",
)

APPRENTICE = _words("apprentice", "apprenticeship")

FRESHER = _words(
    "fresher",
    "freshers",
    "entry level",
    "entry-level",
    "junior",
    "jr",
    "trainee",
    "graduate engineer trainee",
    "get",
    "management trainee",
    "sde 1",
    "sde-1",
    "sde i",
    "swe 1",
    "swe-1",
    "software engineer i",
    "software engineer 1",
    "associate software",
    "associate engineer",
    "associate analyst",
    "associate developer",
    "associate consultant",
    "systems engineer trainee",
    "analyst trainee",
    "graduate trainee",
    "0-1 year",
    "0-1 years",
    "0 - 1 year",
    "0 to 1 year",
    "0-2 years",
    "0 to 2 years",
    "no experience",
)

GRADUATE = _words(
    "new grad",
    "new graduate",
    "graduate",
    "university grad",
    "university talent",
    "campus hire",
    "campus hiring",
    "campus recruitment",
    "early career",
    "early talent",
    "recent graduate",
    "b.tech",
    "btech",
    "b.e.",
    "m.tech",
    "mtech",
    "mca",
    "bca",
    "graduate program",
    "graduate programme",
    "university recruiting",
)

UNDERGRAD = _words(
    "undergrad",
    "undergraduate",
    "pre-final year",
    "prefinal year",
    "final year",
    "student",
    "students",
    "2026 batch",
    "2027 batch",
    "2028 batch",
    "2029 batch",
    "batch of 2026",
    "batch of 2027",
    "batch of 2028",
    "batch of 2029",
    "bachelor",
    "bachelors",
    "b.sc",
    "bsc",
)

OFF_CAMPUS = _words(
    "off campus",
    "off-campus",
    "hiring challenge",
    "hackathon",
    "coding challenge",
    "walk-in",
    "walk in",
    "recruitment drive",
    "hiring drive",
    "mega drive",
)

SENIORITY_BLOCK = _words(
    "senior",
    "sr",
    "staff",
    "principal",
    "lead",
    "leader",
    "team lead",
    "tech lead",
    "manager",
    "engineering manager",
    "director",
    "vp",
    "vice president",
    "head of",
    "architect",
    "distinguished",
    "fellow",
)

HIGH_EXP_RE = re.compile(
    r"\b(?:[3-9]|[1-3]\d)\s*(?:\+|[-–]\s*\d+|\s+to\s+\d+)?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
URL_HIGH_EXP_RE = re.compile(r"[-/](?:[3-9]|[1-3]\d)-to-\d+-years?(?:[-/?#]|$)", re.IGNORECASE)
EXPERIENCE_FIELD_RE = re.compile(
    r"experience\s*[:\-]\s*(\d{1,2})\s*(?:[-–to]+\s*(\d{1,2}))?\s*(?:\+)?\s*(?:yrs?|years?)",
    re.IGNORECASE,
)

INTERN_LAST = re.compile(r"(?<![^\W_])interns?(?=\s*(?:$|[-–—/|,:;()\[]))", re.IGNORECASE)

CATEGORY_KEYWORDS: list[tuple[Category, re.Pattern[str]]] = [
    (
        Category.quant,
        re.compile(r"\b(?:quant\w*|trading|trader|algorithmic|hft|quantitative)\b", re.IGNORECASE),
    ),
    (
        Category.security,
        _words(
            "security",
            "cyber security",
            "cybersecurity",
            "infosec",
            "appsec",
            "soc analyst",
            "penetration",
            "pentest",
            "threat",
            "vulnerability",
        ),
    ),
    (
        Category.cloud_devops,
        _words(
            "devops",
            "devsecops",
            "sre",
            "site reliability",
            "cloud engineer",
            "cloud platform",
            "kubernetes",
            "platform engineer",
            "infrastructure",
            "terraform",
            "docker",
            "aws engineer",
            "azure engineer",
            "gcp engineer",
        ),
    ),
    (
        Category.data_ml,
        _words(
            "data science",
            "data scientist",
            "data engineer",
            "data engineering",
            "data analyst",
            "data analytics",
            "analytics",
            "business intelligence",
            "bi analyst",
            "machine learning",
            "deep learning",
            "ml",
            "ai",
            "genai",
            "llm",
            "artificial intelligence",
            "nlp",
            "computer vision",
            "research scientist",
            "applied scientist",
            "applied science",
            "applied sciences",
            "research sciences",
            "research phd",
        ),
    ),
    (
        Category.hardware,
        _words(
            "hardware",
            "vlsi",
            "asic",
            "fpga",
            "rtl",
            "embedded",
            "silicon",
            "chip",
            "analog",
            "circuit",
            "firmware",
            "physical design",
            "design verification",
            "electrical",
            "electronics",
            "semiconductor",
            "hw",
            "pcb",
            "iot",
        ),
    ),
    (
        Category.product,
        _words(
            "product manager",
            "product management",
            "associate product manager",
            "apm",
            "product analyst",
            "product specialist",
            "product design",
            "product designer",
            "ux",
            "ui/ux",
            "ui designer",
            "graphic design",
        ),
    ),
    (
        Category.swe,
        _words(
            "software",
            "sde",
            "swe",
            "developer",
            "backend",
            "back-end",
            "frontend",
            "front-end",
            "full stack",
            "full-stack",
            "fullstack",
            "mobile",
            "android",
            "ios",
            "flutter",
            "react",
            "node",
            "java",
            "python",
            "sdet",
            "qa",
            "quality engineer",
            "test engineer",
            "automation engineer",
            "test automation",
            "programmer",
            "coder",
            "web dev",
            "dsa",
            "technical content",
            "technical support",
            "systems engineer",
            "solution engineer",
        ),
    ),
    (
        Category.core,
        _words(
            "mechanical",
            "aerospace",
            "aeronautical",
            "civil",
            "chemical",
            "manufacturing",
            "industrial",
            "robotics",
            "mechatronics",
            "maintenance",
            "automotive",
            "structural",
            "cad",
            "energy",
        ),
    ),
    (
        Category.finance,
        _words(
            "finance",
            "financial",
            "accounting",
            "accountant",
            "audit",
            "tax",
            "equity research",
            "investment banking",
            "chartered accountant",
            "ca intern",
        ),
    ),
    (
        Category.hr,
        _words(
            "human resources",
            "hr",
            "talent acquisition",
            "recruiter",
            "recruiting",
            "people ops",
        ),
    ),
    (
        Category.marketing,
        _words(
            "marketing",
            "seo",
            "social media",
            "content writer",
            "copywriter",
            "growth",
            "brand",
            "digital marketing",
            "pr",
            "public relations",
        ),
    ),
    (
        Category.business,
        _words(
            "sales",
            "business development",
            "bda",
            "bdr",
            "sdr",
            "operations",
            "supply chain",
            "procurement",
            "legal",
            "customer success",
            "account executive",
            "logistics",
        ),
    ),
]


def is_india_location(locations: list[str], is_remote: bool = False) -> bool:
    if not locations:
        return is_remote
    return any(INDIA.search(loc) for loc in locations)


def is_internship(title: str) -> bool:
    """Backward-compatible helper required by Workday fetcher."""
    if not INTERNSHIP.search(title) and not APPRENTICE.search(title):
        return False
    if SENIORITY_BLOCK.search(title) and not INTERN_LAST.search(title):
        return False
    return True


def classify_role_type(
    title: str,
    description: str | None = None,
    employment_type: str | None = None,
) -> RoleType:
    """Classify posting into Indian early-career role tiers."""
    desc_head = (description or "")[:1500]
    if employment_type == "internship" or INTERNSHIP.search(title):
        return RoleType.internship
    if APPRENTICE.search(title):
        return RoleType.apprentice
    if OFF_CAMPUS.search(title):
        return RoleType.off_campus
    if FRESHER.search(title):
        return RoleType.fresher
    if GRADUATE.search(title):
        return RoleType.graduate
    if UNDERGRAD.search(title):
        return RoleType.undergrad
    # Fall back to description signals for generic titles like "Engineer" or "Analyst"
    if INTERNSHIP.search(desc_head):
        return RoleType.internship
    if FRESHER.search(desc_head):
        return RoleType.fresher
    if GRADUATE.search(desc_head):
        return RoleType.graduate
    if UNDERGRAD.search(desc_head):
        return RoleType.undergrad
    return RoleType.other


def has_high_experience(title: str, description: str | None = None, url: str | None = None) -> bool:
    """True when posting explicitly requires >= 3 years experience (URL slug, Experience field, or range)."""
    if url and URL_HIGH_EXP_RE.search(url):
        return True
    blob = f"{title}\n{(description or '')[:2500]}"
    m = EXPERIENCE_FIELD_RE.search(blob)
    if m and int(m.group(1)) >= 3:
        return True
    for hit in HIGH_EXP_RE.finditer(blob):
        ctx = blob[max(0, hit.start() - 30) : min(len(blob), hit.end() + 25)].lower()
        if any(skip in ctx for skip in ("ago", "founded", "established", "history", "over the last", "next 3", "next 5", "for 5 years", "50 years", "20 years", "100 years", "bond", "agreement")):
            continue
        return True
    return False


def is_early_career(posting: RawPosting) -> bool:
    """True if posting targets Indian interns, apprentices, freshers, graduates, or undergrads."""
    title = posting.title
    # Block clearly senior titles unless explicitly closing with "Intern"
    if SENIORITY_BLOCK.search(title) and not INTERN_LAST.search(title):
        return False
    # Hard experience gate: reject 3+ year roles even if title says "Trainee"/"Developer"/"Engineer"
    if has_high_experience(title, posting.description, posting.url):
        return False
    if posting.employment_type == "internship":
        return True
    role_type = classify_role_type(title, posting.description, posting.employment_type)
    if role_type != RoleType.other:
        return True
    return False


def classify_category(
    title: str,
    department: str | None = None,
    description: str | None = None,
) -> Category:
    for text in (title, department or ""):
        if not text:
            continue
        for category, pattern in CATEGORY_KEYWORDS:
            if pattern.search(text):
                return category
    if description:
        head = description[:600]
        for category, pattern in CATEGORY_KEYWORDS:
            if category in (
                Category.swe,
                Category.data_ml,
                Category.security,
                Category.cloud_devops,
                Category.hardware,
                Category.quant,
                Category.product,
            ) and pattern.search(head):
                return category
    return Category.other


_NON_IT_CATEGORIES = frozenset(
    {
        Category.finance.value,
        Category.hr.value,
        Category.marketing.value,
        Category.business.value,
        Category.non_tech.value,
    }
)
_NON_IT_TITLE_RE = re.compile(
    r"\b(?:sales|business development|bda|bdr|sdr|marketing|digital marketing|seo|social media|content writ\w*|copywrit\w*|hr|human resource\w*|recruit\w*|talent acquisition|finance|financial|account(?:ing|ant|s)?|audit|tax|operations|ops|supply chain|logistics|procurement|legal|customer support|customer success|telecall\w*|counselor|counsellor|brand|pr|public relations|video edit\w*|graphic design\w*|campus relations|event)\b",
    re.IGNORECASE,
)


def classify_domain(category: str, title: str, description: str | None = None) -> str:
    """Classify any job cleanly as 'IT' or 'Non-IT' for dual-track recommendations."""
    cat_low = (category or "").lower()
    if cat_low in _NON_IT_CATEGORIES:
        return "Non-IT"
    if _NON_IT_TITLE_RE.search(title or "") and cat_low not in (
        Category.swe.value,
        Category.data_ml.value,
        Category.security.value,
        Category.cloud_devops.value,
        Category.hardware.value,
        Category.quant.value,
    ):
        return "Non-IT"
    return "IT"
