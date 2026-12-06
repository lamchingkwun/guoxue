"""Read-Only Tool 3: Bazi Dayun/Liunian & Western Astrology Transit/Solar-Arc Calculator.

Strictly enforces the ontology operational condition:
"先本命盘后行运" — requires a verified natal chart before computing fortune trends.
"""

from __future__ import annotations

import sys
from datetime import date, datetime, time, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_astro")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from lunar_python import Solar  # type: ignore[import-not-found]
import solar_arc as _legacy_solar_arc  # type: ignore[import-not-found]
import transit as _legacy_transit  # type: ignore[import-not-found]

from backend.ontology.rules import ZHI_CHONG
from backend.tools.astro_tool import PLANET_CN_MAP, SIGN_CN_MAP
from backend.tools.bazi_tool import GAN_WUXING, ZHI_WUXING


class PreconditionError(ValueError):
    """Raised when operational precondition (e.g., natal chart required first) is not met."""


def calc_bazi_fortune(
    *,
    bazi_chart: dict[str, Any] | None,
    gender: str | None,
    target_year: int | None = None,
) -> dict[str, Any]:
    """Compute Bazi Dayun (10-year major luck cycles) and Liunian (annual luck) using lunar-python."""
    if not bazi_chart or not bazi_chart.get("solar"):
        raise PreconditionError("计算大运流年前必须先完成已核验的八字本命盘排盘。")
    if gender not in {"male", "female"}:
        raise PreconditionError("大运顺逆排需要明确性别（男/女），请补充性别信息。")

    solar_str = bazi_chart["solar"]
    y, m, d = [int(x) for x in solar_str.split("-")]
    t_str = bazi_chart.get("time") or "00:00"
    h, mi = [int(x) for x in t_str.split(":")]

    solar = Solar.fromYmdHms(y, m, d, h, mi, 0)
    ec = solar.getLunar().getEightChar()
    ec.setSect(2)
    gender_code = 1 if gender == "male" else 0
    yun = ec.getYun(gender_code)

    forward = yun.isForward()
    start_solar = yun.getStartSolar().toYmd()
    dayun_raw = yun.getDaYun(10)

    dayun_list: list[dict[str, Any]] = []
    for dy in dayun_raw:
        gz = dy.getGanZhi()
        if not gz:
            continue
        dayun_list.append({
            "index": dy.getIndex(),
            "ganzhi": gz,
            "gan_wuxing": GAN_WUXING.get(gz[0], ""),
            "zhi_wuxing": ZHI_WUXING.get(gz[1], ""),
            "start_age": dy.getStartAge(),
            "end_age": dy.getEndAge(),
            "start_year": dy.getStartYear(),
            "end_year": dy.getEndYear(),
        })

    q_year = target_year or date.today().year
    if not (1900 <= q_year <= 2100):
        raise ValueError(f"流年目标年份 {q_year} 超出 1900–2100 支持范围。")

    # Liunian gan-zhi (mid-year June 15 guarantees post-Lichun gan-zhi of that calendar year)
    ln_ec = Solar.fromYmdHms(q_year, 6, 15, 12, 0, 0).getLunar().getEightChar()
    liunian_gz = ln_ec.getYear()
    ln_gan, ln_zhi = liunian_gz[0], liunian_gz[1]

    active_dayun = None
    for item in dayun_list:
        if item["start_year"] <= q_year <= item["end_year"]:
            active_dayun = item
            break

    # Cross-check interactions between Liunian & Natal chart
    natal_bazi = bazi_chart.get("bazi") or {}
    interactions: list[str] = []
    for pillar_label, key in (("年柱", "year"), ("月柱", "month"), ("日柱", "day"), ("时柱", "time")):
        pgz = natal_bazi.get(key)
        if not pgz:
            continue
        if pgz == liunian_gz:
            interactions.append(f"流年{liunian_gz}与本命{pillar_label}{pgz}伏吟（干支相同）")
        if ZHI_CHONG.get(ln_zhi) == pgz[1]:
            interactions.append(f"流年地支「{ln_zhi}」冲本命{pillar_label}地支「{pgz[1]}」（{ln_zhi}{pgz[1]}冲）")

    warnings = list(bazi_chart.get("warnings") or [])
    if not bazi_chart.get("has_time"):
        warnings.append("本命盘缺出生时辰：起运具体天数存在数小时级误差，大运序列与流年干支仍可作常规参考。")

    return {
        "system": "bazi_fortune",
        "natal_solar": solar_str,
        "gender": gender,
        "direction": "顺排" if forward else "逆排",
        "start_age_detail": f"{yun.getStartYear()}岁{yun.getStartMonth()}个月{yun.getStartDay()}天起运",
        "start_solar": start_solar,
        "dayun_list": dayun_list[:8],
        "target_year": q_year,
        "active_dayun": active_dayun,
        "liunian": {
            "year": q_year,
            "ganzhi": liunian_gz,
            "gan_wuxing": GAN_WUXING.get(ln_gan, ""),
            "zhi_wuxing": ZHI_WUXING.get(ln_zhi, ""),
            "interactions_with_natal": interactions,
        },
        "warnings": warnings,
    }


