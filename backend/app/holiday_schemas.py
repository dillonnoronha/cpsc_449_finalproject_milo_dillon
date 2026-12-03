"""Response shapes for the holiday routes.

Kept in their own file so they don't get mixed up with the task/user
schemas in schemas.py.
"""
from datetime import date

from pydantic import BaseModel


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
