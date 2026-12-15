"""Expose the same custom read-only tool through REST or MCP."""

import argparse
import asyncio

from suanmin import almanac
from suanmin.tools import Inputs, Tool


class SolarDay(Inputs):
    date: str


def next_term(date: str) -> dict:
    name, day = almanac(date)["jieqi"]["next"]
    return {"name": name, "date": day}


tool = Tool("next_term", "Find the next solar term after local midnight.", SolarDay, next_term)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("transport", choices=("serve", "mcp"))
    if parser.parse_args().transport == "serve":
        import uvicorn
        from suanmin.api import create_app

        uvicorn.run(create_app(extra_tools=[tool]), host="127.0.0.1", port=8765, access_log=False)
    else:
        from suanmin.mcp_server import run_stdio

        asyncio.run(run_stdio(extra_tools=[tool]))
