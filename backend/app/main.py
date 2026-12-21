import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import init_db
from .routers.api import router as api_router

logger = logging.getLogger(__name__)

static_dir = settings.static_dir
has_frontend = (static_dir / "index.html").is_file()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()

    polling_task: asyncio.Task | None = None
    telegram_bot = None

    if settings.bot_token:
        project_root = str(Path(__file__).resolve().parent.parent.parent)
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        from bot.bot import bot as telegram_bot, dp as telegram_dp

        try:
            await telegram_bot.delete_webhook(drop_pending_updates=True)
        except Exception as exc:
            logger.warning("Не удалось удалить webhook бота: %s", exc)

        async def run_polling() -> None:
            try:
                await telegram_dp.start_polling(
                    telegram_bot,
                    handle_signals=False,
                    close_bot_session=False,
                )
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Polling бота остановлен: %s", exc)

        polling_task = asyncio.create_task(run_polling())

    try:
        yield
    finally:
        if polling_task is not None:
            polling_task.cancel()
            try:
                await polling_task
            except asyncio.CancelledError:
                pass
        if telegram_bot is not None:
            await telegram_bot.session.close()


app = FastAPI(title=settings.app_title, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(api_router, prefix="/api")

if has_frontend and (static_dir / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")


@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str) -> FileResponse:
    if not has_frontend:
        raise HTTPException(status_code=404, detail="Frontend не собран. Выполните npm run build")
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found")

    target = (static_dir / full_path).resolve()
    try:
        target.relative_to(static_dir)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Not found") from exc

    if target.is_file():
        return FileResponse(target)
    return FileResponse(static_dir / "index.html")
