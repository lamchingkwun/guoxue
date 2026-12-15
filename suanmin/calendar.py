"""Keep the SDK and web app on the same calendar implementations."""

from __future__ import annotations

import re
from datetime import date as Date
from pathlib import Path
from typing import Any, Literal

# Wheels carry just these engines in a private namespace. In a source
# checkout use the originals, without importing backend.config or main.
if Path(__file__).with_name("_tools").is_dir():
    from ._tools.bazi_tool import calc_bazi
    from ._tools.legacy_zhanshi.almanac import compute
    from ._tools.ziwei_tool import calc_ziwei
else:
    from backend.tools.bazi_tool import calc_bazi
    from backend.tools.legacy_zhanshi.almanac import compute
    from backend.tools.ziwei_tool import calc_ziwei


def _validate(date: str, time: str | None, calendar: str = "solar", leap: bool = False) -> None:
    if not isinstance(date, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", date):
        raise ValueError("Expected YYYY-MM-DD.")
    year, month, day = map(int, date.split("-"))
    if not 1900 <= year <= 2100:
        raise ValueError("Supported years: 1900–2100.")
    if calendar not in ("solar", "lunar") or type(leap) is not bool or (leap and calendar != "lunar"):
        raise ValueError("Use solar or lunar. A leap month requires lunar.")
    if calendar == "solar":
        Date(year, month, day)
    elif not (1 <= month <= 12 and 1 <= day <= 30):
        raise ValueError("Invalid lunar date.")
    if time is not None and (
        not isinstance(time, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", time)
    ):
        raise ValueError("Expected HH:MM (00:00–23:59).")


def bazi(
    date: str,
    time: str | None = None,
    *,
    calendar: Literal["solar", "lunar"] = "solar",
    leap: bool = False,
    late_zi: Literal["same_day", "next_day"] = "same_day",
) -> dict[str, Any]:
    """Calculate pillars at the supplied clock time. Missing time leaves the hour pillar empty."""
    _validate(date, time, calendar, leap)
    if late_zi not in ("same_day", "next_day"):
        raise ValueError("Use same_day or next_day for late_zi.")
    return calc_bazi(
        birth_date=date, birth_time=time, calendar=calendar,
        is_leap_month=leap, late_zi_mode=late_zi,
    )


def ziwei(date: str, time: str) -> dict[str, Any]:
    """Calculate twelve palaces from a Gregorian date and an explicit clock time."""
    _validate(date, time)
    if time is None:
        raise ValueError("A clock time is required for ziwei.")
    return calc_ziwei(birth_date=date, birth_time=time)


def almanac(date: str, time: str | None = None) -> dict[str, Any]:
    """Return the Gregorian day's almanac without requesting weather or location."""
    _validate(date, time)
    hour, minute = map(int, time.split(":")) if time else (None, None)
    try:
        return compute(Date.fromisoformat(date), hour, minute, want_cast=False)
    except SystemExit as exc:
        raise RuntimeError("The bundled lunar calendar could not be loaded.") from exc
