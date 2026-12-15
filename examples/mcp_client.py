"""Start a local stdio server, call two read-only tools, then close the session."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    params = StdioServerParameters(command=sys.executable, args=["-m", "suanmin", "mcp"])
    async with stdio_client(params) as streams:
        async with ClientSession(*streams) as session:
            await session.initialize()
            print([tool.name for tool in (await session.list_tools()).tools])
            for name, payload, key in [
                ("bazi", {"date": "2000-01-01", "time": "12:00"}, "bazi"),
                ("search", {"query": "立春", "limit": 1}, "chunks"),
            ]:
                result = await session.call_tool(name, payload)
                if result.isError or not result.structuredContent:
                    raise RuntimeError(f"{name} failed")
                value = result.structuredContent[key]
                print(value[0]["chunk_id"] if name == "search" else value)


if __name__ == "__main__":
    asyncio.run(main())
