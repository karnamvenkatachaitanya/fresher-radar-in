"""Pydantic models and configuration contracts for FresherRadar IN."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import (
    AfterValidator,
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


def _to_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


UtcDatetime = Annotated[AwareDatetime, AfterValidator(_to_utc)]
BatchYear = Annotated[int, Field(ge=2000, le=2100)]

Source = Literal[
    "greenhouse",
    "lever",
    "ashby",
    "smartrecruiters",
    "workday",
    "eightfold",
    "oracle_hcm",
    "phenom",
    "keka",
    "zoho_recruit",
    "freshteam",
    "workable",
    "successfactors",
    "unstop",
    "internshala",
    "linkedin",
    "indeed",
    "naukri",
    "glassdoor",
    "google",
    "instahyre",
    "remotive",
    "remoteok",
    "custom",
    "community",
]

AGGREGATOR_SOURCES = frozenset(
    {
        "unstop",
        "internshala",
        "linkedin",
        "indeed",
        "naukri",
        "glassdoor",
        "google",
        "instahyre",
        "remotive",
        "remoteok",
        "community",
    }
)
SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"

REQUIRED_ATS_CONFIG: dict[str, tuple[str, ...]] = {
    "greenhouse": ("board_token",),
    "lever": ("site",),
    "ashby": ("site",),
    "smartrecruiters": ("company_id",),
    "workday": ("host", "tenant", "site"),
    "eightfold": ("host", "domain"),
    "oracle_hcm": ("host", "site"),
    "keka": ("host",),
    "zoho_recruit": ("host",),
    "freshteam": ("host",),
    "workable": ("account",),
    "successfactors": ("host",),
}


class AtsType(StrEnum):
    greenhouse = "greenhouse"
    lever = "lever"
    ashby = "ashby"
    smartrecruiters = "smartrecruiters"
    workday = "workday"
    eightfold = "eightfold"
    oracle_hcm = "oracle_hcm"
    phenom = "phenom"
    keka = "keka"
    zoho_recruit = "zoho_recruit"
    freshteam = "freshteam"
    workable = "workable"
    successfactors = "successfactors"
    unstop = "unstop"
    custom = "custom"
    unknown = "unknown"


class RoleType(StrEnum):
    internship = "internship"
    fresher = "fresher"
    graduate = "graduate"
    undergrad = "undergrad"
    apprentice = "apprentice"
    off_campus = "off_campus"
    other = "other"


class Category(StrEnum):
    swe = "swe"
    data_ml = "data_ml"
    quant = "quant"
    hardware = "hardware"
    product = "product"
    core = "core"
    security = "security"
    cloud_devops = "cloud_devops"
    other = "other"
    finance = "finance"
    hr = "hr"
    marketing = "marketing"
    business = "business"
    non_tech = "non_tech"


NON_TECH_CATEGORIES = frozenset(
    {Category.finance, Category.hr, Category.marketing, Category.business, Category.non_tech}
)


class Status(StrEnum):
    open = "open"
    closed = "closed"


class Term(StrEnum):
    summer = "summer"
    winter = "winter"
    six_month = "six_month"
    full_time = "full_time"
    other = "other"
    unknown = "unknown"


class WorkMode(StrEnum):
    remote = "remote"
    hybrid = "hybrid"
    onsite = "onsite"
    unknown = "unknown"


class GhostLevel(StrEnum):
    none = "none"
    possible = "possible"
    likely = "likely"


class ApplicationStage(StrEnum):
    saved = "saved"
    applied = "applied"
    oa = "oa"
    interview = "interview"
    offer = "offer"
    rejected = "rejected"
    ghosted = "ghosted"


class _Model(BaseModel):
    model_config = ConfigDict(extra="ignore")


HOSTNAME = re.compile(r"(?=.{1,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")

CompanyTag = Literal[
    "Big Tech",
    "Startup",
    "Fintech",
    "SaaS",
    "AI",
    "Quant",
    "Semiconductor",
    "Bank",
    "Finance",
    "Industrial",
    "Consumer",
    "Consulting",
    "Media",
    "EdTech",
    "Other",
]


class Company(_Model):
    """One entry in data/companies.yaml."""

    name: str
    slug: str = Field(pattern=SLUG_PATTERN)
    tier: Literal[1, 2] = 2
    ats: AtsType
    ats_config: dict[str, Any] = Field(default_factory=dict)
    careers_url: str | None = Field(default=None, pattern=r"^https?://\S+$")
    enabled: bool = False
    notes: str | None = None
    check_every_minutes: int = Field(default=15, ge=15, le=1440)
    exclude_titles: list[str] = Field(default_factory=list)
    non_tech_titles: list[str] = Field(default_factory=list)
    link_hosts: list[str] = Field(default_factory=list)
    tag: str | None = None

    @model_validator(mode="after")
    def _check_ats_and_config(self) -> Company:
        for pattern in self.exclude_titles + self.non_tech_titles:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise ValueError(f"company {self.slug!r}: bad title pattern: {exc}") from exc
        for host in self.link_hosts:
            if not HOSTNAME.fullmatch(host):
                raise ValueError(f"company {self.slug!r}: bad link_hosts entry {host!r}")
        if self.enabled and self.ats == AtsType.unknown:
            raise ValueError(f"company {self.slug!r} is enabled but ats is 'unknown'")
        missing = [k for k in REQUIRED_ATS_CONFIG.get(self.ats, ()) if not self.ats_config.get(k)]
        if missing:
            raise ValueError(f"company {self.slug!r} ({self.ats}) is missing ats_config: {missing}")
        return self


class RawPosting(_Model):
    """A posting returned by any fetcher (direct ATS or aggregator), before enrichment."""

    company_slug: str
    source: Source
    external_id: str
    title: str
    locations: list[str] = Field(default_factory=list)
    is_remote: bool = False
    url: str
    date_posted: date | None = None
    description: str | None = Field(default=None, exclude=True, repr=False)
    department: str | None = Field(default=None, exclude=True, repr=False)
    # Extended fields supported by Unstop and enriched ATS adapters:
    company_name: str | None = None
    work_mode: WorkMode = WorkMode.unknown
    employment_type: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    salary_period: str | None = None  # "month" | "year"
    application_deadline: date | None = None


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r}", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep)


def load_companies(path: Path) -> list[Company]:
    raw = yaml.load(path.read_text(encoding="utf-8"), Loader=_UniqueKeyLoader) or {}
    return [Company.model_validate(entry) for entry in raw.get("companies") or []]
