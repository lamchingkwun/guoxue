#!/usr/bin/env python3
"""Place name -> latitude, longitude, IANA timezone.

The **only** script here that touches the network, and the only thing ever sent
off-device is the place name the user typed. Birthday, question and card draw
stay local.

Two sources, tried in order (Nominatim is unreachable from this machine, so it
is not among them):

1. **Open-Meteo geocoding** -- city level, and the only source that hands back an
   IANA timezone for free. Queried through a *variant ladder* (see
   `_query_variants`): its GeoNames-backed alias index is inconsistent about
   Chinese administrative suffixes -- "扬州" misses while "扬州市" hits, yet
   "苏州" hits while "苏州市" misses. Neither "always add 市" nor "always strip
   it" is correct; the only correct move is to try both and keep whichever
   answers.
2. **Photon (komoot)** -- street/POI level, for names Open-Meteo simply does not
   index. It returns no timezone, so one extra call resolves that from the
   coordinates (`_resolve_timezone`).

The raw query is always tried first, so this ladder can never change the answer
for a place name that already resolved -- it only rescues ones that used to fail
outright. When everything fails we say what we tried and how to run fully
offline; we never invent coordinates, and never guess a timezone (a wrong
timezone silently rotates the whole chart).

    python3 geocode.py "北京" [--count 5] [--json]
"""

from __future__ import annotations

import argparse
import sys

from _common import EXIT_RUNTIME, emit, fail

_GEOCODE_ENDPOINT = "https://geocoding-api.open-meteo.com/v1/search"
_PHOTON_ENDPOINT = "https://photon.komoot.io/api/"
_FORECAST_ENDPOINT = "https://api.open-meteo.com/v1/forecast"
_TIMEOUT_S = 10
_USER_AGENT = "tarot-astrology-skill/1.0 (personal divination skill)"
_OFFLINE_ADVICE = "离线可用：给 natal_chart.py 传 --lat <纬度> --lon <经度> --tz <IANA时区>，占星层不受影响。"

# Strippable administrative suffixes, longest first ("自治州" before "自治"...).
# A bare "州" is deliberately absent: in 扬州/苏州/杭州/广州 it is part of the
# *stem*, and stripping it yields "扬", which is not a place. Only the compound
# 自治州 is a true suffix.
_ADMIN_SUFFIXES = ("自治区", "自治州", "自治县", "新区", "街道", "地区",
                   "市", "区", "县", "省", "镇", "乡", "村", "盟", "旗")
# Appended to a bare name, in order, when it carries no suffix of its own.
_APPENDABLE_SUFFIXES = ("市", "区", "县")
_MAX_VARIANTS = 4
_MAX_PLACE_LEN = 200

# Recoverable: the source is unusable or answered with nonsense. We fall through
# to the next one and keep the reason. Anything else (a bug in this module) is
# left to propagate rather than be disguised as "source unavailable".
_RECOVERABLE = (RuntimeError, ValueError, KeyError, TypeError, IndexError)


def _query_variants(name: str) -> list[str]:
    """Query spellings to try, most faithful first. Pure; no network.

    The raw query always leads, which is what makes the ladder safe: a name that
    resolves today resolves the same way tomorrow, and the extra spellings only
    ever run after the raw one has already come back empty.
    """
    raw = name.strip()
    if not raw:
        return []

    variants = [raw]
    for suffix in _ADMIN_SUFFIXES:
        if raw.endswith(suffix) and len(raw) > len(suffix):
            variants.append(raw[: -len(suffix)])
            break
    else:
        variants.extend(raw + suffix for suffix in _APPENDABLE_SUFFIXES)

    unique: list[str] = []
    for variant in variants:
        if variant and variant not in unique:
            unique.append(variant)
    return unique[:_MAX_VARIANTS]


def _get_json(url: str, params: dict) -> dict:
    """The single network seam. Tests monkeypatch this; nothing else does I/O."""
    try:
        import requests
    except ImportError as exc:  # pragma: no cover - requests ships with the env
        raise RuntimeError(f"缺少 requests 依赖: {exc}") from exc

    try:
        response = requests.get(url, params=params,
                                headers={"User-Agent": _USER_AGENT},
                                timeout=_TIMEOUT_S)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        raise RuntimeError(f"请求失败 {url}: {exc}") from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f"{url} 返回了非预期的响应格式")
    return payload


