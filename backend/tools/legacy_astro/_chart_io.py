"""Reading charts back in, and computing a sky for an arbitrary moment.

`natal_chart.py` writes JSON; `transit.py`, `synastry.py` and `solar_arc.py` read
it. This module is the one place that knows that shape, so the contract cannot
drift between them.
"""

from __future__ import annotations

from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from _astro_core import PLANETS, SIGNS, all_positions, format_position, jd_from_datetime, sign_of
from _common import EXIT_BAD_ARGS, fail

#: Only ASC and MC enter aspect work. DSC and IC are their exact opposites, so
#: including them would report every angular aspect twice (an ASC trine is
#: necessarily a DSC sextile) and inflate any count built on the result.
ANGLE_NAMES = ("ASC", "MC")

#: The full four, for display.
ALL_ANGLES = ("ASC", "MC", "DSC", "IC")


def validate_chart(chart: dict, required: tuple[str, ...] = PLANETS,
                   what: str = "本命盘") -> dict:
    """Assert a JSON blob really is a natal chart, and return its planets.

    Every script here consumes another's JSON. Without this, handing `transit.py`
    output to `--chart` yields an empty-but-plausible reading -- zero resonances,
    zero element counts -- which is indistinguishable from the honest "these cards
    do not touch your chart" result the skill promises to report. A wrong file
    must fail loudly, not quietly answer a different question.
    """
    planets = chart.get("planets")
    if not isinstance(planets, dict) or not planets:
        fail(f"{what} JSON 缺少 planets 字段（是不是传错了文件？"
             f"应传 natal_chart.py --json 的输出）", EXIT_BAD_ARGS)

    missing = [name for name in required if name not in planets]
    if missing:
        fail(f"{what} JSON 缺少行星：{'、'.join(missing)}", EXIT_BAD_ARGS)
    return planets


def points_from_chart(chart: dict, include_angles: bool = False) -> dict:
    """Chart JSON -> {name: {lon, speed}} suitable for the aspect engine."""
    planets = validate_chart(chart)

    points = {name: {"lon": body["lon"], "speed": body.get("speed")}
              for name, body in planets.items() if name in PLANETS}

    if include_angles and chart.get("angles"):
        for name in ANGLE_NAMES:
            points[name] = {"lon": chart["angles"][name]["lon"], "speed": None}
    return points


def target_moment(date_str: str, time_str: str | None, tz_name: str | None) -> datetime:
    """Build an aware datetime for a transit/progression target."""
    from _common import parse_date_arg, parse_time_arg

    target_date = parse_date_arg(date_str)
    target_time = parse_time_arg(time_str) if time_str else time(12, 0)

    if tz_name is None:
        return datetime.combine(target_date, target_time, tzinfo=timezone.utc)
    try:
        return datetime.combine(target_date, target_time, tzinfo=ZoneInfo(tz_name))
    except (ZoneInfoNotFoundError, ValueError):
        fail(f"未知时区 {tz_name!r}（需 IANA 名称，如 Asia/Shanghai）")


def sky_at(moment: datetime) -> tuple[float, dict]:
    """Every planet's position at a moment. Returns (jd_ut, positions)."""
    jd_ut = jd_from_datetime(moment)
    return jd_ut, all_positions(jd_ut, PLANETS)


def describe(lon: float) -> dict:
    """A longitude, rendered every way the reading might want it."""
    index, _ = sign_of(lon)
    return {"lon": lon, "sign": SIGNS[index], "formatted": format_position(lon)}
