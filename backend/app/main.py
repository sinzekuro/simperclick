from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import init_db
from .routers.api import router as api_router

static_dir = settings.static_dir
has_frontend = (static_dir / "index.html").is_file()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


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