def calc_astro_fortune(
    *,
    astro_chart: dict[str, Any] | None,
    target_date: str | None = None,
    target_time: str | None = None,
    tz_name: str | None = None,
    include_solar_arc: bool = False,
) -> dict[str, Any]:
    """Compute Western Astrology transits (and optional solar arc) against a verified natal chart."""
    if not astro_chart or not astro_chart.get("planets"):
        raise PreconditionError("推演占星行运前必须先完成已核验的占星本命盘排盘。")

    t_date_str = target_date or date.today().isoformat()
    parts = t_date_str.split("-")
    ty, tm, td = int(parts[0]), int(parts[1]), int(parts[2])
    if not (1885 <= ty <= 2098):
        raise ValueError(f"占星行运仅支持 1885–2098 年，输入年份 {ty} 超出范围。")

    has_clock = bool(target_time)
    if target_time:
        tp = target_time.split(":")
        t_clock = time(int(tp[0]), int(tp[1]))
    else:
        t_clock = time(12, 0)

    zone = ZoneInfo(tz_name) if tz_name else timezone.utc
    moment = datetime.combine(date(ty, tm, td), t_clock, tzinfo=zone)

    transit_res = _legacy_transit.build_transit(
        natal=astro_chart,
        moment=moment,
        orb_preset="tight",
        include_minor=False,
    )
    if not has_clock:
        transit_res["warnings"].append("未提供行运精确时刻，按 12:00 计算；月亮行运精度受此限制。")

    # Enrich with Chinese labels for top hits
    heavy_hits = []
    for hit in (transit_res.get("aspects_to_natal") or [])[:12]:
        heavy_hits.append({
            **hit,
            "a_cn": PLANET_CN_MAP.get(hit["a"], hit["a"]),
            "b_cn": PLANET_CN_MAP.get(hit["b"], hit["b"]),
        })

    transiting_summary = {}
    for pname, pdata in (transit_res.get("transiting_planets") or {}).items():
        transiting_summary[pname] = {
            "planet_cn": PLANET_CN_MAP.get(pname, pname),
            "sign": pdata.get("sign"),
            "sign_cn": pdata.get("sign_cn") or SIGN_CN_MAP.get(pdata.get("sign", ""), ""),
            "formatted": pdata.get("formatted"),
            "retrograde": pdata.get("retrograde", False),
            "natal_house": pdata.get("natal_house"),
        }

    solar_arc_res = None
    if include_solar_arc:
        solar_arc_res = _legacy_solar_arc.build_directions(
            natal=astro_chart,
            target_date=date(ty, tm, td),
            orb=1.0,
            include_minor=False,
        )

    return {
        "system": "astro_fortune",
        "target_date": t_date_str,
        "target_utc": transit_res["target_utc"],
        "orb_note": transit_res["orb_note"],
        "transiting_summary": transiting_summary,
        "top_aspects": heavy_hits,
        "heavy_aspects": [h for h in heavy_hits if h.get("weight") == "重"],
        "solar_arc": solar_arc_res,
        "warnings": transit_res.get("warnings", []),
    }
