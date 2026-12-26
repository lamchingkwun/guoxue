"""JSON commands plus optional local REST and stdio MCP servers."""

from __future__ import annotations

import argparse
import json
import sys
from importlib.util import find_spec
from pathlib import Path

from . import KnowledgeBase, almanac, bazi, liuyao, search, ziwei


def doctor(kb: Path | None = None) -> dict:
    """Exercise bundled resources using synthetic values. Don't inspect user settings."""
    library = KnowledgeBase(kb)
    checks = {
        "bazi": bazi("2000-01-01", "12:00")["bazi"]["day"] == "戊午",
        "ziwei": len(ziwei("2000-01-01", "12:00")["palaces"]) == 12,
        "liuyao": liuyao([6, 7, 7, 7, 7, 7], "甲子")["changed"] == "乾为天",
        "almanac": len(almanac("2000-01-01")["times"]) == 13,
    }
    return {
        "ok": all(checks.values()), "checks": checks, "python": sys.version.split()[0],
        "library": "custom" if kb is not None else "bundled", "chunks": len(library),
        "extras": {
            "api": all(find_spec(name) is not None for name in ("fastapi", "uvicorn")),
            "mcp": find_spec("mcp") is not None,
        },
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="suanmin", description="Local calendar tools. Output is JSON.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, target in (("bazi", bazi), ("almanac", almanac), ("ziwei", ziwei)):
        command = commands.add_parser(name, help=target.__doc__)
        command.add_argument("date", metavar="YYYY-MM-DD")
        command.add_argument("--time", metavar="HH:MM", required=name == "ziwei")
        if name == "bazi":
            command.add_argument("--calendar", choices=["solar", "lunar"], default="solar")
            command.add_argument("--leap", action="store_true", help="Lunar leap month")
            command.add_argument("--late-zi", choices=["same_day", "next_day"], default="same_day")
        command.set_defaults(run=target)
    cast = commands.add_parser("liuyao", help=liuyao.__doc__)
    cast.add_argument("values", nargs=6, type=int, metavar="LINE", help="6–9, bottom line first")
    cast.add_argument("--day", required=True, help="Day stem and branch, e.g. 甲子")
    cast.set_defaults(run=liuyao)
    lookup = commands.add_parser("search", help="Look up citations by keyword or chunk ID")
    lookup.add_argument("query")
    lookup.add_argument("--limit", type=int, default=5)
    lookup.set_defaults(run=search)
    check = commands.add_parser("doctor", help="Check local calendar data and optional dependencies")
    check.set_defaults(run=doctor)
    serve = commands.add_parser("serve", help="Run the REST adapter on 127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)
    mcp = commands.add_parser("mcp", help="Run the stdio MCP adapter")
    for command in (lookup, check, serve, mcp):
        command.add_argument("--kb", type=Path, help="Replace the bundled index with a Markdown directory")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = vars(_parser().parse_args(argv))
    name = args.pop("command")
    try:
        if name == "serve":
            if not 1 <= args["port"] <= 65535:
                raise ValueError("Use a port between 1 and 65535.")
            import uvicorn
            from .api import create_app

            uvicorn.run(create_app(args["kb"]), host="127.0.0.1", port=args["port"], access_log=False)
            return 0
        if name == "mcp":
            import asyncio
            from .mcp_server import run_stdio

            asyncio.run(run_stdio(args["kb"]))
            return 0
        result = args.pop("run")(**args)
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("ok", True) else 1
    except ModuleNotFoundError as exc:
        extra = "api" if name == "serve" else "mcp"
        print(f'Missing {exc.name}. From the checkout run: python -m pip install ".[{extra}]"', file=sys.stderr)
        return 1
    except (ValueError, OSError, RuntimeError) as exc:
        print(f"suanmin: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
