"""京房八宫与纳支。Use the same tables as the browser, without a clock or RNG."""

import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def _table() -> dict:
    path = Path(__file__).with_name("data") / "hexagrams.json"
    if not path.is_file():
        path = Path(__file__).resolve().parents[1] / "frontend/src/engine/hexagrams.json"
    return json.loads(path.read_text(encoding="utf-8"))


def liuyao(values: list[int], day: str) -> dict:
    """Resolve six recorded lines (bottom first) for a given sexagenary day."""
    if not isinstance(values, list) or len(values) != 6 or any(
        type(v) is not int or not 6 <= v <= 9 for v in values
    ):
        raise ValueError("Expected six integers from 6 to 9, bottom first.")
    if not isinstance(day, str) or len(day) != 2:
        raise ValueError("Expected a sexagenary day, e.g. 甲子.")
    stem = "甲乙丙丁戊己庚辛壬癸".find(day[0])
    branch = "子丑寅卯辰巳午未申酉戌亥".find(day[1])
    if min(stem, branch) < 0 or stem % 2 != branch % 2:
        raise ValueError("Invalid sexagenary day.")
    t = _table()
    mask = sum((v % 2) << i for i, v in enumerate(values))
    moves = [rank for rank, v in enumerate(values, 1) if v in (6, 9)]
    other = mask ^ sum(1 << (rank - 1) for rank in moves)
    main = t["names"][mask >> 3][mask & 7]
    changed = t["names"][other >> 3][other & 7] if moves else None
    # Undo each palace transformation until lower and upper trigrams match.
    stage = next(i for i, x in enumerate(t["changes"]) if (mask ^ x) % 8 == (mask ^ x) >> 3)
    index = (mask ^ t["changes"][stage]) & 7
    palace = t["palaces"][index]
    host = t["host"][stage]
    phase = t["phase"].index(t["elements"][index])
    detail = f"，变卦{changed}，第{'、'.join(map(str, moves))}爻动" if moves else "，静卦"
    facts = [f"{day}日 · {palace}宫 · 本卦{main}{detail}"]
    rows = []
    for i, n in enumerate(values):
        rank = i + 1
        zhi = t["branches"][mask & 7 if i < 3 else mask >> 3][i]
        wx = t["branchElements"][zhi]
        animal = t["animals"][(t["animalStart"][stem] + i) % 6]
        relative = t["kin"][(t["phase"].index(wx) - phase) % 5]
        mark = "世" if rank == host else "应" if abs(rank - host) == 3 else ""
        rows.append(dict(n=n, rank=rank, animal=animal, zhi=zhi, wx=wx, moving=rank in moves,
                         relative=relative, mark=mark))
        state = ("老阴", "少阳", "少阴", "老阳")[n - 6]
        facts.append(f"第{rank}爻 · {state} {animal} {relative} {zhi}{wx} {mark}".rstrip())
    return dict(day=day, main=main, changed=changed, palace=palace, moves=moves, rows=rows,
                facts=facts, title=main + (" → " + changed if changed else " · 静卦"))
