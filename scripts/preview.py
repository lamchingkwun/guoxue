"""Run an isolated, loopback-only build of the app."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8796)
    parser.add_argument("--build", action="store_true", help="Rebuild the frontend even if it exists.")
    parser.add_argument("--sync", action="store_true", help="Enable the voluntary encrypted snapshot endpoint.")
    parser.add_argument("--online", action="store_true", help="Enable the configured server-side model from .env.")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Choose a port from 1 to 65535.")
    try:
        import uvicorn
    except ImportError:
        parser.error("Install dependencies first: python -m pip install -r requirements-web.txt")

    base = f"http://127.0.0.1:{args.port}"
    if args.build or not (FRONTEND / "dist" / "index.html").is_file():
        npm = shutil.which("npm")
        if not npm:
            parser.error("Node.js and npm are required to build the web app.")
        env = {**os.environ, "VITE_BASE_PATH": "/", "VITE_SITE_URL": base + "/", "VITE_API_BASE": "", "VITE_STATIC_ONLY": "false"}
        if not (FRONTEND / "node_modules" / "vite").exists():
            subprocess.run([npm, "ci"], cwd=FRONTEND, check=True, env=env)
        subprocess.run([npm, "run", "build"], cwd=FRONTEND, check=True, env=env)

    data = ROOT / ".preview"
    data.mkdir(exist_ok=True)
    os.environ.update(
        APP_OFFLINE=str(not args.online).lower(), APP_PUBLIC="true", APP_HOST="127.0.0.1", PORT=str(args.port),
        APP_DATA_DIR=str(data), ALLOWED_ORIGINS=base, APP_ENABLE_SYNC=str(args.sync).lower(),
        LLM_INHERIT_CODEX="false", TRACE_INCLUDE_CONTENT="false", KNOWLEDGE_DIR="knowledge_base",
        ENABLE_NETWORK_WEATHER="false", ENABLE_NETWORK_GEOCODE="false", EMBEDDING_BACKEND="hybrid_tfidf_svd",
        OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
    )
    sys.path.insert(0, str(ROOT))
    if args.online:
        from backend.config import Settings

        if not Settings().llm_api_key:
            parser.error("--online requires LLM_API_KEY in the environment or project .env.")

    from starlette.middleware.trustedhost import TrustedHostMiddleware
    from backend.main import app

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    print(f"Local preview {base}/   Data: {data}   AI: {'online' if args.online else 'offline'}", flush=True)
    uvicorn.run(app, host="127.0.0.1", port=args.port, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
