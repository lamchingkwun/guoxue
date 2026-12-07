"""FastAPI Backend Entrypoint (REST + WebSocket + Confirmation Gate + Static SPA)."""

from __future__ import annotations

import asyncio
import json
import os
import re
import uuid
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.admin.auth import AdminAuthManager
from backend.admin.service import AdminAnalyticsService
from backend.config import ProviderStore, get_settings
from backend.llm.client import LLMClient
from backend.ontology.schemas import BirthProfile, CalendarType, Gender, KnowledgeSystem, MockWriteType, RunMode
from backend.orchestrator.pipeline import SixStepOrchestrator
from backend.orchestrator.state import SessionStateStore
from backend.rag.manager import KnowledgeBaseManager
from backend.rag.retriever import HybridKnowledgeBase
from backend.storage.app_store import AppPersistenceStore
from backend.storage.mock_db import MockTestDB
from backend.storage.trace_logger import TraceLogger
from backend.tools.almanac_tool import query_almanac, scan_auspicious_dates
from backend.tools.astro_tool import calc_astrology
from backend.tools.bazi_tool import _CITIES as OFFLINE_CITIES, calc_bazi
from backend.tools.daily_tool import calc_daily_fortune, calc_weekly_fortune
from backend.tools.divination_tool import cast_meihua_custom, draw_oracle_answer
from backend.tools.fortune_tool import PreconditionError, calc_astro_fortune, calc_bazi_fortune
from backend.tools.knowledge_tool import search_knowledge
from backend.tools.mock_write_tools import UnauthorizedWriteError
from backend.tools.report_tool import generate_panoramic_report
from backend.tools.synastry_tool import calc_synastry
from backend.tools.ziwei_tool import calc_ziwei, calibrate_birth_hour, calibrate_birth_hour_by_events

settings = get_settings()
provider_store = ProviderStore(settings)
kb = HybridKnowledgeBase(settings.knowledge_dir, settings.knowledge_index_dir)
kb_manager = KnowledgeBaseManager(kb)
mock_db = MockTestDB(settings.mock_db_path)
app_store = AppPersistenceStore(settings.project_root / "data" / "suanmin_app.sqlite")
state_store = SessionStateStore()
llm_client = LLMClient(settings)
trace_logger = TraceLogger(settings.trace_log_path)
admin_auth = AdminAuthManager(settings.admin_password)
admin_service = AdminAnalyticsService(
    project_root=settings.project_root,
    trace_log_path=settings.trace_log_path,
    app_db_path=app_store.db_path,
    mock_db_path=mock_db.db_path,
)
orchestrator = SixStepOrchestrator(
    settings=settings,
    kb=kb,
    mock_db=mock_db,
    state_store=state_store,
    llm=llm_client,
    trace_logger=trace_logger,
)

app = FastAPI(
    title="国学命理智能体 API",
    version="1.0.0",
    description="面向个人与活动筹备的黄历宜忌推算与典籍解读助手（六步编排 + 分库混合检索 + 模拟写入二次确认）",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class TurnRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: f"chat-{uuid.uuid4().hex[:8]}")
    message: str
    run_mode: RunMode = RunMode.FULL_AGENT
    provider_id: str | None = None
    fault_injection: dict[str, Any] | None = None
    reading_style: str = "plain"


class ConfirmActionRequest(BaseModel):
    session_id: str
    confirmation_token: str | None = None


class CancelActionRequest(BaseModel):
    session_id: str


class NatalToolRequest(BaseModel):
    session_id: str = Field(default_factory=lambda: f"chat-{uuid.uuid4().hex[:8]}")
    calendar: CalendarType = CalendarType.SOLAR
    birth_date: str
    is_leap_month: bool = False
    birth_time: str | None = None
    gender: Gender | None = None
    birth_place: str | None = None
    include_bazi: bool = True
    include_astro: bool = True
    include_ziwei: bool = True
    use_true_solar_time: bool = False
    late_zi_mode: str = "same_day"
    dst_adjust: bool = False


class ZiweiToolRequest(BaseModel):
    calendar: CalendarType = CalendarType.SOLAR
    birth_date: str
    is_leap_month: bool = False
    birth_time: str | None = None
    gender: Gender | None = None


class CalibrateHourRequest(BaseModel):
    calendar: CalendarType = CalendarType.SOLAR
    birth_date: str
    is_leap_month: bool = False
    gender: Gender | None = None
    period: str = "morning"


class ReportGenerateRequest(BaseModel):
    profile_name: str = "我的命盘"
    calendar: CalendarType = CalendarType.SOLAR
    birth_date: str
    is_leap_month: bool = False
    birth_time: str | None = None
    gender: Gender | None = None
    birth_place: str | None = None
    target_year: int | None = None
    use_true_solar_time: bool = False
    late_zi_mode: str = "same_day"
    dst_adjust: bool = False


class AppProfileUpsertRequest(BaseModel):
    id: str | None = None
    name: str
    relation_tag: str = "自己"
    is_primary: bool = False
    calendar: str = "solar"
    birth_date: str
    is_leap_month: bool = False
    birth_time: str | None = None
    gender: str | None = None
    birth_place: str | None = None
    use_true_solar_time: bool = False
    late_zi_mode: str = "same_day"
    dst_adjust: bool = False
    notes: str = ""


class BookmarkToggleRequest(BaseModel):
    bookmarked: bool


class DailyToolRequest(BaseModel):
    session_id: str | None = None
    target_date: str | None = None
    use_demo_fallback: bool = True


class WeeklyToolRequest(BaseModel):
    session_id: str | None = None
    start_date: str | None = None
    use_demo_fallback: bool = True


class SynastryPerson(BaseModel):
    name: str = "命主"
    calendar: str = "solar"
    birth_date: str
    is_leap_month: bool = False
    birth_time: str | None = None
    gender: str | None = None
    birth_place: str | None = None


class SynastryToolRequest(BaseModel):
    person_a: SynastryPerson
    person_b: SynastryPerson
    relation_type: str = "love"


class MeihuaToolRequest(BaseModel):
    mode: str = "time"
    num_a: int | None = None
    num_b: int | None = None
    text: str | None = None
    question: str | None = None


class OracleToolRequest(BaseModel):
    question: str | None = None
    seed: int | None = None
    exclude_no: int | None = None


class MoodCreateRequest(BaseModel):
    target_date: str
    mood: str
    note: str = ""
    ten_god: str = ""
    profile_label: str = ""


class ActivateProfileRequest(BaseModel):
    profile_id: str | None = None
    use_demo: bool = False


class FortuneToolRequest(BaseModel):
    session_id: str
    target_year: int | None = None
    target_date: str | None = None
    target_time: str | None = None
    include_solar_arc: bool = False


