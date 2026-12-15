"""Permanent SQLite User App Data APIRouter (Profiles, Chats, Bookmarks, Reports, Backup)."""

from __future__ import annotations

import sqlite3
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from backend.ontology.schemas import BirthProfile, CalendarType, Gender
from backend.storage.backup import Conversation, ProfileInput
from backend.tools.astro_tool import calc_astrology
from backend.tools.bazi_tool import calc_bazi
from backend.tools.ziwei_tool import calc_ziwei


class BookmarkToggleRequest(BaseModel):
    bookmarked: bool = True


def build_app_data_router(
    *,
    settings: Any,
    app_store: Any,
    mock_db: Any,
    state_store: Any,
    client_id_from: Callable[[Request], str],
) -> APIRouter:
    router = APIRouter(prefix="/api/app", tags=["app_data"])

    @router.get("/profiles")
    def list_app_profiles(request: Request) -> dict[str, Any]:
        return {"profiles": app_store.list_profiles(client_id=client_id_from(request))}

    @router.post("/profiles")
    def upsert_app_profile(req: ProfileInput, request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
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

        saved = app_store.upsert_profile(
            {
                **req.model_dump(),
                "gender": gender_norm,
                "bazi_summary": bazi_summary,
                "astro_summary": astro_summary,
                "ziwei_summary": ziwei_summary,
            },
            client_id=cid,
        )
        return {"ok": True, "profile": saved, "profiles": app_store.list_profiles(client_id=cid)}

    @router.post("/profiles/{profile_id}/primary")
    def set_primary_app_profile(profile_id: str, request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
        prof = app_store.set_primary_profile(profile_id, client_id=cid)
        if not prof:
            raise HTTPException(status_code=404, detail="未找到档案")
        return {"ok": True, "profile": prof, "profiles": app_store.list_profiles(client_id=cid)}

    @router.post("/profiles/{profile_id}/activate")
    async def activate_app_profile_into_session(profile_id: str, session_id: str, request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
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
        state_store.replace_charts(session, bz, ast)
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

    @router.delete("/profiles/{profile_id}")
    def delete_app_profile(profile_id: str, request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
        ok = app_store.delete_profile(profile_id, client_id=cid)
        if not ok:
            raise HTTPException(status_code=404, detail="未找到档案")
        return {"ok": True, "profiles": app_store.list_profiles(client_id=cid)}

    @router.get("/conversations")
    def list_app_conversations(request: Request) -> dict[str, Any]:
        return {"conversations": app_store.list_conversations(client_id=client_id_from(request))}

    @router.post("/conversations")
    def save_app_conversation(body: Conversation, request: Request) -> dict[str, Any]:
        try:
            app_store.save_conversation_snapshot(body.model_dump(), client_id=client_id_from(request))
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="对话中存在重复消息编号。") from exc
        return {"ok": True}

    @router.delete("/conversations/{conv_id}")
    async def delete_app_conversation(conv_id: str, request: Request) -> dict[str, Any]:
        app_store.delete_conversation(conv_id, client_id=client_id_from(request))
        state_store.delete(conv_id)
        return {"ok": True}

    @router.post("/messages/{msg_id}/bookmark")
    def toggle_app_bookmark(msg_id: str, req: BookmarkToggleRequest, request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
        if not app_store.toggle_bookmark(msg_id, req.bookmarked, client_id=cid):
            raise HTTPException(status_code=404, detail="消息不存在。")
        return {"ok": True, "bookmarks": app_store.list_bookmarks(client_id=cid)}

    @router.get("/bookmarks")
    def list_app_bookmarks(request: Request) -> dict[str, Any]:
        return {"bookmarks": app_store.list_bookmarks(client_id=client_id_from(request))}

    @router.get("/reports")
    def list_app_reports(request: Request) -> dict[str, Any]:
        return {"reports": app_store.list_reports(client_id=client_id_from(request))}

    @router.get("/reports/{report_id}")
    def get_app_report(report_id: str, request: Request) -> dict[str, Any]:
        rep = app_store.get_report(report_id, client_id=client_id_from(request))
        if not rep:
            raise HTTPException(status_code=404, detail="报告不存在")
        return {"report": rep}

    @router.delete("/reports/{report_id}")
    def delete_app_report(report_id: str, request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
        ok = app_store.delete_report(report_id, client_id=cid)
        if not ok:
            raise HTTPException(status_code=404, detail="报告不存在")
        return {"ok": True, "reports": app_store.list_reports(client_id=cid)}

    @router.delete("/personal-records")
    async def clear_personal_records(request: Request) -> dict[str, bool]:
        if request.headers.get("X-Confirm-Erase") != "personal-records":
            raise HTTPException(status_code=400, detail="请先确认清除范围。")
        app_store.clear_personal_records(client_id_from(request), mock_db.db_path)
        state_store.forget_visitor()
        return {"ok": True}

    @router.get("/backup/export")
    def export_app_backup(request: Request) -> dict[str, Any]:
        return app_store.export_backup(client_id=client_id_from(request), mood_db=mock_db.db_path)

    @router.post("/backup/import")
    def import_app_backup(body: dict[str, Any], request: Request) -> dict[str, Any]:
        cid = client_id_from(request)
        try:
            counts = app_store.import_backup(body, client_id=cid, mood_db=mock_db.db_path)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "ok": True,
            "imported": counts,
            "moods": mock_db.list_moods(),
            "profiles": app_store.list_profiles(client_id=cid),
            "reports": app_store.list_reports(client_id=cid),
        }

    return router