def _check_coords(lat, lon) -> tuple[float, float]:
    """Coordinates from an external API are untrusted. Out of range = source failed."""
    if lat is None or lon is None:
        raise RuntimeError("地理编码返回的结果缺少经纬度字段，无法定位")
    lat, lon = float(lat), float(lon)
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        raise RuntimeError(f"地理编码返回的坐标超出合法范围: lat={lat}, lon={lon}")
    return lat, lon


def _label(entry: dict) -> str:
    parts = [entry.get("name"), entry.get("admin1"), entry.get("country")]
    return " · ".join(p for p in parts if p)


def _to_place(entry: dict) -> dict:
    """Normalise one Open-Meteo result.

    The response is untrusted external data, so coordinates are read defensively
    and a missing field becomes a RuntimeError -- the error type every caller
    already handles -- rather than a KeyError that escapes the graceful
    offline-advice path.
    """
    lat, lon = _check_coords(entry.get("latitude"), entry.get("longitude"))
    return {
        "display_name": _label(entry),
        "lat": lat,
        "lon": lon,
        "timezone": entry.get("timezone"),
        "country": entry.get("country"),
        "admin1": entry.get("admin1"),
    }


def _photon_label(props: dict) -> str:
    parts = [props.get("name"), props.get("city"), props.get("state"), props.get("country")]
    seen: list[str] = []
    for part in parts:
        if part and part not in seen:
            seen.append(part)
    return " · ".join(seen)


def _photon_to_place(feature: dict) -> dict:
    """Normalise one Photon GeoJSON feature.

    Photon's `coordinates` are **[lon, lat]** -- GeoJSON order, the reverse of
    every other payload here. Getting this backwards puts a Chinese city in the
    Indian Ocean, so it is pinned by a test.
    """
    coords = (feature.get("geometry") or {}).get("coordinates") or []
    if len(coords) < 2:
        raise RuntimeError("Photon 返回的结果缺少坐标，无法定位")
    lat, lon = _check_coords(coords[1], coords[0])
    props = feature.get("properties") or {}
    return {
        "display_name": _photon_label(props) or "(未命名地点)",
        "lat": lat,
        "lon": lon,
        "timezone": None,  # Photon has none; _resolve_timezone fills it in.
        "country": props.get("country"),
        "admin1": props.get("state"),
    }


def _resolve_timezone(lat: float, lon: float) -> str:
    """IANA timezone for a coordinate, via Open-Meteo's `timezone=auto`.

    Needed only for Photon hits. There is no `timezonefinder` in this
    environment, and guessing (say, "Asia/Shanghai because it looks Chinese") is
    worse than failing: an hour of error moves the Ascendant by ~15 degrees.
    """
    payload = _get_json(_FORECAST_ENDPOINT, {
        "latitude": lat, "longitude": lon, "timezone": "auto", "forecast_days": 1,
    })
    timezone = payload.get("timezone")
    if not timezone:
        raise RuntimeError("无法反查该坐标的时区，请手动指定 --tz")
    return str(timezone)


def _population(entry: dict) -> int:
    return int(entry.get("population") or 0)


def _geocode_open_meteo(name: str, count: int) -> dict:
    """Open-Meteo, walked up the variant ladder. Raises RuntimeError if none hit.

    Candidates come back unranked, so we sort by population: a query like 昆山
    returns five namesake hamlets with `population: 0`, and taking the first one
    on faith lands the chart in Fujian instead of Jiangsu. A hit whose best
    candidate still has no population at all is flagged `weak` -- plausible, but
    more likely a namesake hamlet than the city the user meant, so the caller
    gives Photon a chance before settling for it.
    """
    tried: list[str] = []
    for variant in _query_variants(name):
        tried.append(variant)
        payload = _get_json(_GEOCODE_ENDPOINT, {
            "name": variant, "count": count, "language": "zh", "format": "json",
        })
        results = sorted(payload.get("results") or [], key=_population, reverse=True)
        if not results:
            continue

        best = _to_place(results[0])
        if not best["timezone"]:
            raise RuntimeError(f"地名 {variant!r} 缺少时区信息，请手动指定 --tz")
        return {
            "geocoder": "open-meteo",
            "matched_query": variant,
            "weak": _population(results[0]) == 0,
            **best,
            "alternatives": [_to_place(entry) for entry in results[1:]],
        }

    raise RuntimeError(f"Open-Meteo 无结果（已试 {'、'.join(tried)}）")


# A birthplace is a settlement, and the bigger the settlement the likelier it is
# the one meant. Photon's top hit for 扬州 is the railway station and the city is
# second; for 昆山 a village outranks a town. Order them ourselves.
_PLACE_RANK = {"city": 0, "town": 1, "county": 2, "village": 3, "quarter": 4, "suburb": 5}


def _photon_rank(feature: dict) -> tuple[int, int]:
    """Sort key: inhabited places first, largest kind of place first."""
    props = feature.get("properties") or {}
    if props.get("osm_key") != "place":
        return (1, 0)
    return (0, _PLACE_RANK.get(props.get("osm_value"), len(_PLACE_RANK)))


def _geocode_photon(name: str, count: int) -> dict:
    """Photon fallback: street/POI level, timezone resolved from the coordinates."""
    payload = _get_json(_PHOTON_ENDPOINT, {"q": name, "limit": count, "lang": "default"})
    features = sorted(payload.get("features") or [], key=_photon_rank)
    if not features:
        raise RuntimeError(f"Photon 无结果：{name}")

    best = _photon_to_place(features[0])
    best["timezone"] = _resolve_timezone(best["lat"], best["lon"])
    return {
        "geocoder": "photon",
        "matched_query": name,
        "weak": False,
        **best,
        "alternatives": [_photon_to_place(feature) for feature in features[1:]],
    }


def geocode(name: str, count: int = 5) -> dict:
    """Resolve a place name. Raises RuntimeError when every source fails.

    Open-Meteo first (it is the only source that carries an IANA timezone), then
    Photon. Failed sources are never swallowed: each reason is kept in
    `warnings` and returned alongside the hit, or folded into the final error.
    """
    query = name.strip()
    if not query:
        raise RuntimeError("地名不能为空")
    if len(query) > _MAX_PLACE_LEN:
        raise RuntimeError(f"地名过长（上限 {_MAX_PLACE_LEN} 字符）")

    warnings: list[str] = []

    def finish(found: dict) -> dict:
        if found["matched_query"] != query:
            warnings.append(
                f"「{query}」未命中，以「{found['matched_query']}」匹配到"
                f"「{found['display_name']}」（若非本意，请改用 --lat/--lon/--tz）")
        if found["geocoder"] == "photon":
            warnings.append("定位源为街道/POI 级模糊匹配，请核对行政归属。")
        return {"query": query, **found, "warnings": warnings}

    weak: dict | None = None
    try:
        found = _geocode_open_meteo(query, count)
        if not found["weak"]:
            return finish(found)
        weak = found  # keep it, but see whether Photon knows the place better
    except _RECOVERABLE as exc:
        warnings.append(f"open-meteo 失败: {exc}")

    try:
        photon_hit = _geocode_photon(query, count)
    except _RECOVERABLE as exc:
        warnings.append(f"photon 失败: {exc}")
    else:
        if weak:
            warnings.append(
                f"Open-Meteo 只匹配到无人口记录的同名小地名"
                f"「{weak['display_name']}」，已改用 photon 的结果。")
        return finish(photon_hit)

    if weak:
        warnings.append("以下结果可能只是同名小地名，请核对行政归属。")
        return finish(weak)

    raise RuntimeError(f"未找到地名 {query!r}（已尝试 open-meteo、photon 两个地理编码源）；"
                       + "；".join(warnings))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="地名 → 经纬度 + IANA 时区（Open-Meteo + Photon）")
    parser.add_argument("place", help="城市/地区名，如 北京、London")
    parser.add_argument("--count", type=int, default=5, help="候选数量上限")
    parser.add_argument("--json", action="store_true", dest="want_json")
    args = parser.parse_args(argv)

    if not args.place.strip():
        fail("地名不能为空")

    try:
        result = geocode(args.place.strip(), args.count)
    except RuntimeError as exc:
        fail(str(exc), EXIT_RUNTIME, offline_advice=_OFFLINE_ADVICE)

    lines = [result["display_name"],
             f"  纬度 {result['lat']}  经度 {result['lon']}  时区 {result['timezone']}"
             f"  来源 {result['geocoder']}"]
    lines.extend(f"  提示：{w}" for w in result["warnings"])
    emit(result, "\n".join(lines), args.want_json)


if __name__ == "__main__":
    main(sys.argv[1:])