class AlmanacToolRequest(BaseModel):
    session_id: str | None = None
    target_date: str
    target_time: str | None = None
    activity: str | None = None
    target_place: str | None = None
    use_session_bazi: bool = True
    want_cast_meihua: bool = False


class ProposeWriteRequest(BaseModel):
    session_id: str
    tool_name: MockWriteType
    payload: dict[str, Any]


class KnowledgeDocCreateRequest(BaseModel):
    system: KnowledgeSystem
    filename: str
    content: str
    overwrite: bool = False


class KnowledgeDocUpdateRequest(BaseModel):
    content: str


class KnowledgeSearchRequest(BaseModel):
    system: KnowledgeSystem
    query: str
    top_k: int = 5


@app.on_event("startup")
async def _background_warm_kb() -> None:
    """Warm HybridKnowledgeBase in a background thread AFTER port binding so Render boots in ~2s."""
    asyncio.create_task(asyncio.to_thread(kb.ensure_loaded))


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "ok": True,
        "model": settings.llm_model,
        "llm_source": settings.llm_source,
        "wire_api": settings.llm_wire_api,
        "online_llm_configured": bool(settings.llm_api_key),
        "knowledge_chunks": kb.stats(),
        "mock_db_counts": mock_db.list_all()["counts"],
    }


@app.get("/api/skills")
async def list_workflows() -> list[dict[str, Any]]:
    return [
        {
            "name": "natal-compare",
            "title": "排盘对照",
            "description": "公/农历四柱八字 + 西洋占星本命盘并行排盘，查九部原典与相位出处并标注体系分歧",
            "example": "公历 1998 年 5 月 12 日早 8 点半，男，广州出生。请排八字与占星本命盘，解读性格与事业主题。",
        },
        {
            "name": "fortune-transit",
            "title": "大运行运",
            "description": "遵循「先本命盘后行运」规则，推算八字顺逆大运、流年干支与西洋占星行运走势",
            "example": "结合刚才的命盘，帮我看 2026 年的八字大运流年和占星行运走势。",
        },
        {
            "name": "almanac-zeri",
            "title": "黄历择日",
            "description": "按活动查黄历宜忌、建除、冲煞与吉时，自动结合本命八字核查冲克，可二次确认存择日提醒",
            "example": "结合刚才的命盘，2026年11月28日签租房合同有什么黄历讲究？合适的话帮我存个提醒。",
        },
        {
            "name": "tarot-astrology",
            "title": "塔罗抽牌",
            "description": "在抽牌台亲手抽三张塔罗牌（或指定 seed），通过黄金黎明对应桥与本命盘交叉对照",
            "example": "我想抽三张塔罗牌看看近期工作转折方向，并结合我的本命盘对照。",
        },
    ]


@app.get("/api/settings")
async def get_settings_public() -> dict[str, Any]:
    return {"providers": provider_store.list_public(), "defaultProviderId": "env-default"}


