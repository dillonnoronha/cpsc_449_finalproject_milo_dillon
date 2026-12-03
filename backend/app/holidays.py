"""Public holiday lookups using the free Nager.Date API (https://date.nager.at).

This is our public (no key needed) third-party API integration.
The dashboard uses it to warn when a task is due on or near a holiday.
"""
import os
from datetime import date, timedelta

import httpx
from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel

router = APIRouter(prefix="/holidays", tags=["holidays"])

# Holidays don't change, so we remember each (year, country) answer
# instead of calling Nager.Date again on every request.
_cache: dict[tuple[int, str], list["Holiday"]] = {}


class Holiday(BaseModel):
    """One public holiday, as we send it to the frontend."""

    date: date
    local_name: str
    name: str
    country_code: str


class HolidayCheck(BaseModel):
    """The answer to 'is this due date on or near a holiday?'."""

    date: date
    country_code: str
    is_holiday: bool
    window_days: int
    nearby_holidays: list[Holiday]


def get_public_holidays(year: int, country_code: str) -> list[Holiday]:
    """Return every public holiday for one year and country (cached after the first call)."""
    key = (year, country_code)
    if key in _cache:
        return _cache[key]

    base_url = os.environ.get("NAGER_DATE_BASE_URL", "https://date.nager.at/api/v3")
    url = f"{base_url}/PublicHolidays/{year}/{country_code}"
    try:
        response = httpx.get(url, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach the holiday service.") from None

    # Nager.Date answers 404 for an unknown country and 204 when it has no data.
    if response.status_code in (204, 404):
        return []
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="The holiday service returned an error.")

    holidays = [
        Holiday(
            date=item["date"],
            local_name=item["localName"],
            name=item["name"],
            country_code=item["countryCode"],
        )
        for item in response.json()
    ]
    _cache[key] = holidays
    return holidays


def holidays_near(day: date, country_code: str, window_days: int) -> list[Holiday]:
    """Return the holidays that fall within `window_days` before or after `day`."""
    start = day - timedelta(days=window_days)
    end = day + timedelta(days=window_days)
    found: list[Holiday] = []
    # The window can cross New Year, so look at every year it touches.
    for year in range(start.year, end.year + 1):
        found.extend(h for h in get_public_holidays(year, country_code) if start <= h.date <= end)
    return found


def pick_country(country: str | None) -> str:
    """Use the country the caller asked for, or the default one (US)."""
    return (country or os.environ.get("DEFAULT_COUNTRY_CODE", "US")).upper()


@router.get("/check", response_model=HolidayCheck)
def check_date(
    day: date = Query(alias="date", description="Due date to check, YYYY-MM-DD"),
    country: str | None = Query(default=None, min_length=2, max_length=2),
    window_days: int = Query(default=3, ge=0, le=14),
):
    """GET /holidays/check?date=2026-11-26 — is this date on or near a public holiday?"""
    country_code = pick_country(country)
    nearby = holidays_near(day, country_code, window_days)
    return HolidayCheck(
        date=day,
        country_code=country_code,
        is_holiday=any(h.date == day for h in nearby),
        window_days=window_days,
        nearby_holidays=nearby,
    )


@router.get("/{year}", response_model=list[Holiday])
def list_holidays(
    year: int = Path(ge=1975, le=2075),
    country: str | None = Query(default=None, min_length=2, max_length=2),
):
    """GET /holidays/2026 — list every public holiday in that year."""
    return get_public_holidays(year, pick_country(country))
