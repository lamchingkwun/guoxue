#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
geoweather.py —— 地名 → 经纬度定位 → 拟行当天(或当刻)当地天气 → 天气五行(庶征) + 极端判定。

数据源（均免 API key）:
  - 地理编码: Nominatim (OpenStreetMap) → 失败回退 Open-Meteo geocoding
  - 历史/近期天气: Open-Meteo archive API (1940 起，约至今 5 天前)
  - 近期/未来天气: Open-Meteo forecast API (约过去 92 天 ~ 未来 15 天)

用法:
    python3 geoweather.py "北京" 2026-07-01              # 全天汇总
    python3 geoweather.py "London" 2026-07-01 08:00      # 该时刻逐时读数
    python3 geoweather.py "杭州" 2020-01-15 --json

给出 HH:MM 时取**该小时**读数（granularity=hourly）；取不到则明确降级为全天汇总，
并在 weather.warnings 中说明——绝不假装取到了该时刻的天气。

输出 wuxing.is_extreme / is_extreme_daily / is_extreme_any 供 SKILL.md 阶段五「否决级警示」机检。
跨全天事项（出行/搬家）读 is_extreme_any；只关乎某一刻的事项读 is_extreme。

日期超出天气可用范围（<1940 或 >今日+15）→ 本地拒绝，出 {"weather_unavailable": true} 且退出码 3。

依赖: requests。网络/数据失败时输出带 error 字段的 JSON 并以非 0 退出码结束。
"""
import sys
import json
from datetime import date, timedelta

import _lunar_common as C   # 统一的 fail()/parse_*/EXIT_* 契约，与 almanac.py/bazi.py 一致

try:
    import requests
except ImportError:
    C.fail("requests 未安装，无法联网取天气（pip install requests）", C.EXIT_MISSING_DEP)

UA = "zhanshi-jixiong-skill/1.0 (personal divination/almanac skill)"
TIMEOUT = 20

# WMO weather code -> (中文描述, 五行, 庶征)
WMO = {
    0: ("晴", "火", "旸"),
    1: ("晴间少云", "火", "旸"),
    2: ("多云", "土", "—"),
    3: ("阴", "土", "—"),
    45: ("雾", "水", "雨"),
    48: ("雾凇", "水", "雨"),
    51: ("毛毛雨(弱)", "水", "雨"),
    53: ("毛毛雨", "水", "雨"),
    55: ("毛毛雨(强)", "水", "雨"),
    56: ("冻雨(弱)", "水", "雨"),
    57: ("冻雨", "水", "雨"),
    61: ("小雨", "水", "雨"),
    63: ("中雨", "水", "雨"),
    65: ("大雨", "水", "雨"),
    66: ("冻雨(弱)", "水", "雨"),
    67: ("冻雨", "水", "雨"),
    71: ("小雪", "水", "雨"),
    73: ("中雪", "水", "雨"),
    75: ("大雪", "水", "雨"),
    77: ("雪粒", "水", "雨"),
    80: ("阵雨(弱)", "水", "雨"),
    81: ("阵雨", "水", "雨"),
    82: ("暴雨", "水", "雨"),
    85: ("阵雪(弱)", "水", "雨"),
    86: ("阵雪", "水", "雨"),
    95: ("雷暴", "木火", "—"),
    96: ("雷暴伴冰雹", "木火", "—"),
    99: ("强雷暴伴冰雹", "木火", "—"),
}

DAILY = "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max"
# 逐时字段：给定 HH:MM 时取该小时读数，使「临出发那一刻」的天气不被全天汇总淹没
HOURLY = "weather_code,temperature_2m,precipitation,wind_speed_10m"

# Open-Meteo 的数据可用范围。超出即**本地预校验失败**，不打无谓的 HTTP、
# 也不把生涩的 `400 Bad Request` 扔给调用方。
# 择日本质是问未来 —— 「下个月 15 号搬家吉不吉」超出预报窗是常态，必须给可懂的说明。
ARCHIVE_START = date(1940, 1, 1)     # 历史再分析数据起点
# 预报窗口：官方称「16 天」，但那是**含今天**在内 —— 可查到的最远一天是 today+15。
# 实测：today+15 → HTTP 200，today+16 → HTTP 400。此处必须是 15，否则恰好那一天会漏过
# 本地护栏、打出 400 并泄漏原始 HTTP 错误。
FORECAST_DAYS_AHEAD = 15


def check_date_supported(d):
    """
    天气数据可用性预校验。返回 None（可用）或一句人读的原因说明。纯函数。
    注意：这与 `_lunar_common` 的 1900–2100 农历范围是**两套不同的限制**——
    黄历/四柱能算的日子，天气未必查得到；此时应跳过层3，其余三层不受影响。
    """
    today = date.today()
    if d < ARCHIVE_START:
        return (f"{d.isoformat()} 早于天气档案起始日 {ARCHIVE_START.isoformat()}"
                f"（Open-Meteo 历史数据自 1940 年起）")
    horizon = today + timedelta(days=FORECAST_DAYS_AHEAD)
    if d > horizon:
        return (f"{d.isoformat()} 超出天气预报窗口（至多至 {horizon.isoformat()}，"
                f"即今日起约 {FORECAST_DAYS_AHEAD} 天）")
    return None


def _geocode_nominatim(place):
    """Nominatim (OpenStreetMap)。按 importance 选最优，避免误配同名小地物。"""
    r = requests.get(
        "https://nominatim.openstreetmap.org/search",
        params={"q": place, "format": "json", "limit": 5, "accept-language": "zh",
                "addressdetails": 0, "extratags": 0},
        headers={"User-Agent": UA}, timeout=TIMEOUT,
    )
    r.raise_for_status()
    js = r.json()
    if not js:
        raise ValueError(f"Nominatim 无结果：{place}")
    # 按 importance 降序（著名地标/城市 importance 高，同名街巷较低）
    js.sort(key=lambda c: float(c.get("importance", 0)), reverse=True)
    top = js[0]
    return {"lat": float(top["lat"]), "lon": float(top["lon"]),
            "display_name": top.get("display_name", place),
            "alternatives": [c.get("display_name", "") for c in js[1:4]],
            "geocoder": "nominatim"}


# 可去除的行政后缀，长的在前。**不含单字「州」**：扬州/苏州/杭州里的「州」是词干，
# 去掉只剩「扬」，那不是地名。
ADMIN_SUFFIXES = ("自治区", "自治州", "自治县", "新区", "街道", "地区",
                  "市", "区", "县", "省", "镇", "乡", "村", "盟", "旗")
APPENDABLE_SUFFIXES = ("市", "区", "县")
MAX_VARIANTS = 4


def query_variants(name):
    """要尝试的地名写法，最忠于原文的在前。纯函数。

    Open-Meteo 的中文别名索引（GeoNames）对行政后缀的收录**并不一致**：
    「扬州」查不到而「扬州市」查得到，「苏州」查得到而「苏州市」查不到。
    所以「一律加市」和「一律去市」都是错的，只能两种都试、谁命中用谁。
    原始写法**永远排第一** —— 这保证了今天能解析的地名，解析结果不会被改变。
    """
    raw = (name or "").strip()
    if not raw:
        return []
    variants = [raw]
    for suffix in ADMIN_SUFFIXES:
        if raw.endswith(suffix) and len(raw) > len(suffix):
            variants.append(raw[:-len(suffix)])
            break
    else:
        variants.extend(raw + s for s in APPENDABLE_SUFFIXES)
    unique = []
    for v in variants:
        if v and v not in unique:
            unique.append(v)
    return unique[:MAX_VARIANTS]


def _geocode_open_meteo(place):
    """Open-Meteo geocoding，沿变体阶梯逐个试；候选按人口降序（同名小地名 population=0）。"""
    tried = []
    for variant in query_variants(place):
        tried.append(variant)
        r = requests.get(
            "https://geocoding-api.open-meteo.com/v1/search",
            params={"name": variant, "count": 5, "language": "zh", "format": "json"},
            headers={"User-Agent": UA}, timeout=TIMEOUT,
        )
        r.raise_for_status()
        results = sorted(r.json().get("results") or [],
                         key=lambda c: int(c.get("population") or 0), reverse=True)
        if not results:
            continue

        def label(c):
            parts = [c.get("name", ""), c.get("admin1", ""), c.get("country", "")]
            return ", ".join(p for p in parts if p)

        top = results[0]
        return {"lat": float(top["latitude"]), "lon": float(top["longitude"]),
                "display_name": label(top),
                "alternatives": [label(c) for c in results[1:4]],
                "geocoder": "open-meteo", "matched_query": variant}
    raise ValueError(f"Open-Meteo geocoding 无结果（已试 {'、'.join(tried)}）")


def _geocode_photon(place):
    """Photon (komoot)：街道/POI 级，Nominatim 不可达时的主力兜底。"""
    r = requests.get(
        "https://photon.komoot.io/api/",
        params={"q": place, "limit": 5, "lang": "default"},
        headers={"User-Agent": UA}, timeout=TIMEOUT,
    )
    r.raise_for_status()
    features = r.json().get("features") or []
    if not features:
        raise ValueError(f"Photon 无结果：{place}")

    def label(f):
        p = f.get("properties") or {}
        bits, seen = [], set()
        for key in ("name", "city", "state", "country"):
            v = p.get(key)
            if v and v not in seen:
                seen.add(v)
                bits.append(v)
        return ", ".join(bits)

    top = features[0]
    # GeoJSON 是 [经度, 纬度] —— 与其余接口相反，写反会把中国城市丢进印度洋。
    lon, lat = top["geometry"]["coordinates"][:2]
    return {"lat": float(lat), "lon": float(lon),
            "display_name": label(top),
            "alternatives": [label(f) for f in features[1:4]],
            "geocoder": "photon", "matched_query": place}


# 依次尝试，按**本机实际可达性**排序：Nominatim 在此机被墙（SSL 连接失败），
# 排第一只会让每次查询白等一次超时，故降为垫底 —— 它中文质量最好，网络一旦放开仍能用。
GEOCODERS = (("open-meteo", _geocode_open_meteo),
             ("photon", _geocode_photon),
             ("nominatim", _geocode_nominatim))

# 可回退的错误：网络/HTTP 故障、无结果、响应结构异常。不含 KeyboardInterrupt/SystemExit 等。
GEOCODE_RECOVERABLE = (requests.exceptions.RequestException, ValueError, KeyError,
                       TypeError, IndexError)


def geocode(place):
    """
    地名 -> {lat, lon, display_name, alternatives, geocoder, warnings}。
    多源回退。失败的源**不静默吞掉**：其错误记入 warnings 一并返回；
    全部失败则抛出含全部尝试记录的 ValueError。
    """
    warnings = []
    for name, fn in GEOCODERS:
        try:
            located = fn(place)
        except GEOCODE_RECOVERABLE as exc:
            # 只吞「数据源不可用/响应异常」这类可回退错误，且全部留痕。
            # 其他异常（如本模块自身的 bug）照常上抛，不伪装成「源不可用」。
            warnings.append(f"{name} 失败: {type(exc).__name__}: {exc}")
            continue
        # 改写过的查询必须告知，不能悄悄用一个用户没输入的地名出结果。
        if located.get("matched_query") not in (None, place):
            warnings.append(f"「{place}」未命中，以「{located['matched_query']}」匹配到"
                            f"「{located['display_name']}」，请核对是否本意。")
        return {**located, "warnings": warnings}
    raise ValueError(f"未能定位地点：{place}（已尝试 {len(GEOCODERS)} 个地理编码源）；" +
                     "；".join(warnings))


def fetch_weather(lat, lon, d, hour=None):
    """
    按日期选择 archive 或 forecast API，返回当天 daily 数据。

    传入 `hour` 时额外请求 hourly 序列并取该小时的读数 —— 否则「临出发那一刻」的天气
    会被全天汇总淹没（如清晨晴、傍晚雷暴，全天汇总无法区分）。
    hourly 取不到时**不静默回退**：payload 里明写 granularity 与 warnings。
    """
    today = date.today()
    # archive API 数据通常滞后约 5 天；更早用 archive，近期/未来用 forecast
    use_archive = d <= today - timedelta(days=6)
    base = ("https://archive-api.open-meteo.com/v1/archive" if use_archive
            else "https://api.open-meteo.com/v1/forecast")
    params = {"latitude": lat, "longitude": lon, "daily": DAILY,
              "timezone": "auto", "start_date": d.isoformat(), "end_date": d.isoformat()}
    if hour is not None:
        params["hourly"] = HOURLY

    r = requests.get(base, params=params, headers={"User-Agent": UA}, timeout=TIMEOUT)
    r.raise_for_status()
    js = r.json()
    daily = js.get("daily") or {}
    codes = daily.get("weather_code") or []
    if not codes or codes[0] is None:
        # 回退：若 forecast 无该日，尝试 archive（或反之）
        alt = ("https://api.open-meteo.com/v1/forecast" if use_archive
               else "https://archive-api.open-meteo.com/v1/archive")
        r2 = requests.get(alt, params=params, headers={"User-Agent": UA}, timeout=TIMEOUT)
        r2.raise_for_status()
        js = r2.json()
        daily = js.get("daily") or {}
        codes = daily.get("weather_code") or []
        base = alt
    if not codes or codes[0] is None:
        raise ValueError(f"未取得 {d.isoformat()} 的天气数据（可能超出数据范围）")

    def g(key):
        v = daily.get(key) or [None]
        return v[0] if v else None

    day = {
        "weather_code": codes[0],
        "temp_max": g("temperature_2m_max"),
        "temp_min": g("temperature_2m_min"),
        "precipitation_mm": g("precipitation_sum"),
        "wind_max_kmh": g("wind_speed_10m_max"),
    }
    meta = {
        "api": "archive" if "archive" in base else "forecast",
        "timezone": js.get("timezone"),
        "requested_hour": hour,
        "daily": day,          # 全天汇总始终保留，供对照
    }
    if hour is None:
        return {**meta, **day, "granularity": "daily", "warnings": []}

    reading, warnings = _hourly_reading(js.get("hourly") or {}, hour)
    if reading is None:
        # 逐时取不到 → 明确降级为全天，并把原因写进 warnings（绝不假装取到了该时刻）
        return {**meta, **day, "granularity": "daily", "warnings": warnings}
    return {**meta, **reading, "granularity": "hourly", "warnings": warnings}


def _hourly_reading(hourly, hour):
    """
    取第 `hour` 小时的读数。返回 (reading | None, warnings)。纯函数，不修改入参。
    温度用同一读数填 temp_max/temp_min，以便复用 weather_wuxing 的极端判定阈值。
    """
    times = hourly.get("time") or []
    if len(times) <= hour:
        return None, [f"未取得 {hour:02d}:00 的逐时天气（hourly 序列缺失或不足 {hour + 1} 项）；"
                      f"下列数值为**全天汇总**，不代表该时刻"]

    def h(key):
        seq = hourly.get(key) or []
        return seq[hour] if len(seq) > hour else None

    code = h("weather_code")
    if code is None:
        return None, [f"{hour:02d}:00 的逐时 weather_code 缺失；下列数值为**全天汇总**，不代表该时刻"]

    temp = h("temperature_2m")
    return {
        "hour_time": times[hour],
        "weather_code": code,
        "temp_max": temp,
        "temp_min": temp,
        "precipitation_mm": h("precipitation"),
        "wind_max_kmh": h("wind_speed_10m"),
    }, []


# 「反常极端」阈值 —— 供 SKILL.md 阶段五「否决级警示」机检使用，
# 同时也是**现实出行安全**的提示线（后者比任何术数结论都更值得重视）。
EXTREME_WMO_CODES = frozenset({
    65,          # 大雨
    75,          # 大雪
    82,          # 暴雨
    86,          # 阵雪(强)
    95, 96, 99,  # 雷暴 / 雷暴伴冰雹 / 强雷暴伴冰雹
})
EXTREME_PRECIP_MM = 50.0
EXTREME_WIND_KMH = 50.0
EXTREME_TEMP_MAX_C = 38.0
EXTREME_TEMP_MIN_C = -10.0

# 提示级阈值（未达「反常极端」，但值得在解读中一提）
HOT_TEMP_C = 32.0
COLD_TEMP_C = 0.0
WINDY_KMH = 30.0


def extreme_reasons_of(reading, label):
    """
    对一组读数判「反常极端」，返回**新**的原因列表（空 = 不极端）。纯函数。
    `label` 用于说明这批原因来自「该时刻」还是「全天」。
    """
    code = reading.get("weather_code")
    tmax, tmin = reading.get("temp_max"), reading.get("temp_min")
    wind, precip = reading.get("wind_max_kmh"), reading.get("precipitation_mm")
    desc = WMO.get(code, ("未知天气",))[0]

    reasons = []
    if code in EXTREME_WMO_CODES:
        reasons.append(f"{label}天气现象属剧烈类：{desc}（WMO {code}）")
    if precip is not None and precip >= EXTREME_PRECIP_MM:
        reasons.append(f"{label}降水 {precip}mm ≥ {EXTREME_PRECIP_MM}mm")
    if wind is not None and wind >= EXTREME_WIND_KMH:
        reasons.append(f"{label}最大风 {wind}km/h ≥ {EXTREME_WIND_KMH}km/h")
    if tmax is not None and tmax >= EXTREME_TEMP_MAX_C:
        reasons.append(f"{label}最高温 {tmax}°C ≥ {EXTREME_TEMP_MAX_C}°C")
    if tmin is not None and tmin <= EXTREME_TEMP_MIN_C:
        reasons.append(f"{label}最低温 {tmin}°C ≤ {EXTREME_TEMP_MIN_C}°C")
    return reasons


def weather_wuxing(w):
    """
    据天气代码与温/风，归纳天气主导五行、庶征提示，并判定是否「反常极端」。

    产出三个**确定性布尔**，让上层无需目测即可套用否决级规则：
      · `is_extreme`        —— 所取读数（逐时优先）是否极端
      · `is_extreme_daily`  —— **全天汇总**是否极端
      · `is_extreme_any`    —— 二者之一为真

    为何要分开：传入 HH:MM 时 `is_extreme` 只看那一小时。清晨 6 点 31°C 不极端，
    但当天最高 40°C —— 对「出门旅行」这类**跨全天**的事项，只看该时刻会漏掉致命警示。
    跨全天事项用 `is_extreme_any`；只关乎某一刻的事项（如签约时点）用 `is_extreme`。
    """
    code = w.get("weather_code")
    if code in WMO:
        desc, wx, shuzheng = WMO[code]
        notes = []
    else:
        # 未识别代码不得静默变成「未知天气」——上游 API 若新增代码，必须让调用方看见
        desc, wx, shuzheng = "未知天气", "—", "—"
        notes = [f"⚠ 未识别的 WMO 天气代码 {code}，五行/庶征无法判定，请人工核实"]
    tmax, tmin = w.get("temp_max"), w.get("temp_min")
    wind = w.get("wind_max_kmh")

    # 温度修正
    if tmax is not None and tmax >= HOT_TEMP_C:
        notes.append("炎热(火气盛)")
    if tmin is not None and tmin <= COLD_TEMP_C:
        notes.append("严寒(水/寒气重)")
    # 风力修正
    if wind is not None and wind >= WINDY_KMH:
        notes.append("风大(木/巽气动)")

    is_hourly = w.get("granularity") == "hourly"
    reasons = extreme_reasons_of(w, "该时刻" if is_hourly else "")
    # 全天汇总：hourly 时来自 w["daily"]；daily 时读数本身即全天，不重复计
    daily = w.get("daily") if is_hourly else None
    daily_reasons = extreme_reasons_of(daily, "全天") if daily else list(reasons)

    return {
        "condition": desc,
        "wuxing": wx,
        "shuzheng": shuzheng,
        "notes": notes,
        "is_extreme": bool(reasons),                 # 所取读数（逐时优先）
        "extreme_reasons": reasons,
        "is_extreme_daily": bool(daily_reasons),     # 全天汇总
        "daily_extreme_reasons": daily_reasons,
        "is_extreme_any": bool(reasons or daily_reasons),   # 跨全天事项（如出行）用这个
    }


def compute(place, d, hour=None):
    """地点+日期(+时刻) → 定位 + 天气 + 天气五行/庶征/极端判定。返回新 dict。"""
    geo = geocode(place)
    w = fetch_weather(geo["lat"], geo["lon"], d, hour)
    return {
        "place_query": place,
        "date": d.isoformat(),
        "time": None if hour is None else f"{hour:02d}:00",
        "location": geo,
        "weather": w,
        "wuxing": weather_wuxing(w),
    }


def human(o):
    g = o["location"]
    w = o["weather"]
    x = o["wuxing"]
    lines = [
        f"地点: {o['place_query']} → {g['display_name']}",
        f"经纬度: {g['lat']:.4f}, {g['lon']:.4f}    时区: {w.get('timezone')}",
        f"日期: {o['date']}" + (f" {o['time']}" if o.get("time") else "")
        + f"    数据源: Open-Meteo（{w['api']}·"
        + ("该时刻逐时读数" if w.get("granularity") == "hourly" else "全天汇总") + "）",
        f"天气: {x['condition']}（WMO {w['weather_code']}）"
        f"    气温: {w['temp_min']}~{w['temp_max']}°C"
        f"    降水: {w['precipitation_mm']}mm    最大风: {w['wind_max_kmh']}km/h",
        f"天气五行: {x['wuxing']}    庶征: {x['shuzheng']}"
        + (f"    提示: {'、'.join(x['notes'])}" if x['notes'] else ""),
    ]
    for wmsg in (w.get("warnings") or []):
        lines.append(f"⚠ {wmsg}")
    if x.get("is_extreme_any"):
        all_reasons = x["extreme_reasons"] + [r for r in x.get("daily_extreme_reasons", [])
                                              if r not in x["extreme_reasons"]]
        lines.append("⚠ 反常极端天气（咎征级）: " + "；".join(all_reasons))
        if not x["is_extreme"] and x.get("is_extreme_daily"):
            lines.append("　 注意：该时刻本身不极端，但**全天**触及极端阈值——"
                         "出行等跨全天事项须按极端处理。")
        lines.append("　 出行前请先查看官方天气预警——现实安全优先于任何术数结论。")
    warnings = o.get("location", {}).get("warnings") or []
    if warnings:
        lines.append(f"（地理编码源: {o['location'].get('geocoder')}；"
                     f"回退记录: {'；'.join(warnings)[:120]}…）")
    return "\n".join(lines)


def _is_client_http_error(exc) -> bool:
    """是否为数据源的 4xx 客户端错误（纯判定，无副作用）。"""
    if not isinstance(exc, requests.exceptions.HTTPError):
        return False
    status = getattr(exc.response, "status_code", None)
    return status is not None and 400 <= status < 500


def main(argv):
    want_json = "--json" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__.strip(), file=sys.stderr)
        return C.EXIT_BAD_ARGS

    place = args[0]
    # 与 almanac.py/bazi.py 同一错误契约：坏输入 → stdout 出 {"error": ...} + 非 0 退出
    d = C.parse_date_arg(args[1])
    hour = None
    if len(args) > 2:
        hour, _minute = C.parse_time_arg(args[2])   # 坏时刻显式失败，不静默回退到「无时刻」

    # 天气数据范围预校验：本地就拦下，不打无谓 HTTP，也不把 400 Bad Request 扔给调用方
    unsupported = check_date_supported(d)
    if unsupported:
        payload = {
            "place_query": place, "date": d.isoformat(),
            "error": f"天气数据不可用：{unsupported}",
            "weather_unavailable": True,
            "advice": "跳过层3（天时），其余各层不受影响；如实告知用户未取到天气，不要虚构。",
        }
        print(json.dumps(payload, ensure_ascii=False))
        print(f"天气数据不可用：{unsupported}", file=sys.stderr)
        return C.EXIT_OUT_OF_RANGE

    try:
        o = compute(place, d, hour)
    except Exception as e:
        # 上游若调整了可用窗口，本地常量会落后。数据源的 4xx（多是超范围的 400）仍须
        # 降级成可懂的 weather_unavailable，而不是把原始 HTTP 错误与完整 URL 泄漏出去。
        # 其余异常（网络、5xx、解析）走通用运行期错误。两条路径都出 stdout error JSON。
        if _is_client_http_error(e):
            payload = {
                "place_query": place, "date": d.isoformat(),
                "error": f"天气数据不可用：数据源拒绝了该日期（HTTP {e.response.status_code}），"
                         f"可能超出可用范围（历史自 {ARCHIVE_START.isoformat()}，"
                         f"预报约至今日起 {FORECAST_DAYS_AHEAD} 天）",
                "weather_unavailable": True,
                "advice": "跳过层3（天时），其余各层不受影响；如实告知用户未取到天气，不要虚构。",
            }
            print(json.dumps(payload, ensure_ascii=False))
            print(payload["error"], file=sys.stderr)
            return C.EXIT_OUT_OF_RANGE
        err = {"place_query": place, "date": d.isoformat(),
               "error": f"{type(e).__name__}: {e}"}
        print(json.dumps(err, ensure_ascii=False))
        print(f"{type(e).__name__}: {e}", file=sys.stderr)
        return C.EXIT_RUNTIME
    if want_json:
        print(json.dumps(o, ensure_ascii=False, indent=2))
    else:
        print(human(o))
        print()
        print(json.dumps(o, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
