from fastapi import FastAPI

from app.api.routes.health import router as health_router
from app.core.config import settings
from app.db.session import create_db_and_tables


def create_application() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        version="0.1.0",
    )
    app.include_router(health_router)

    @app.on_event("startup")
    def on_startup() -> None:
        create_db_and_tables()

    return app


app = create_application()

