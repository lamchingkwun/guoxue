"""Read-Only Tool 4: Chinese Almanac (Huangli) & Natal-Conflict Zeri Tool.

Wraps Know-your-fate's offline almanac.py, adds mechanical Bazi-conflict checking,
and isolates optional network weather queries behind an independent short timeout
so timeouts/offline failures NEVER discard the deterministic Almanac output.
"""

from __future__ import annotations

import asyncio
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_zhanshi")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import almanac as _legacy_almanac  # type: ignore[import-not-found]
import geoweather as _legacy_weather  # type: ignore[import-not-found]

from backend.ontology.rules import evaluate_almanac_bazi_conflicts


def _fetch_weather_sync(place: str, d: date, hour: int | None) -> dict[str, Any]:
    return _legacy_weather.compute(place, d, hour)


async def query_almanac(
    *,
    target_date: str,
    target_time: str | None = None,
    activity: str | None = None,
    bazi_chart: dict[str, Any] | None = None,
    target_place: str | None = None,
    want_cast_meihua: bool = False,
    enable_network_weather: bool = True,
    weather_timeout_seconds: float = 3.5,
    inject_weather_timeout: bool = False,
    inject_weather_error: bool = False,
) -> dict[str, Any]:
    """Compute deterministic Huangli almanac, mechanical natal conflicts, and graceful weather."""
    parts = target_date.strip().split("-")
    if len(parts) != 3:
        raise ValueError(f"日期格式错误「{target_date}」，需为 YYYY-MM-DD。")
    y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    if not (1900 <= y <= 2100):
        raise ValueError(f"黄历择日仅支持 1900–2100 年，输入年份 {y} 超出范围。")
    g = date(y, m, d)

    hour = minute = None
    if target_time:
        tp = target_time.strip().split(":")
        if len(tp) != 2 or not all(x.isdigit() for x in tp):
            raise ValueError("黄历时间应为 HH:MM。")
        hour, minute = int(tp[0]), int(tp[1])
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError("黄历时间应在 00:00 至 23:59 之间。")

    warnings: list[str] = []
    if want_cast_meihua and hour is None:
        want_cast_meihua = False
        warnings.append("未提供具体时刻，无法进行梅花易数时间起卦，已保留完整黄历择日结果。")

    try:
        alm = _legacy_almanac.compute(g, hour, minute, want_cast=want_cast_meihua)
    except SystemExit as exc:
        raise ValueError(f"黄历计算失败：{exc}") from exc

    if alm.get("year_boundary_note"):
        warnings.append(alm["year_boundary_note"])

    # Optional weather layer with strict timeout/error isolation
    weather_data: dict[str, Any] | None = None
    weather_status = "skipped_no_place"
    if target_place:
        if inject_weather_timeout:
            weather_status = "timeout_degraded"
            warnings.append(f"天气服务超时（>{weather_timeout_seconds}s，故障注入）：已跳过天时层，完整保留黄历与本命冲突核验结果。")
        elif inject_weather_error:
            weather_status = "error_degraded"
            warnings.append("天气服务连接失败（断网/故障注入）：已跳过天时层，完整保留黄历与本命冲突核验结果。")
        elif not enable_network_weather:
            weather_status = "disabled_offline"
            warnings.append("当前处于离线模式，已跳过天气查询，保留完整离线黄历择日结果。")
        else:
            date_err = _legacy_weather.check_date_supported(g)
            if date_err:
                weather_status = "out_of_forecast_window"
                warnings.append(f"该日期超出天气可用窗（{date_err}）：跳过天时层，黄历择日结果不受影响。")
            else:
                try:
                    weather_data = await asyncio.wait_for(
                        asyncio.to_thread(_fetch_weather_sync, target_place, g, hour),
                        timeout=weather_timeout_seconds,
                    )
                    weather_status = "ok"
                except asyncio.TimeoutError:
                    weather_status = "timeout_degraded"
                    warnings.append(
                        f"天气服务响应超时（>{weather_timeout_seconds}s）：已优雅降级跳过天时层，完整保留黄历择日结果。"
                    )
                except (Exception, SystemExit) as exc:
                    weather_status = "error_degraded"
                    warnings.append(f"天气服务暂时不可用（{exc}）：已优雅降级，完整保留黄历择日结果。")

    assessment = evaluate_almanac_bazi_conflicts(
        almanac=alm,
        bazi=bazi_chart,
        activity=activity,
        weather=weather_data,
    )
    if bazi_chart is None:
        warnings.append("当前未结合个人本命八字：仅作通用黄历择日参考；如需排查冲本命，可补充出生生辰。")

    return {
        "almanac": alm,
        "assessment": assessment,
        "weather": weather_data,
        "weather_status": weather_status,
        "warnings": warnings,
    }


