"""In-memory multi-turn session state store preserving natal charts & tarot draws."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.ontology.schemas import SessionState
from backend.storage.visitor import current_client_id


class SessionStateStore:
    """Stores per-session verified charts, draw states, pending confirmations, and history."""

    def __init__(self, max_sessions: int = 200) -> None:
        self._sessions: dict[tuple[str, str], SessionState] = {}
        self._max_sessions = max_sessions

    def get_or_create(self, session_id: str) -> SessionState:
        key = (current_client_id(), session_id)
        if key not in self._sessions:
            if len(self._sessions) >= self._max_sessions:
                oldest = next(iter(self._sessions))
                del self._sessions[oldest]
            self._sessions[key] = SessionState(session_id=session_id)
        return self._sessions[key]

    def get(self, session_id: str) -> SessionState | None:
        return self._sessions.get((current_client_id(), session_id))

    def delete(self, session_id: str) -> bool:
        return self._sessions.pop((current_client_id(), session_id), None) is not None

    def forget_visitor(self) -> None:
        owner = current_client_id()
        for key in list(self._sessions):
            if key[0] == owner:
                self._sessions.pop(key, None)

    def touch(self, session: SessionState) -> None:
        session.updated_at = datetime.now(timezone.utc).isoformat()

    def replace_charts(
        self, session: SessionState, bazi: dict[str, Any] | None, astro: dict[str, Any] | None
    ) -> None:
        """Switch profiles as a pair, so a skipped chart never comes from a different profile."""
        session.bazi_chart = bazi
        session.astro_chart = astro
        session.last_fortune = session.last_almanac = session.last_tarot = None
        session.pending_request = None

    def summarize(self, session: SessionState) -> dict[str, Any]:
        """Compact summary for the right-hand '会话状态与核验' UI card."""
        prof = session.profile
        bz = session.bazi_chart
        ast = session.astro_chart
        tr = session.last_tarot

        return {
            "session_id": session.session_id,
            "has_profile": prof is not None and bool(prof.birth_date),
            "profile": {
                # Keep the date and its calendar on the same scale for browser recalculation.
                "calendar": "solar" if prof.solar_date_resolved else prof.calendar.value,
                "birth_date": prof.solar_date_resolved or prof.birth_date,
                "is_leap_month": False if prof.solar_date_resolved else prof.is_leap_month,
                "input_date": prof.birth_date,
                "input_calendar": prof.calendar.value,
                "input_is_leap_month": prof.is_leap_month,
                "birth_time": prof.birth_time,
                "gender": ("男" if prof.gender.value == "male" else "女") if prof.gender else None,
                "birth_place": prof.birth_place,
                "verified": prof.verified,
            }
            if prof and prof.birth_date
            else None,
            "bazi_summary": {
                "pillars": bz["bazi"],
                "calculation_basis": bz.get("calculation_basis"),
                "day_master": f"{bz['day_master']['gan']}({bz['day_master']['yinyang']}{bz['day_master']['wuxing']})",
                "zodiac": bz["zodiac"],
            }
            if bz
            else None,
            "astro_summary": ast.get("summary") if ast else None,
            "tarot_summary": {
                "spread": tr["spread"]["spread_name_zh"],
                "seed": tr["seed"],
                "cards": [
                    {"position": c["position"], "name_zh": c["name_zh"], "orientation": c["orientation"]}
                    for c in tr["spread"]["cards"]
                ],
            }
            if tr
            else None,
            "pending_action_count": sum(
                1 for a in session.pending_actions.values() if a.status == "pending"
            ),
        }
