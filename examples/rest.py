"""Against a running 'suanmin serve'. Uses only the standard library."""

import json
from urllib.request import ProxyHandler, Request, build_opener


def call(name, **fields):
    request = Request(
        f"http://127.0.0.1:8765/v1/{name}",
        data=json.dumps(fields).encode(),
        headers={"Content-Type": "application/json"},
    )
    with build_opener(ProxyHandler({})).open(request, timeout=5) as response:
        return json.load(response)


if __name__ == "__main__":
    print(call("bazi", date="2000-01-01", time="12:00")["bazi"])
    print(call("search", query="立春", limit=1)["chunks"][0]["chunk_id"])