WEEKDAY_CN = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def scan_auspicious_dates(
    *,
    start_date: str | None = None,
    days: int = 30,
    activity: str = "签约",
    bazi_chart: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Scan a multi-day horizon (default 30 days) for optimal activity + natal-compatible auspicious dates."""
    if start_date:
        parts = start_date.strip().split("-")
        if len(parts) != 3:
            raise ValueError(f"起始日期格式错误「{start_date}」，需为 YYYY-MM-DD。")
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
        if not (1900 <= y <= 2100):
            raise ValueError(f"黄历择日仅支持 1900–2100 年，输入年份 {y} 超出范围。")
        base = date(y, m, d)
    else:
        base = date.today()

    span = max(7, min(45, int(days or 30)))
    cal_items: list[dict[str, Any]] = []
    auspicious_count = 0
    caution_count = 0

    for offset in range(span):
        g = base + timedelta(days=offset)
        try:
            alm = _legacy_almanac.compute(g, None, None, want_cast=False)
        except SystemExit as exc:
            raise ValueError(f"黄历推演失败：{exc}") from exc

        assessment = evaluate_almanac_bazi_conflicts(
            almanac=alm,
            bazi=bazi_chart,
            activity=activity,
            weather=None,
        )
        verdict = str(assessment.get("verdict") or "平")
        conflicts = assessment.get("conflicts") or []
        bazi_conflicts = [c for c in conflicts if c.get("source") == "bazi" or "本命" in str(c.get("title") or "")]
        matched_yi = assessment.get("matched_yi") or []
        matched_ji = assessment.get("matched_ji") or []
        tianshen = alm.get("tianshen") or {}
        good_hours = alm.get("auspicious_hours") or []

        if verdict.startswith("吉"):
            score = 84
            level = "good"
        elif verdict.startswith("凶"):
            score = 38
            level = "bad"
        else:
            score = 65
            level = "caution"

        if tianshen.get("luck") == "吉":
            score += 6
        if matched_yi:
            score += min(8, len(matched_yi) * 4)
        if matched_ji:
            score -= min(18, len(matched_ji) * 9)
        if bazi_conflicts:
            score -= min(24, len(bazi_conflicts) * 14)
            if level == "good":
                level = "caution"
        score = max(16, min(98, score))

        if level == "good":
            auspicious_count += 1
        elif level == "bad":
            caution_count += 1

        lunar_info = alm.get("lunar") or {}
        cal_items.append({
            "date": g.isoformat(),
            "short_md": f"{g.month}/{g.day}",
            "weekday": WEEKDAY_CN[g.weekday()],
            "lunar_day": str(lunar_info.get("label") or "")[-4:],
            "lunar_label": str(lunar_info.get("label") or ""),
            "day_ganzhi": str(lunar_info.get("day_ganzhi") or ""),
            "zhixing": str(alm.get("zhixing") or ""),
            "tianshen": str(tianshen.get("name") or ""),
            "tianshen_luck": str(tianshen.get("luck") or ""),
            "verdict": verdict,
            "level": level,
            "score": score,
            "has_bazi_conflict": len(bazi_conflicts) > 0,
            "matched_yi": matched_yi[:3],
            "good_hours": [h.get("shichen", "") for h in good_hours[:3] if h.get("shichen")],
            "reason": (
                f"宜「{'/'.join(matched_yi[:2])}」· {alm.get('zhixing', '')}日 · {tianshen.get('name', '')}"
                if matched_yi
                else f"{alm.get('zhixing', '')}日 · {tianshen.get('name', '')}（{verdict}）"
            ),
        })

    ranked = sorted(
        cal_items,
        key=lambda x: (not x["has_bazi_conflict"], x["level"] == "good", x["score"]),
        reverse=True,
    )
    return {
        "start_date": base.isoformat(),
        "end_date": (base + timedelta(days=span - 1)).isoformat(),
        "days": span,
        "activity": activity,
        "has_bazi_profile": bazi_chart is not None,
        "auspicious_count": auspicious_count,
        "caution_count": caution_count,
        "top_days": ranked[:3],
        "calendar": cal_items,
    }