@app.post("/api/settings/providers")
async def upsert_provider(body: dict[str, Any], request: Request) -> dict[str, Any]:
    if os.getenv("RENDER"):
        _require_admin(request)
    try:
        return provider_store.upsert(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/settings/providers/{provider_id}/test")
async def test_provider(provider_id: str, request: Request) -> dict[str, Any]:
    if os.getenv("RENDER"):
        _require_admin(request)
    raw = provider_store.get_raw(provider_id)
    return await llm_client.probe(raw)


@app.delete("/api/settings/providers/{provider_id}")
async def delete_provider(provider_id: str, request: Request) -> dict[str, Any]:
    if os.getenv("RENDER"):
        _require_admin(request)
    try:
        removed = provider_store.remove(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not removed:
        raise HTTPException(status_code=404, detail="provider not found")
    return {"ok": True}


@app.post("/api/chat/turn")
async def chat_turn(req: TurnRequest) -> dict[str, Any]:
    provider = provider_store.get_raw(req.provider_id)
    resp = await orchestrator.run_turn(
        session_id=req.session_id,
        user_text=req.message,
        run_mode=req.run_mode,
        provider=provider,
        fault_injection=req.fault_injection,
        reading_style=req.reading_style,
    )
    return resp.model_dump()


@app.post("/api/chat/stream")
async def chat_stream(req: TurnRequest, request: Request) -> StreamingResponse:
    """Real-time SSE stream emitting live 6-step workflow progress, tool findings,
    citations, and token-by-token assistant_delta chunks."""
    provider = provider_store.get_raw(req.provider_id)
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    async def on_ev(ev: dict[str, Any]) -> None:
        await queue.put(ev)

    async def producer() -> None:
        try:
            resp = await orchestrator.run_turn(
                session_id=req.session_id,
                user_text=req.message,
                run_mode=req.run_mode,
                provider=provider,
                fault_injection=req.fault_injection,
                on_event=on_ev,
                reading_style=req.reading_style,
            )
            await queue.put({
                "type": "turn_complete",
                "response": resp.model_dump(),
                "mock_db": mock_db.list_all(),
            })
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            await queue.put({"type": "error", "message": str(exc)})
        finally:
            await queue.put(None)

    task = asyncio.create_task(producer())

    async def event_gen() -> AsyncIterator[str]:
        try:
            while True:
                if await request.is_disconnected():
                    task.cancel()
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
                    continue
                if item is None:
                    break
                yield f"data: {json.dumps(item, ensure_ascii=False)}\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str) -> dict[str, Any]:
    session = state_store.get_or_create(session_id)
    return {
        "summary": state_store.summarize(session),
        "pending_actions": [a.model_dump() for a in session.pending_actions.values()],
    }


@app.delete("/api/sessions/{session_id}")
async def delete_session(session_id: str) -> dict[str, Any]:
    state_store.delete(session_id)
    return {"ok": True}


@app.post("/api/actions/{action_id}/confirm")
async def confirm_action(action_id: str, body: ConfirmActionRequest) -> dict[str, Any]:
    session = state_store.get(body.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    try:
        receipt = orchestrator.write_gate.confirm_and_execute(
            session=session,
            action_id=action_id,
            confirmation_token=body.confirmation_token,
        )
    except UnauthorizedWriteError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        "ok": True,
        "action_id": action_id,
        "receipt": receipt,
        "mock_db": mock_db.list_all(),
        "session_summary": state_store.summarize(session),
    }


@app.post("/api/actions/{action_id}/cancel")
async def cancel_action(action_id: str, body: CancelActionRequest) -> dict[str, Any]:
    session = state_store.get(body.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    try:
        act = orchestrator.write_gate.cancel_action(session=session, action_id=action_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "ok": True,
        "action_id": action_id,
        "status": act.status,
        "session_summary": state_store.summarize(session),
    }


@app.get("/api/mock-db")
async def get_mock_db() -> dict[str, Any]:
    return mock_db.list_all()


@app.delete("/api/mock-db/{table}/{record_id}")
async def delete_mock_db_item(table: str, record_id: str) -> dict[str, Any]:
    try:
        ok = mock_db.delete_item(table, record_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not ok:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True, "mock_db": mock_db.list_all()}


@app.post("/api/mock-db/reset")
async def reset_mock_db() -> dict[str, Any]:
    mock_db.reset()
    return {"ok": True, "mock_db": mock_db.list_all()}


@app.get("/api/knowledge/chunk/{chunk_id}")
async def get_knowledge_chunk(chunk_id: str) -> dict[str, Any]:
    chunk = kb.get_chunk(chunk_id)
    if chunk is None:
        raise HTTPException(status_code=404, detail=f"未找到出处编号：{chunk_id}")
    return chunk


# ---------------------------------------------------------------------------
# Direct Interactive Studio Tool Endpoints (Read-Only Calc + Session Sync)
# ---------------------------------------------------------------------------
@app.get("/api/tools/cities")
async def list_offline_cities() -> dict[str, Any]:
    """Return structured offline city database covering all 34 provincial divisions of China + overseas."""
    hot_names = {
        "北京", "上海", "广州", "深圳", "杭州", "成都", "重庆", "武汉",
        "南京", "西安", "苏州", "天津", "长沙", "郑州", "厦门", "青岛",
        "香港", "澳门", "台北",
    }
    province_order = [
        "直辖市", "广东", "浙江", "江苏", "山东", "四川", "河南", "湖北", "湖南",
        "福建", "河北", "安徽", "江西", "陕西", "山西", "辽宁", "吉林", "黑龙江",
        "云南", "贵州", "广西", "甘肃", "内蒙古", "新疆", "海南", "宁夏", "青海",
        "西藏", "港澳台", "海外",
    ]
    items: list[dict[str, Any]] = []
    seen_display: set[str] = set()
    seen_provinces: set[str] = set()
    for name, info in OFFLINE_CITIES.items():
        # Skip duplicate ASCII alias like "London" when "伦敦" already exists
        disp = info.get("display_name") or name
        if disp in seen_display:
            continue
        seen_display.add(disp)
        lon = float(info.get("lon", 120.0))
        tz = str(info.get("tz", "Asia/Shanghai"))
        offset_min = round((lon - 120.0) * 4.0, 1) if tz == "Asia/Shanghai" else None
        province = str(info.get("province") or (
            "港澳台" if tz in {"Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei"}
            else ("国内城市" if tz == "Asia/Shanghai" else "海外")
        ))
        seen_provinces.add(province)
        is_hot = name in hot_names
        if is_hot:
            group = "热门城市"
        elif tz == "Asia/Shanghai":
            group = "国内城市"
        elif tz in {"Asia/Hong_Kong", "Asia/Macau", "Asia/Taipei"}:
            group = "港澳台"
        else:
            group = "海外城市"
        items.append({
            "name": name,
            "display_name": disp,
            "province": province,
            "lon": round(lon, 2),
            "lat": round(float(info.get("lat", 0.0)), 2),
            "tz": tz,
            "offset_min": offset_min,
            "is_hot": is_hot,
            "group": group,
        })
    ordered_provinces = [p for p in province_order if p in seen_provinces] + [
        p for p in sorted(seen_provinces) if p not in province_order
    ]
    return {"cities": items, "provinces": ordered_provinces, "total": len(items)}


@app.post("/api/tools/natal")
async def studio_calc_natal(req: NatalToolRequest) -> dict[str, Any]:
    """Compute Bazi and/or Western Astrology natal charts deterministically and remember in session."""
    session = state_store.get_or_create(req.session_id)
    bazi_res = None
    astro_res = None
    errors: list[str] = []

    if req.include_bazi:
        try:
            bazi_res = calc_bazi(
                birth_date=req.birth_date,
                calendar=req.calendar.value,
                is_leap_month=req.is_leap_month,
                birth_time=req.birth_time,
                gender=req.gender.value if req.gender else None,
                birth_place=req.birth_place,
                use_true_solar_time=req.use_true_solar_time,
                late_zi_mode=req.late_zi_mode,
                dst_adjust=req.dst_adjust,
            )
            session.bazi_chart = bazi_res
        except ValueError as exc:
            errors.append(str(exc))

    if req.include_astro:
        solar_date = (bazi_res or {}).get("solar") or req.birth_date
        if req.calendar == CalendarType.LUNAR and not bazi_res:
            try:
                tmp_bz = calc_bazi(
                    birth_date=req.birth_date,
                    calendar="lunar",
                    is_leap_month=req.is_leap_month,
                    birth_time=req.birth_time,
                )
                solar_date = tmp_bz["solar"]
            except ValueError as exc:
                errors.append(str(exc))
                solar_date = ""
        if solar_date:
            try:
                astro_res = calc_astrology(
                    birth_date=solar_date,
                    birth_time=req.birth_time,
                    birth_place=req.birth_place,
                    enable_network_geocode=settings.enable_network_geocode,
                )
                session.astro_chart = astro_res
            except ValueError as exc:
                errors.append(str(exc))

    if not bazi_res and not astro_res:
        raise HTTPException(status_code=400, detail="；".join(errors) or "排盘参数有误")

    session.profile = BirthProfile(
        calendar=req.calendar,
        birth_date=req.birth_date,
        is_leap_month=req.is_leap_month,
        birth_time=req.birth_time,
        gender=req.gender,
        birth_place=req.birth_place,
        solar_date_resolved=(bazi_res or {}).get("solar") or req.birth_date,
        verified=True,
    )
    ziwei_res = None
    if req.include_ziwei:
        try:
            ziwei_res = calc_ziwei(
                birth_date=req.birth_date,
                calendar=req.calendar.value,
                is_leap_month=req.is_leap_month,
                birth_time=req.birth_time,
                gender=req.gender.value if req.gender else None,
            )
        except ValueError as exc:
            errors.append(str(exc))
    state_store.touch(session)
    return {
        "bazi": bazi_res,
        "astro": astro_res,
        "ziwei": ziwei_res,
        "errors": errors,
        "session_summary": state_store.summarize(session),
    }


@app.post("/api/tools/fortune")
async def studio_calc_fortune(req: FortuneToolRequest) -> dict[str, Any]:
    """Compute Bazi Dayun/Liunian & Astrology Transits from remembered session natal charts."""
    session = state_store.get_or_create(req.session_id)
    if not session.bazi_chart and not session.astro_chart:
        raise HTTPException(status_code=400, detail="请先完成本命盘排盘，再推演大运与行运。")

    bazi_fortune = None
    astro_fortune = None
    errors: list[str] = []

    if session.bazi_chart:
        gender_val = session.profile.gender.value if session.profile and session.profile.gender else None
        try:
            bazi_fortune = calc_bazi_fortune(
                bazi_chart=session.bazi_chart,
                gender=gender_val,
                target_year=req.target_year,
                target_date=req.target_date,
            )
            session.last_fortune = bazi_fortune
        except (PreconditionError, ValueError) as exc:
            errors.append(str(exc))

    if session.astro_chart:
        try:
            astro_fortune = calc_astro_fortune(
                astro_chart=session.astro_chart,
                target_date=req.target_date,
                target_time=req.target_time,
                tz_name="Asia/Shanghai",
                include_solar_arc=req.include_solar_arc,
            )
        except (PreconditionError, ValueError) as exc:
            errors.append(str(exc))

    if not bazi_fortune and not astro_fortune:
        raise HTTPException(status_code=400, detail="；".join(errors) or "推演失败")

    state_store.touch(session)
    return {
        "bazi_fortune": bazi_fortune,
        "astro_fortune": astro_fortune,
        "errors": errors,
        "session_summary": state_store.summarize(session),
    }


class AlmanacScanRequest(BaseModel):
    session_id: str | None = None
    start_date: str | None = None
    days: int = Field(default=30, ge=7, le=45)
    activity: str = "签约"
    use_session_bazi: bool = True


class LifeEventItem(BaseModel):
    year: int = Field(..., ge=1920, le=2100)
    category: str = "career"
    note: str = ""


class CalibrateEventsRequest(BaseModel):
    calendar: CalendarType = CalendarType.SOLAR
    birth_date: str
    is_leap_month: bool = False
    gender: Gender | None = None
    birth_place: str | None = None
    events: list[LifeEventItem] = Field(..., min_length=1, max_length=5)


@app.post("/api/tools/almanac-scan")
async def studio_scan_almanac(req: AlmanacScanRequest) -> dict[str, Any]:
    """Scan the next N days (default 30) to surface optimal auspicious dates compatible with active Bazi chart."""
    session = state_store.get_or_create(req.session_id) if req.session_id else None
    bazi_chart = session.bazi_chart if (session and req.use_session_bazi) else None
    try:
        return scan_auspicious_dates(
            start_date=req.start_date,
            days=req.days,
            activity=req.activity,
            bazi_chart=bazi_chart,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/almanac")
async def studio_query_almanac(req: AlmanacToolRequest) -> dict[str, Any]:
    """Query Huangli almanac with optional session Bazi natal conflict check."""
    session = state_store.get_or_create(req.session_id) if req.session_id else None
    bazi_chart = session.bazi_chart if (session and req.use_session_bazi) else None
    try:
        res = await query_almanac(
            target_date=req.target_date,
            target_time=req.target_time,
            activity=req.activity,
            bazi_chart=bazi_chart,
            target_place=req.target_place,
            want_cast_meihua=req.want_cast_meihua,
            enable_network_weather=settings.enable_network_weather,
            weather_timeout_seconds=settings.network_tool_timeout_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if session is not None:
        session.last_almanac = res
        state_store.touch(session)
    return {
        **res,
        "session_summary": state_store.summarize(session) if session else None,
    }


@app.post("/api/actions/propose")
async def propose_mock_action(req: ProposeWriteRequest) -> dict[str, Any]:
    """Stage a pending mock write from interactive studios — NEVER writes until /confirm."""
    session = state_store.get_or_create(req.session_id)
    action = orchestrator.write_gate.propose_write(
        session=session,
        tool_name=req.tool_name,
        payload=req.payload,
    )
    return {"action": action.model_dump(), "session_summary": state_store.summarize(session)}


def _demo_charts() -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Built-in realistic zero-friction preview chart (1998-05-12 08:30 男 广州)."""
    bz = calc_bazi(birth_date="1998-05-12", birth_time="08:30", gender="male", birth_place="广州")
    ast = calc_astrology(birth_date="1998-05-12", birth_time="08:30", birth_place="广州", enable_network_geocode=False)
    meta = {
        "is_demo": True,
        "label": "体验命盘 · 戊寅",
        "birth_date": "1998-05-12",
        "birth_time": "08:30",
        "gender": "男",
        "birth_place": "广州",
        "bazi": bz["bazi"],
        "astro_summary": ast.get("summary") or {},
    }
    return bz, ast, meta


_CLIENT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _is_local_dev_request(request: Request | None) -> bool:
    """True only for local loopback dev (never on Render cloud, never in pytest TestClient)."""
    if request is None or os.getenv("RENDER"):
        return False
    host = (request.url.hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1"}


def _client_id_from(request: Request | None) -> str:
    if request is None or _is_local_dev_request(request):
        return "default"
    raw = (request.headers.get("X-Client-Id") or "").strip()
    return raw if _CLIENT_ID_RE.match(raw) else "default"


def _resolve_charts_for_session(
    session: Any,
    use_demo_fallback: bool = True,
    client_id: str = "default",
) -> tuple[dict[str, Any] | None, dict[str, Any] | None, dict[str, Any] | None]:
    bazi_chart = session.bazi_chart if session else None
    astro_chart = session.astro_chart if session else None

    if not bazi_chart and not astro_chart:
        # Auto-hydrate from user's persisted primary profile in suanmin_app.sqlite if one exists
        profs = app_store.list_profiles(client_id=client_id)
        primary = next((p for p in profs if p.get("is_primary")), profs[0] if profs else None)
        if primary:
            try:
                raw_g = str(primary.get("gender") or "").strip().lower()
                g_val = "male" if raw_g in {"male", "男"} else ("female" if raw_g in {"female", "女"} else None)
                bazi_chart = calc_bazi(
                    birth_date=primary["birth_date"],
                    calendar=primary.get("calendar") or "solar",
                    is_leap_month=bool(primary.get("is_leap_month", False)),
                    birth_time=primary.get("birth_time"),
                    gender=g_val,
                    birth_place=primary.get("birth_place"),
                    use_true_solar_time=bool(primary.get("use_true_solar_time", False)),
                    late_zi_mode=primary.get("late_zi_mode") or "same_day",
                    dst_adjust=bool(primary.get("dst_adjust", False)),
                )
                astro_chart = calc_astrology(
                    birth_date=bazi_chart["solar"],
                    birth_time=primary.get("birth_time"),
                    birth_place=primary.get("birth_place"),
                    enable_network_geocode=settings.enable_network_geocode,
                )
                if session is not None:
                    session.bazi_chart = bazi_chart
                    session.astro_chart = astro_chart
                    session.profile = BirthProfile(
                        calendar=CalendarType.LUNAR if primary.get("calendar") == "lunar" else CalendarType.SOLAR,
                        birth_date=primary["birth_date"],
                        is_leap_month=bool(primary.get("is_leap_month", False)),
                        birth_time=primary.get("birth_time"),
                        gender=Gender(g_val) if g_val else None,
                        birth_place=primary.get("birth_place"),
                        solar_date_resolved=bazi_chart["solar"],
                        verified=True,
                    )
                meta = {
                    "is_demo": False,
                    "profile_id": primary["id"],
                    "label": primary["name"],
                    "relation_tag": primary.get("relation_tag") or "自己",
                    "birth_date": bazi_chart["solar"],
                    "birth_time": primary.get("birth_time"),
                    "gender": {"male": "男", "female": "女"}.get(g_val or "", ""),
                    "birth_place": primary.get("birth_place"),
                    "bazi": bazi_chart.get("bazi"),
                    "astro_summary": astro_chart.get("summary") or {},
                }
                return bazi_chart, astro_chart, meta
            except ValueError:
                bazi_chart = astro_chart = None

    if bazi_chart or astro_chart:
        prof = session.profile if session else None
        gender_zh = {"male": "男", "female": "女"}.get(prof.gender.value, "") if (prof and prof.gender) else ""
        # Match label from app_store if same birth_date
        matched_name = None
        for p in app_store.list_profiles(client_id=client_id):
            if prof and p.get("birth_date") == prof.birth_date and p.get("birth_time") == prof.birth_time:
                matched_name = p.get("name")
                break
        meta = {
            "is_demo": False,
            "label": matched_name or (prof.birth_place or "我的命盘") if prof else "我的命盘",
            "birth_date": (prof.solar_date_resolved or prof.birth_date) if prof else "",
            "birth_time": prof.birth_time if prof else None,
            "gender": gender_zh,
            "birth_place": prof.birth_place if prof else None,
            "bazi": (bazi_chart or {}).get("bazi"),
            "astro_summary": (astro_chart or {}).get("summary") or {},
        }
        return bazi_chart, astro_chart, meta

    if use_demo_fallback:
        return _demo_charts()
    return None, None, None


@app.post("/api/tools/daily")
async def studio_daily_fortune(req: DailyToolRequest, request: Request) -> dict[str, Any]:
    """Daily personal fortune hub (Bazi Ten-God archetype, Astro sky, Huangli brief)."""
    cid = _client_id_from(request)
    session = state_store.get_or_create(req.session_id) if req.session_id else None
    bazi_chart, astro_chart, active_profile_meta = _resolve_charts_for_session(session, req.use_demo_fallback, client_id=cid)
    try:
        daily = calc_daily_fortune(
            target_date=req.target_date,
            bazi_chart=bazi_chart,
            astro_chart=astro_chart,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return {
        **daily,
        "active_profile": active_profile_meta,
    }


@app.post("/api/tools/weekly")
async def studio_weekly_fortune(req: WeeklyToolRequest, request: Request) -> dict[str, Any]:
    """7-day trend curve and weekly highlights (open to all users)."""
    cid = _client_id_from(request)
    session = state_store.get_or_create(req.session_id) if req.session_id else None
    bazi_chart, astro_chart, _ = _resolve_charts_for_session(session, req.use_demo_fallback, client_id=cid)
    try:
        return calc_weekly_fortune(
            start_date=req.start_date,
            bazi_chart=bazi_chart,
            astro_chart=astro_chart,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/synastry")
async def studio_synastry(req: SynastryToolRequest) -> dict[str, Any]:
    """Deterministic dual-chart Bazi + Western Astrology Synastry comparison."""
    try:
        return calc_synastry(
            person_a=req.person_a.model_dump(),
            person_b=req.person_b.model_dump(),
            relation_type=req.relation_type,
            enable_network_geocode=settings.enable_network_geocode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/meihua")
async def studio_meihua(req: MeihuaToolRequest) -> dict[str, Any]:
    """Deterministic Meihua Yishu custom cast (time / number / text)."""
    try:
        return cast_meihua_custom(
            mode=req.mode,
            num_a=req.num_a,
            num_b=req.num_b,
            text=req.text,
            question=req.question,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/oracle")
async def studio_oracle(req: OracleToolRequest) -> dict[str, Any]:
    """Book of Classical Answers tactile reflection draw."""
    return draw_oracle_answer(question=req.question, seed=req.seed, exclude_no=req.exclude_no)


@app.post("/api/sessions/{session_id}/activate-profile")
async def activate_saved_profile(session_id: str, req: ActivateProfileRequest) -> dict[str, Any]:
    """Activate a saved profile from mock_db (or demo chart) into the live session."""
    session = state_store.get_or_create(session_id)
    if req.use_demo:
        bz, ast, _ = _demo_charts()
        session.bazi_chart = bz
        session.astro_chart = ast
        session.profile = BirthProfile(
            calendar=CalendarType.SOLAR,
            birth_date="1998-05-12",
            birth_time="08:30",
            gender=Gender.MALE,
            birth_place="广州",
            solar_date_resolved="1998-05-12",
            verified=True,
        )
        state_store.touch(session)
        return {"ok": True, "session_summary": state_store.summarize(session)}

    if not req.profile_id:
        raise HTTPException(status_code=400, detail="请指定要切换的档案编号。")
    row = mock_db.get_profile(req.profile_id)
    if not row:
        raise HTTPException(status_code=404, detail="未找到对应已存命盘档案。")

    raw_gender = str(row.get("gender") or "").strip().lower()
    gender_enum = (
        Gender.MALE if raw_gender in {"male", "男"} else (Gender.FEMALE if raw_gender in {"female", "女"} else None)
    )
    cal_enum = CalendarType.LUNAR if row.get("calendar") == "lunar" else CalendarType.SOLAR

    bz = calc_bazi(
        birth_date=row["birth_date"],
        calendar=cal_enum.value,
        birth_time=row.get("birth_time"),
        gender=gender_enum.value if gender_enum else None,
        birth_place=row.get("birth_place"),
    )
    ast = calc_astrology(
        birth_date=bz["solar"],
        birth_time=row.get("birth_time"),
        birth_place=row.get("birth_place"),
        enable_network_geocode=settings.enable_network_geocode,
    )
    session.bazi_chart = bz
    session.astro_chart = ast
    session.profile = BirthProfile(
        calendar=cal_enum,
        birth_date=row["birth_date"],
        birth_time=row.get("birth_time"),
        gender=gender_enum,
        birth_place=row.get("birth_place"),
        solar_date_resolved=bz["solar"],
        verified=True,
    )
    state_store.touch(session)
    return {"ok": True, "label": row["label"], "session_summary": state_store.summarize(session)}


@app.get("/api/moods")
async def get_daily_moods() -> dict[str, Any]:
    return {"moods": mock_db.list_moods()}


@app.post("/api/moods")
async def create_daily_mood(req: MoodCreateRequest) -> dict[str, Any]:
    if req.mood not in {"great", "steady", "tense"}:
        raise HTTPException(status_code=400, detail="无效的心情类型。")
    item = mock_db.save_mood(
        target_date=req.target_date,
        mood=req.mood,
        note=req.note,
        ten_god=req.ten_god,
        profile_label=req.profile_label,
    )
    return {"ok": True, "item": item, "moods": mock_db.list_moods()}


@app.delete("/api/moods/{record_id}")
async def delete_daily_mood(record_id: str) -> dict[str, Any]:
    ok = mock_db.delete_mood(record_id)
    if not ok:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"ok": True, "moods": mock_db.list_moods()}


# ---------------------------------------------------------------------------
# V2.0 Flagship Endpoints: 24 Solar Term, Ziwei 12-Palace, Hour Calibration,
# Panoramic Reports & Permanent SQLite App Store (Profiles / Chats / Backup)
# ---------------------------------------------------------------------------
SOLAR_TERM_POETRY: dict[str, tuple[str, str]] = {
    "立春": ("东风解冻，万物始新", "spring"),
    "雨水": ("润物无声，春水初生", "spring"),
    "惊蛰": ("春雷启蛰，生机萌动", "spring"),
    "春分": ("昼夜平分，清风朗朗", "spring"),
    "清明": ("气清景明，踏青养心", "spring"),
    "谷雨": ("雨生百谷，静待花开", "spring"),
    "立夏": ("繁木葱茏，阳气渐盛", "summer"),
    "小满": ("小得盈满，进退有度", "summer"),
    "芒种": ("有芒可种，耕耘不辍", "summer"),
    "夏至": ("日影至长，静心纳凉", "summer"),
    "小暑": ("温风渐至，松弛蓄能", "summer"),
    "大暑": ("荷风清心，避燥守静", "summer"),
    "立秋": ("一叶知秋，清风拂暑", "autumn"),
    "处暑": ("暑气渐止，天朗气清", "autumn"),
    "白露": ("露凝霜白，温润收敛", "autumn"),
    "秋分": ("平分秋色，从容收获", "autumn"),
    "寒露": ("露寒菊黄，登高望远", "autumn"),
    "霜降": ("草木凝霜，沉淀厚积", "autumn"),
    "立冬": ("水始凝冰，藏锋养元", "winter"),
    "小雪": ("清寒初降，围炉思远", "winter"),
    "大雪": ("仲冬静雪，蓄势待春", "winter"),
    "冬至": ("一阳初生，静守回暖", "winter"),
    "小寒": ("寒极将尽，笃定前行", "winter"),
    "大寒": ("岁末收官，静迎新律", "winter"),
}


@app.get("/api/tools/solar-term")
async def get_current_solar_term() -> dict[str, Any]:
    from datetime import date as _date
    from lunar_python import Solar as _Solar  # type: ignore[import-not-found]

    today = _date.today()
    lunar = _Solar.fromYmdHms(today.year, today.month, today.day, 12, 0, 0).getLunar()
    prev_jq = lunar.getPrevJieQi()
    next_jq = lunar.getNextJieQi()
    curr_name = prev_jq.getName()
    poetry, season = SOLAR_TERM_POETRY.get(curr_name, ("顺时应节，观历参典", "winter"))
    return {
        "date": today.isoformat(),
        "lunar": lunar.toString(),
        "current_term": curr_name,
        "current_term_date": prev_jq.getSolar().toYmd(),
        "next_term": next_jq.getName(),
        "next_term_date": next_jq.getSolar().toYmd(),
        "poetry": poetry,
        "season": season,
    }


@app.post("/api/tools/ziwei")
async def studio_calc_ziwei(req: ZiweiToolRequest) -> dict[str, Any]:
    try:
        return calc_ziwei(
            birth_date=req.birth_date,
            calendar=req.calendar.value,
            is_leap_month=req.is_leap_month,
            birth_time=req.birth_time,
            gender=req.gender.value if req.gender else None,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/calibrate-hour")
async def studio_calibrate_hour(req: CalibrateHourRequest) -> dict[str, Any]:
    try:
        return calibrate_birth_hour(
            birth_date=req.birth_date,
            calendar=req.calendar.value,
            is_leap_month=req.is_leap_month,
            gender=req.gender.value if req.gender else None,
            period=req.period,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/calibrate-events")
async def studio_calibrate_events(req: CalibrateEventsRequest) -> dict[str, Any]:
    """Reverse-calibrate birth hour across all 12 Shichen using historical life milestone years."""
    try:
        return calibrate_birth_hour_by_events(
            birth_date=req.birth_date,
            calendar=req.calendar.value,
            is_leap_month=req.is_leap_month,
            gender=req.gender.value if req.gender else None,
            birth_place=req.birth_place,
            events=[e.model_dump() for e in req.events],
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/tools/report")
async def studio_generate_report(req: ReportGenerateRequest, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    try:
        report = generate_panoramic_report(
            kb=kb,
            profile_name=req.profile_name,
            birth_date=req.birth_date,
            calendar=req.calendar.value,
            is_leap_month=req.is_leap_month,
            birth_time=req.birth_time,
            gender=req.gender.value if req.gender else None,
            birth_place=req.birth_place,
            target_year=req.target_year,
            use_true_solar_time=req.use_true_solar_time,
            late_zi_mode=req.late_zi_mode,
            dst_adjust=req.dst_adjust,
            enable_network_geocode=settings.enable_network_geocode,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    saved = app_store.save_report(report, client_id=cid)
    return {"ok": True, "report": saved, "reports": app_store.list_reports(client_id=cid)}


@app.get("/api/app/profiles")
async def list_app_profiles(request: Request) -> dict[str, Any]:
    return {"profiles": app_store.list_profiles(client_id=_client_id_from(request))}


@app.post("/api/app/profiles")
async def upsert_app_profile(req: AppProfileUpsertRequest, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    raw_gender = str(req.gender or "").strip().lower()
    gender_norm = "male" if raw_gender in {"male", "男"} else ("female" if raw_gender in {"female", "女"} else None)
    try:
        bz = calc_bazi(
            birth_date=req.birth_date,
            calendar=req.calendar,
            is_leap_month=req.is_leap_month,
            birth_time=req.birth_time,
            gender=gender_norm,
            birth_place=req.birth_place,
            use_true_solar_time=req.use_true_solar_time,
            late_zi_mode=req.late_zi_mode,
            dst_adjust=req.dst_adjust,
        )
        ast = calc_astrology(
            birth_date=bz["solar"],
            birth_time=req.birth_time,
            birth_place=req.birth_place,
            enable_network_geocode=settings.enable_network_geocode,
        )
        zw = calc_ziwei(
            birth_date=req.birth_date,
            calendar=req.calendar,
            is_leap_month=req.is_leap_month,
            birth_time=req.birth_time,
            gender=gender_norm,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    bazi_summary = f"{bz['bazi']['year']} {bz['bazi']['month']} {bz['bazi']['day']} {bz['bazi']['time'] or '未知'}"
    astro_summary = f"太阳{ast['summary']['sun_sign']} · 月亮{ast['summary']['moon_sign']}" + (
        f" · 上升{ast['summary']['asc_sign']}" if ast["summary"].get("asc_sign") else ""
    )
    ziwei_summary = f"{zw['bureau']} · 命宫{zw['ming_summary']}"

    saved = app_store.upsert_profile({
        **req.model_dump(),
        "gender": gender_norm,
        "bazi_summary": bazi_summary,
        "astro_summary": astro_summary,
        "ziwei_summary": ziwei_summary,
    }, client_id=cid)
    return {"ok": True, "profile": saved, "profiles": app_store.list_profiles(client_id=cid)}


@app.post("/api/app/profiles/{profile_id}/primary")
async def set_primary_app_profile(profile_id: str, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    prof = app_store.set_primary_profile(profile_id, client_id=cid)
    if not prof:
        raise HTTPException(status_code=404, detail="未找到档案")
    return {"ok": True, "profile": prof, "profiles": app_store.list_profiles(client_id=cid)}


@app.post("/api/app/profiles/{profile_id}/activate")
async def activate_app_profile_into_session(profile_id: str, session_id: str, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    prof = app_store.get_profile(profile_id, client_id=cid)
    if not prof:
        raise HTTPException(status_code=404, detail="未找到档案")
    session = state_store.get_or_create(session_id)
    raw_g = str(prof.get("gender") or "").strip().lower()
    g_enum = Gender.MALE if raw_g in {"male", "男"} else (Gender.FEMALE if raw_g in {"female", "女"} else None)
    cal_enum = CalendarType.LUNAR if prof.get("calendar") == "lunar" else CalendarType.SOLAR

    bz = calc_bazi(
        birth_date=prof["birth_date"],
        calendar=cal_enum.value,
        is_leap_month=bool(prof.get("is_leap_month", False)),
        birth_time=prof.get("birth_time"),
        gender=g_enum.value if g_enum else None,
        birth_place=prof.get("birth_place"),
        use_true_solar_time=bool(prof.get("use_true_solar_time", False)),
        late_zi_mode=prof.get("late_zi_mode") or "same_day",
        dst_adjust=bool(prof.get("dst_adjust", False)),
    )
    ast = calc_astrology(
        birth_date=bz["solar"],
        birth_time=prof.get("birth_time"),
        birth_place=prof.get("birth_place"),
        enable_network_geocode=settings.enable_network_geocode,
    )
    session.bazi_chart = bz
    session.astro_chart = ast
    session.profile = BirthProfile(
        calendar=cal_enum,
        birth_date=prof["birth_date"],
        is_leap_month=bool(prof.get("is_leap_month", False)),
        birth_time=prof.get("birth_time"),
        gender=g_enum,
        birth_place=prof.get("birth_place"),
        solar_date_resolved=bz["solar"],
        verified=True,
    )
    state_store.touch(session)
    return {"ok": True, "profile": prof, "session_summary": state_store.summarize(session)}


@app.delete("/api/app/profiles/{profile_id}")
async def delete_app_profile(profile_id: str, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    ok = app_store.delete_profile(profile_id, client_id=cid)
    if not ok:
        raise HTTPException(status_code=404, detail="未找到档案")
    return {"ok": True, "profiles": app_store.list_profiles(client_id=cid)}


@app.get("/api/app/conversations")
async def list_app_conversations(request: Request) -> dict[str, Any]:
    return {"conversations": app_store.list_conversations(client_id=_client_id_from(request))}


@app.post("/api/app/conversations")
async def save_app_conversation(body: dict[str, Any], request: Request) -> dict[str, Any]:
    app_store.save_conversation_snapshot(body, client_id=_client_id_from(request))
    return {"ok": True}


@app.delete("/api/app/conversations/{conv_id}")
async def delete_app_conversation(conv_id: str, request: Request) -> dict[str, Any]:
    app_store.delete_conversation(conv_id, client_id=_client_id_from(request))
    state_store.delete(conv_id)
    return {"ok": True}


@app.post("/api/app/messages/{msg_id}/bookmark")
async def toggle_app_bookmark(msg_id: str, req: BookmarkToggleRequest, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    app_store.toggle_bookmark(msg_id, req.bookmarked, client_id=cid)
    return {"ok": True, "bookmarks": app_store.list_bookmarks(client_id=cid)}


@app.get("/api/app/bookmarks")
async def list_app_bookmarks(request: Request) -> dict[str, Any]:
    return {"bookmarks": app_store.list_bookmarks(client_id=_client_id_from(request))}


@app.get("/api/app/reports")
async def list_app_reports(request: Request) -> dict[str, Any]:
    return {"reports": app_store.list_reports(client_id=_client_id_from(request))}


@app.get("/api/app/reports/{report_id}")
async def get_app_report(report_id: str, request: Request) -> dict[str, Any]:
    rep = app_store.get_report(report_id, client_id=_client_id_from(request))
    if not rep:
        raise HTTPException(status_code=404, detail="报告不存在")
    return {"report": rep}


@app.delete("/api/app/reports/{report_id}")
async def delete_app_report(report_id: str, request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    ok = app_store.delete_report(report_id, client_id=cid)
    if not ok:
        raise HTTPException(status_code=404, detail="报告不存在")
    return {"ok": True, "reports": app_store.list_reports(client_id=cid)}


@app.get("/api/app/backup/export")
async def export_app_backup(request: Request) -> dict[str, Any]:
    return app_store.export_backup(client_id=_client_id_from(request))


@app.post("/api/app/backup/import")
async def import_app_backup(body: dict[str, Any], request: Request) -> dict[str, Any]:
    cid = _client_id_from(request)
    try:
        counts = app_store.import_backup(body, client_id=cid)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "ok": True,
        "imported": counts,
        "profiles": app_store.list_profiles(client_id=cid),
        "reports": app_store.list_reports(client_id=cid),
    }


# ---------------------------------------------------------------------------
# Knowledge Base CRUD & Live Hybrid Search Endpoints
# ---------------------------------------------------------------------------
@app.get("/api/knowledge/docs")
async def list_knowledge_docs(system: str | None = None) -> dict[str, Any]:
    try:
        return kb_manager.list_documents(system=system)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/knowledge/docs/{system}/{filename:path}")
async def read_knowledge_doc(system: str, filename: str) -> dict[str, Any]:
    try:
        return kb_manager.read_document(system, filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/knowledge/docs")
async def create_knowledge_doc(req: KnowledgeDocCreateRequest, request: Request) -> dict[str, Any]:
    _require_admin(request)
    try:
        return kb_manager.create_document(
            system=req.system.value,
            filename=req.filename,
            content=req.content,
            overwrite=req.overwrite,
        )
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/knowledge/docs/{system}/{filename:path}")
async def update_knowledge_doc(
    system: str,
    filename: str,
    req: KnowledgeDocUpdateRequest,
    request: Request,
) -> dict[str, Any]:
    _require_admin(request)
    try:
        return kb_manager.update_document(system, filename, req.content)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/knowledge/docs/{system}/{filename:path}")
async def delete_knowledge_doc(system: str, filename: str, request: Request) -> dict[str, Any]:
    _require_admin(request)
    try:
        return kb_manager.delete_document(system, filename)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/knowledge/search")
async def test_knowledge_search(req: KnowledgeSearchRequest) -> dict[str, Any]:
    return search_knowledge(kb=kb, system=req.system, query=req.query, top_k=req.top_k)


@app.post("/api/knowledge/reindex")
async def reindex_knowledge(request: Request) -> dict[str, Any]:
    _require_admin(request)
    return kb_manager.reindex()


# ==============================================================================
# Admin Operations Console APIs (Auth-Protected: Langfuse + Dify + SoybeanAdmin)
# ==============================================================================
class AdminLoginRequest(BaseModel):
    password: str | None = None
    quick_local: bool = False


def _admin_token_from(request: Request) -> str | None:
    tok = (request.headers.get("X-Admin-Token") or "").strip()
    if tok:
        return tok
    auth = (request.headers.get("Authorization") or "").strip()
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


def _require_admin(request: Request) -> None:
    if not admin_auth.verify_token(_admin_token_from(request)):
        raise HTTPException(status_code=401, detail="需要管理员身份验证，请先登录后台。")


@app.get("/api/admin/auth/status")
async def admin_auth_status(request: Request) -> dict[str, Any]:
    return admin_auth.auth_status(
        token=_admin_token_from(request),
        is_local_dev=_is_local_dev_request(request),
    )


@app.post("/api/admin/login")
async def admin_login(req: AdminLoginRequest, request: Request) -> dict[str, Any]:
    try:
        return admin_auth.login(
            password=req.password,
            is_local_dev=_is_local_dev_request(request),
            quick_local=req.quick_local,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


@app.post("/api/admin/logout")
async def admin_logout(request: Request) -> dict[str, Any]:
    admin_auth.revoke_token(_admin_token_from(request))
    return {"ok": True}


@app.get("/api/admin/overview")
async def admin_overview(request: Request) -> dict[str, Any]:
    _require_admin(request)
    return admin_service.get_overview(
        settings=settings,
        kb=kb,
        provider_store=provider_store,
        active_session_count=len(getattr(state_store, "_sessions", {})),
    )


@app.get("/api/admin/traces")
async def admin_traces(
    request: Request,
    status: str = "all",
    q: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    _require_admin(request)
    return admin_service.list_traces(status=status, query=q, limit=limit, offset=offset)


@app.get("/api/admin/traces/export")
async def admin_export_traces(request: Request) -> FileResponse:
    _require_admin(request)
    if not settings.trace_log_path.exists():
        raise HTTPException(status_code=404, detail="尚无推演轨迹日志文件。")
    return FileResponse(
        path=str(settings.trace_log_path),
        media_type="application/x-ndjson",
        filename="suanmin_trace_log.jsonl",
    )


@app.get("/api/admin/database/{table}")
async def admin_database_table(request: Request, table: str, limit: int = 80) -> dict[str, Any]:
    _require_admin(request)
    try:
        return admin_service.list_database_table(table=table, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.delete("/api/admin/database/{table}/{record_id}")
async def admin_database_delete(request: Request, table: str, record_id: str) -> dict[str, Any]:
    _require_admin(request)
    try:
        ok = admin_service.delete_database_record(table=table, record_id=record_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not ok:
        raise HTTPException(status_code=404, detail="记录不存在或已删除。")
    return {"ok": True}


@app.get("/api/admin/evals")
async def admin_evals(request: Request) -> dict[str, Any]:
    _require_admin(request)
    return admin_service.get_eval_summary()


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    try:
        while True:
            raw = await ws.receive_text()
            msg = json.loads(raw)
            mtype = msg.get("type")
            chat_id = str(msg.get("chatId") or msg.get("sessionId") or f"chat-{uuid.uuid4().hex[:8]}")

            if mtype in {"user_turn", "start_skill"}:
                text = str(msg.get("text") or msg.get("initialText") or "").strip()
                if not text:
                    await ws.send_json({"type": "error", "chatId": chat_id, "message": "消息内容不能为空。"})
                    continue
                provider = provider_store.get_raw(msg.get("providerId"))
                mode_raw = msg.get("runMode") or RunMode.FULL_AGENT.value
                try:
                    run_mode = RunMode(mode_raw)
                except ValueError:
                    run_mode = RunMode.FULL_AGENT

                await ws.send_json({"type": "status", "chatId": chat_id, "phase": "thinking"})

                async def on_ev(ev: dict[str, Any]) -> None:
                    await ws.send_json({**ev, "chatId": chat_id})

                resp = await orchestrator.run_turn(
                    session_id=chat_id,
                    user_text=text,
                    run_mode=run_mode,
                    provider=provider,
                    on_event=on_ev,
                )
                await ws.send_json({
                    "type": "turn_complete",
                    "chatId": chat_id,
                    "response": resp.model_dump(),
                    "mock_db": mock_db.list_all(),
                })
                await ws.send_json({"type": "done", "chatId": chat_id})

            elif mtype == "close_chat":
                state_store.delete(chat_id)
                await ws.send_json({"type": "closed", "chatId": chat_id})

            elif mtype == "ping":
                await ws.send_json({"type": "pong"})

    except WebSocketDisconnect:
        return


# Serve built Vue SPA in production single-process mode
if settings.frontend_dist.exists():
    assets_dir = settings.frontend_dist / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/") or full_path.startswith("ws"):
            raise HTTPException(status_code=404, detail="Not Found")
        candidate = settings.frontend_dist / full_path
        if candidate.is_file():
            headers = {"Cache-Control": "no-cache"} if candidate.name in {"index.html", "manifest.webmanifest"} else None
            return FileResponse(str(candidate), headers=headers)
        return FileResponse(
            str(settings.frontend_dist / "index.html"),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )
