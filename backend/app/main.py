"""FastAPI 入口。启动命令：uvicorn app.main:app --reload --port 8000"""
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  确保模型注册到 Base.metadata
from app.api.routes_auth import router as auth_router
from app.api.routes_chat import router as chat_router
from app.api.routes_desktop import router as desktop_router
from app.api.routes_hotels import router as hotels_router
from app.api.routes_messages import router as messages_router
from app.core.config import get_settings
from app.core.paths import bundle_dir
from app.db import session as db_session
from app.db.base import Base
from app.db.migrate import ensure_schema
from app.db.seed import seed_hotels


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 骨架阶段用 create_all 自动建表 + 幂等增量列迁移，确保已有库无损升级
    Base.metadata.create_all(bind=db_session.engine)
    ensure_schema(db_session.engine)
    seed_hotels()  # 表为空时导入示例酒店（幂等）
    yield


def create_app(mode_override: Optional[str] = None) -> FastAPI:
    settings = get_settings()
    effective_mode = mode_override or settings.app_mode

    application = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        lifespan=lifespan,
    )
    application.state.app_mode = effective_mode

    application.add_middleware(GZipMiddleware, minimum_size=1000)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(auth_router)
    application.include_router(chat_router)
    application.include_router(messages_router)
    application.include_router(hotels_router)

    if effective_mode == "desktop":
        application.include_router(desktop_router)
        desktop_static = bundle_dir() / "app" / "desktop_static"
        desktop_entry = desktop_static / "desktop.html"
        if desktop_entry.is_file():
            @application.get("/", include_in_schema=False)
            def serve_desktop_root():
                return FileResponse(desktop_entry)

            application.mount(
                "/",
                StaticFiles(directory=str(desktop_static), html=True),
                name="desktop-static",
            )

    return application


app = create_app()
