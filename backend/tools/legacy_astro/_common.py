"""Shared CLI contract for every script in this skill.

One error shape, one exit-code table, one place that decides how JSON reaches
stdout. Scripts stay thin; nothing here knows anything about tarot or astrology.
"""

from __future__ import annotations

import json
import sys
from datetime import date, datetime, time
from typing import NoReturn

EXIT_OK = 0
EXIT_BAD_ARGS = 2
EXIT_OUT_OF_RANGE = 3
EXIT_MISSING_DEP = 4
EXIT_RUNTIME = 5


def fail(message: str, code: int = EXIT_BAD_ARGS, **extra) -> NoReturn:
    """Emit a machine-readable error on stdout, a human one on stderr, and exit.

    Errors are never swallowed and never printed as a bare traceback: the caller
    (the skill, or a test) always gets parseable JSON.
    """
    payload = {"error": message, **extra}
    print(json.dumps(payload, ensure_ascii=False))
    print(f"错误: {message}", file=sys.stderr)
    sys.exit(code)


def emit(payload: dict, human: str = "", want_json: bool = False) -> None:
    """Print a result. `--json` gives JSON only; otherwise human text then JSON."""
    if want_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if human:
        print(human)
    print(json.dumps(payload, ensure_ascii=False, indent=2))


def parse_date_arg(raw: str) -> date:
    """Parse YYYY-MM-DD, rejecting anything else loudly."""
    try:
        return datetime.strptime(raw.strip(), "%Y-%m-%d").date()
    except ValueError:
        fail(f"日期格式应为 YYYY-MM-DD，收到 {raw!r}")


def parse_time_arg(raw: str) -> time:
    """Parse HH:MM (or HH:MM:SS), rejecting anything else loudly."""
    cleaned = raw.strip()
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(cleaned, fmt).time()
        except ValueError:
            continue
    fail(f"时刻格式应为 HH:MM（24 小时制），收到 {raw!r}")


def load_json_file(path: str, what: str) -> dict:
    """Read a JSON file produced by an earlier script in the pipeline."""
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError:
        fail(f"找不到{what}文件: {path}", EXIT_BAD_ARGS)
    except json.JSONDecodeError as exc:
        fail(f"{what}文件不是合法 JSON: {path} ({exc})", EXIT_BAD_ARGS)


def read_json_stdin_or_file(value: str, what: str) -> dict:
    """Accept either an inline JSON string or a path to a JSON file."""
    stripped = value.strip()
    if stripped.startswith("{"):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError as exc:
            fail(f"{what} 不是合法 JSON: {exc}", EXIT_BAD_ARGS)
    return load_json_file(stripped, what)
