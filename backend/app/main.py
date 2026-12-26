"""FastAPI entrypoint: API + static Mini App + Telegram bot + keep-alive.

A single process serves everything the hosting expects:

* HTTP API and the built Mini App (this FastAPI app): ``GET /`` and every SPA
  route serve ``frontend/dist/index.html``, ``/assets/*`` serves static files.
* Liveness probes only: ``GET /health`` and ``GET /ping`` -> ``200 "Alive"``
  (``/healthz`` -> JSON). The SPA is never served from the probe routes.
* POST /webhook/coinso and the Coinso payment endpoints on the same port.
* aiogram long-polling in a background asyncio task.
* keep_alive(): self-ping to ``{APP_URL}/health`` every 240 s (never the SPA).

To avoid a second aiohttp server competing for ``$PORT`` when the bot runs
inside this process, the bot's aiohttp handlers are adapted onto FastAPI
routes (the bot module is imported with BOT_STANDALONE=false so it never
opens its own port when embedded).
"""

import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from aiohttp import ClientSession, ClientTimeout
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import engine, init_db
from .routers.api import router as api_router

logger = logging.getLogger(__name__)

static_dir = settings.static_dir
has_frontend = (static_dir / "index.html").is_file()

_bot_module: Any = None


def _load_bot_module():
    """Import bot/bot.py once and tell it that the backend owns the HTTP server."""
    global _bot_module
    if _bot_module is not None:
        return _bot_module
    project_root = str(Path(__file__).resolve().parent.parent.parent)
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    os.environ.setdefault("BOT_EMBEDDED", "1")
    os.environ.setdefault("BOT_STANDALONE", "false")
    from bot import bot as bot_module  # noqa: PLC0415

    _bot_module = bot_module
    return bot_module


class _RequestAdapter:
    """Minimal stand-in exposing the aiohttp request API used by bot handlers."""

    def __init__(self, request: Request, body: bytes) -> None:
        self._request = request
        self._body = body
        self.remote = request.client.host if request.client else None
        self.headers = request.headers
        self.query = request.query_params
        self.match_info: dict[str, str] = {}
        self.method = request.method
        self.path = request.url.path

    async def read(self) -> bytes:
        return self._body

    async def json(self):
        import json as json_module  # noqa: PLC0415

        return json_module.loads(self._body.decode("utf-8"))


def _aio_response(result: Any) -> Response:
    body = getattr(result, "body", None) or b""
    status = int(getattr(result, "status", 200))
    headers = dict(getattr(result, "headers", {}) or {})
    return Response(content=body, status_code=status, headers=headers)


async def _dispatch(handler_name: str, request: Request) -> Response:
    bot_module = _load_bot_module()
    body = await request.body()
    handler = getattr(bot_module, handler_name)
    result = await handler(_RequestAdapter(request, body))
    return _aio_response(result)


async def _keepalive_target_loop() -> None:
    """Ping our own /health so free hosting never spins the service down."""
    bot_module = _load_bot_module()
    target = bot_module._keep_alive_target()  # always {APP_URL}/health
    if not target:
        logger.info("keep_alive disabled: APP_URL / RENDER_EXTERNAL_URL is not set")
        return
    interval = bot_module.KEEP_ALIVE_INTERVAL
    timeout = ClientTimeout(total=15)
    async with ClientSession(timeout=timeout) as session:
        while True:
            try:
                async with session.get(target) as response:
                    logger.debug("keep_alive %s -> %s", target, response.status)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.debug("keep_alive failed: %s", exc)
            await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()

    polling_task: asyncio.Task | None = None
    keepalive_task: asyncio.Task | None = None
    telegram_bot = None

    if settings.bot_token:
        bot_module = _load_bot_module()
        telegram_bot = bot_module.bot
        # Keep the bot and the web backend in sync: if a different BOT_TOKEN is
        # configured in the root .env, the embedded bot uses the same token so
        # initData validation in backend/app/auth.py matches.
        # (bot_module reads the same root .env file, so values are identical.)
        telegram_dp = bot_module.dp
        # Create payment/balance tables before accepting webhooks.
        await asyncio.to_thread(bot_module.init_payment_db)

        try:
            await telegram_bot.delete_webhook(drop_pending_updates=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Не удалось удалить webhook бота: %s", exc)

        try:
            await bot_module._setup_bot_commands()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Не удалось установить команды бота: %s", exc)

        async def run_polling() -> None:
            try:
                await telegram_dp.start_polling(
                    telegram_bot,
                    handle_signals=False,
                    close_bot_session=False,
                )
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001
                logger.warning("Polling бота остановлен: %s", exc)

        polling_task = asyncio.create_task(run_polling())
        keepalive_task = asyncio.create_task(_keepalive_target_loop(), name="keep-alive")

    try:
        yield
    finally:
        for task in (polling_task, keepalive_task):
            if task is None:
                continue
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
        if telegram_bot is not None:
            await telegram_bot.session.close()
        await engine.dispose()


app = FastAPI(title=settings.app_title, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix="/api")


# ---------------------------------------------------------------------------
# Liveness probes. "Alive" is returned ONLY on /health and /ping
# (/healthz is a JSON variant with Coinso readiness). "/" is the Mini App.
# ---------------------------------------------------------------------------
@app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
async def health_probe() -> Response:
    return Response(content=b"Alive", status_code=200, media_type="text/plain")


@app.api_route("/ping", methods=["GET", "HEAD"], include_in_schema=False)
async def ping_probe() -> Response:
    return Response(content=b"Alive", status_code=200, media_type="text/plain")


@app.api_route("/healthz", methods=["GET"], include_in_schema=False)
async def healthz() -> Any:
    from fastapi.responses import JSONResponse  # noqa: PLC0415

    configured = False
    if settings.bot_token:
        try:
            bot_module = _load_bot_module()
            configured = not bot_module.coinso_setup_missing()
        except Exception:  # noqa: BLE001
            configured = False
    return JSONResponse({"status": "ok", "alive": True, "coinso_configured": configured})


# ---------------------------------------------------------------------------
# Coinso payment API + webhook. Registered BEFORE the SPA catch-all and with
# exact paths, so GET /{full_path:path} can never shadow them.
# ---------------------------------------------------------------------------


@app.api_route("/webhook/coinso", methods=["POST"], include_in_schema=False)
async def coinso_webhook(request: Request) -> Response:
    return await _dispatch("_handle_coinso_webhook", request)


@app.api_route("/api/webhook/coinso", methods=["POST"], include_in_schema=False)
async def coinso_webhook_alias(request: Request) -> Response:
    return await _dispatch("_handle_coinso_webhook", request)


@app.api_route("/api/payment/coinso/create", methods=["POST"], include_in_schema=False)
async def coinso_create(request: Request) -> Response:
    return await _dispatch("_handle_coinso_create", request)


@app.api_route("/api/payment/coinso/status", methods=["GET"], include_in_schema=False)
async def coinso_status(request: Request) -> Response:
    return await _dispatch("_handle_coinso_status", request)


@app.api_route("/api/coinso/webhook", methods=["POST"], include_in_schema=False)
async def coinso_webhook_v2(request: Request) -> Response:
    """Alias kept for Coinso dashboards configured with /api/coinso/webhook."""
    return await _dispatch("_handle_coinso_webhook", request)


if has_frontend and (static_dir / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")


@app.api_route(
    "/{full_path:path}",
    methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    include_in_schema=False,
)
async def serve_frontend(full_path: str, request: Request) -> FileResponse:
    if full_path == "api" or full_path.startswith("api/") or full_path == "webhook" or full_path.startswith("webhook/"):
        # Unmatched API/webhook path (any method): JSON 404, never the SPA / 405.
        raise HTTPException(status_code=404, detail="Not found")
    if request.method not in {"GET", "HEAD"}:
        raise HTTPException(status_code=404, detail="Not found")
    if not has_frontend:
        raise HTTPException(status_code=404, detail="Frontend не собран. Выполните npm run build")
    target = (static_dir / full_path).resolve()
    try:
        target.relative_to(static_dir)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Not found") from exc

    if not target.is_file():
        # Unknown assets must return a real 404.
        last_segment = full_path.rsplit("/", 1)[-1]
        if "." in last_segment and not last_segment.endswith(".html"):
            raise HTTPException(status_code=404, detail="Not found")
        target = static_dir / "index.html"
    # Telegram Desktop can reuse the HTML pointing to a previous Vite bundle.
    # Always fetch the entry point; hashed JS and CSS keep their own cache policy.
    headers = {"Cache-Control": "no-store"} if target.suffix.lower() == ".html" else None
    return FileResponse(target, headers=headers)
