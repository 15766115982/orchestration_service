from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.utils.config import AppConfig, load_config
from app.database import Database


def setup_logging():
    """Setup application logging with text format."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stdout,
    )


def create_app(config: AppConfig | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    if config is None:
        config = load_config()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Startup
        db = Database(config)
        db.create_tables()
        app.state.db = db
        app.state.config = config

        # Start periodic scheduler
        from app.scheduler.cron import setup_scheduler
        scheduler = setup_scheduler(db, config)
        scheduler.start()
        app.state.scheduler = scheduler

        yield

        # Shutdown
        scheduler.shutdown(wait=False)
        db.close()

    app = FastAPI(
        title="Scheduler Service",
        description="LLM evaluation scheduling and orchestration service",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Register routes
    from app.api.health import router as health_router
    from app.api.test_cases import router as tc_router
    from app.api.triggers import router as triggers_router
    from app.api.tasks import router as tasks_router
    app.include_router(health_router)
    app.include_router(tc_router)
    app.include_router(triggers_router)
    app.include_router(tasks_router)

    if config.mock_eval.enabled:
        from app.api.mock_eval import router as mock_router
        app.include_router(mock_router)

    return app


if __name__ == "__main__":
    import uvicorn
    setup_logging()
    cfg = load_config()
    app = create_app(cfg)
    uvicorn.run(app, host=cfg.service.host, port=cfg.service.port)
