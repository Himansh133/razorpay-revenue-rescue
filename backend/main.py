"""Uvicorn entry point. On Render, bind before importing the analytics stack."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from starlette.applications import Starlette
from starlette.responses import JSONResponse
from starlette.routing import Mount

logger = logging.getLogger("uvicorn.error")


def load_application():
    logger.info("Loading Revenue Rescue dependencies")
    from backend.application import app, initialize
    initialize()
    return app


def render_app(loader):
    @asynccontextmanager
    async def lifespan(server):
        server.state.ready_app = None

        async def prepare():
            try:
                server.state.ready_app = await asyncio.to_thread(loader)
                logger.info("Revenue Rescue ready")
            except Exception:
                logger.exception("Revenue Rescue initialization failed")

        task = asyncio.create_task(prepare())
        try:
            yield
        finally:
            await task

    async def dispatch(scope, receive, send):
        target = server.state.ready_app
        if target is None:
            target = JSONResponse({"status": "unavailable"}, status_code=503,
                                  headers={"Retry-After": "5", "Cache-Control": "no-store"})
        await target(scope, receive, send)

    server = Starlette(routes=[Mount("/", app=dispatch)], lifespan=lifespan)
    return server


if os.getenv("RENDER_SERVICE_ID"):
    app = render_app(load_application)
else:
    from backend.application import app
