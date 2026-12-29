"""Clean-room ATS fetcher registry for FresherRadar IN."""

from app.fetchers import (  # noqa: F401
    ashby,
    freshteam,
    greenhouse,
    keka,
    lever,
    smartrecruiters,
    workable,
    workday,
    zoho_recruit,
)
from app.fetchers.base import FetchError, get_fetcher

__all__ = ["FetchError", "get_fetcher"]
