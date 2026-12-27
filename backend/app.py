import asyncio
import os
from .adviser import detect
import json
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .engine import Engine
from .intake import classify
from .policy import Block


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError
    return d


def create(engine, token):
    async def worker():
        while True:
            await asyncio.sleep(1.6)
            await engine.consult()
            engine.run(tick=True)

    @asynccontextmanager
    async def lifespan(app):
        task = asyncio.create_task(worker())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def headers(request: Request, call_next):
        if request.url.path.startswith("/api/") and not secrets.compare_digest(
            request.headers.get("authorization", "").encode(),
            ("Bearer " + token).encode(),
        ):
            engine.run(error=Block("Permission", "Operator authentication required"))
            return JSONResponse({"error": "Access denied"}, 401)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
        )
        return response

    @app.get("/api/state")
    async def state():
        return engine.snapshot()

    @app.post("/api/control")
    async def control(request: Request):
        try:
            raw = bytearray()
            async with asyncio.timeout(3):
                async for part in request.stream():
                    if len(raw) + len(part) > 4096:
                        raise Block("Execution", "Request size limit")
                    raw.extend(part)
            c = json.loads(raw, object_pairs_hook=unique)
            if (
                isinstance(c, dict)
                and c.get("op") == "preview"
                and set(c) == {"op", "text"}
            ):
                return JSONResponse({"case": classify(c["text"])})
            reason = engine.run(c)
        except (ValueError, RecursionError, TimeoutError):
            reason = engine.run(error=Block("Input", "Invalid JSON or read timeout"))
        except Block as b:
            reason = engine.run(error=b)
        return JSONResponse({"error": reason}, 403 if reason else 200)

    app.mount(
        "/",
        StaticFiles(
            directory=Path(__file__).resolve().parents[1] / "frontend/dist", html=True
        ),
    )
    return app


if __name__ == "__main__":
    import argparse
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.parse_args()

    if "AGENTTRUST_MODEL" not in os.environ:
        os.environ["AGENTTRUST_MODEL"] = asyncio.run(detect())
    token = secrets.token_urlsafe(32)
    print(
        "Open http://127.0.0.1:8000 and enter the temporary operator code:",
        token,
        flush=True,
    )
    uvicorn.run(
        create(Engine("local.sqlite"), token),
        host="127.0.0.1",
        port=8000,
        access_log=False,
    )
