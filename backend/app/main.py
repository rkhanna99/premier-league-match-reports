from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from app.api.routes.admin import router as admin_router
from app.api.routes.debug import router as debug_router
from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.core.config import settings
from app.db.session import create_db_and_tables


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    create_db_and_tables()
    yield


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.include_router(admin_router)
    app.include_router(debug_router)
    app.include_router(health_router)

    return app


app = create_application()
