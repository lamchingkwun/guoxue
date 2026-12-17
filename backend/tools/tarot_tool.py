"""Read-Only Tool 5: Tarot Draw & Golden Dawn Astrological Correspondence Bridge.

Wraps Know-your-fate's deterministic draw_cards.py, tarot_astro_link.py, and tally.py
as in-memory Python calls.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_TOOLS_DIR = Path(__file__).resolve().parent
for _p in (str(_TOOLS_DIR / "vendor"), str(_TOOLS_DIR / "legacy_astro")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import draw_cards as _legacy_draw  # type: ignore[import-not-found]
import tally as _legacy_tally  # type: ignore[import-not-found]
import tarot_astro_link as _legacy_link  # type: ignore[import-not-found]

THREE_CARD_SPREADS = {
    spread["name_zh"]: key for key, spread in _legacy_draw.SPREADS.items() if len(spread["positions"]) == 3
}


def draw_tarot(
    *,
    spread: str = "situation-action-outcome",
    seed: str | None = None,
    cards: list[str] | None = None,
    orientations: list[str] | None = None,
    astro_chart: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Draw or lay fixed tarot cards and compute Golden Dawn astrology correspondence."""
    try:
        if cards:
            spread_res = _legacy_draw.lay_fixed(spread, cards, orientations)
        else:
            spread_res = _legacy_draw.draw(spread, seed=seed, allow_reversed=True)
    except SystemExit as exc:
        raise ValueError(f"塔罗抽牌参数非法：{exc}") from exc

    drawn = spread_res.get("cards") or []
    card_ids = [c["card_id"] for c in drawn]
    card_orients = ["reversed" if c.get("reversed") else "upright" for c in drawn]

    link_res = _legacy_link.build_link(card_ids, card_orients, astro_chart)
    tally_res = _legacy_tally.build_tally(spread_res, astro_chart)

    warnings: list[str] = []
    if astro_chart is None:
        warnings.append("未载入星盘，本次按牌阵解读。")
    elif link_res.get("resonance_count", 0) == 0:
        warnings.append("本次牌阵与本命星盘没有直接对应。")

    return {
        "spread": spread_res,
        "correspondence": link_res,
        "tally": tally_res,
        "seed": spread_res.get("seed"),
        "warnings": warnings,
    }
