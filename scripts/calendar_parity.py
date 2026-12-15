"""Compare the local Python and JS implementations on synthetic clock times."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from suanmin import bazi  # noqa: E402
from backend.tools.bazi_tool import calc_bazi  # noqa: E402
from backend.tools.fortune_tool import calc_bazi_fortune  # noqa: E402

CASES = [
    ("1900-01-01", None, {}),
    ("1998-05-12", "08:30", {}),
    ("2000-01-01", "12:00", {}),
    ("2000-02-29", "00:00", {}),
    ("2023-02-01", "01:30", {"calendar":"lunar", "leap":True}),
    ("2023-02-01", "01:30", {"calendar":"lunar"}),
    ("2024-02-04", None, {}),
    ("2024-02-04", "16:27", {}),
    ("2024-02-04", "16:28", {}),
    ("2024-09-30", "22:59", {}),
    ("2024-09-30", "23:00", {}),
    ("2024-09-30", "23:00", {"late_zi":"next_day"}),
    ("2024-10-01", "00:00", {}),
    ("2100-12-31", "23:45", {}),
]


def main() -> None:
    program = """
    import {bazi} from './src/sdk.js';
    import {readFileSync} from 'node:fs';
    const cases=JSON.parse(readFileSync(0,'utf8'));
    const results=cases.map(row=>{
      const {solar,bazi:pillars}=bazi(...row);
      return {solar,bazi:pillars};
    });
    process.stdout.write(JSON.stringify(results));
    """
    raw = subprocess.check_output(
        ["node", "--input-type=module", "-e", program], cwd=ROOT / "frontend",
        input=json.dumps(CASES).encode(),
    )
    actual = json.loads(raw)
    errors = []
    for (date, time, options), js in zip(CASES, actual, strict=True):
        result = bazi(date, time, **options)
        expected = {key: result[key] for key in ("solar", "bazi")}
        if js != expected:
            errors.append((date, time, options, expected, js))
    if errors:
        raise SystemExit(json.dumps(errors, ensure_ascii=False, indent=2))
    print(f"Calendar parity: {len(CASES)} / {len(CASES)} (solar date and all available pillars)")

    fortune_cases = [
        {"birth_date": d, "birth_time": t, "gender": gender, "target_year": 2026,
         "calendar": options.get("calendar", "solar"), "is_leap_month": options.get("leap", False),
         "late_zi_mode": options.get("late_zi", "same_day")}
        for d, t, options in CASES if t
        for gender in ("male", "female")
    ]
    fortune_program = """
    import {calcLocalFortune} from './src/engine/localBaziEngine.js';
    import {readFileSync} from 'node:fs';
    const cases = JSON.parse(readFileSync(0, 'utf8'));
    const results = cases.map(row => calcLocalFortune(row).bazi_fortune.dayun_list.map(
      ({ganzhi, start_age, end_age, start_year, end_year, score}) =>
        [ganzhi, start_age, end_age, start_year, end_year, score]));
    process.stdout.write(JSON.stringify(results));
    """
    raw = subprocess.check_output(
        ["node", "--input-type=module", "-e", fortune_program], cwd=ROOT / "frontend",
        input=json.dumps(fortune_cases).encode(),
    )
    actual = json.loads(raw)
    fields = ("ganzhi", "start_age", "end_age", "start_year", "end_year", "score")
    for case, js in zip(fortune_cases, actual, strict=True):
        target_year = case["target_year"]
        chart = calc_bazi(**{key: value for key, value in case.items() if key != "target_year"})
        result = calc_bazi_fortune(bazi_chart=chart, gender=case["gender"], target_year=target_year)
        expected = [[row[key] for key in fields] for row in result["dayun_list"]]
        if expected != js:
            errors.append((case, expected, js))
    if errors:
        raise SystemExit(json.dumps(errors, ensure_ascii=False, indent=2))
    print(f"Dayun parity: {len(fortune_cases)} / {len(fortune_cases)} (periods, ages, years and scores)")


if __name__ == "__main__":
    main()
