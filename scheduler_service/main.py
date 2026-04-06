"""
Scheduler Service - Main application entry point.

This module initializes and runs the FastAPI application for the LLM evaluation
scheduling service. It handles:
- Application configuration and logging setup
- Database initialization and connection management
- Background scheduler setup for periodic evaluation scans
- API router registration
- Application lifecycle management (startup/shutdown)
"""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.utils.config import AppConfig, load_config
from app.database import Database


def setup_logging() -> None:
    """
    Setup application logging with text format.

    Configures the root logger to output structured log messages
    to stdout with timestamp, level, logger name, and message.

    Log Format:
        TIMESTAMP LEVEL NAME MESSAGE

    Example:
        2024-01-15 10:30:45 INFO scheduler.cron Starting scheduled scan...
    """
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
        stream=sys.stdout,
    )


def create_app(config: AppConfig | None = None) -> FastAPI:
    """
    Create and configure the FastAPI application.

    This factory function creates a fully configured FastAPI application
    including database setup, scheduler initialization, and API route
    registration.

    Args:
        config: Application configuration. If None, loads from environment
               variables and config file.

    Returns:
        Configured FastAPI application instance

    Application Lifecycle:
        Startup:
            1. Initialize database connection and create tables
            2. Setup background scheduler for periodic scans
            3. Register API routes

        Shutdown:
            1. Stop scheduler gracefully
            2. Close database connections
    """
    # Load configuration if not provided
    if config is None:
        config = load_config()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """
        Application lifespan manager (startup/shutdown).

        Handles resource initialization on startup and cleanup on shutdown.
        Uses FastAPI's lifespan context manager for proper async handling.

        Startup:
            - Initialize database and create tables
            - Setup and start background scheduler

        Shutdown:
            - Stop scheduler (wait=False for immediate)
            - Close database connections
        """
        # ===== Startup =====
        # Initialize database connection
        db = Database(config)
        db.create_tables()
        app.state.db = db
        app.state.config = config

        # Start periodic scheduler for evaluation scans
        from app.scheduler.cron import setup_scheduler

        scheduler = setup_scheduler(db, config)
        scheduler.start()
        app.state.scheduler = scheduler

        yield  # Application runs here

        # ===== Shutdown =====
        # Stop scheduler without waiting for jobs to complete
        scheduler.shutdown(wait=False)
        # Close database connection pool
        db.close()

    # Create FastAPI application instance
    app = FastAPI(
        title="Scheduler Service",
        description="LLM evaluation scheduling and orchestration service",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Register API routes
    from app.api.health import router as health_router
    from app.api.test_cases import router as tc_router
    from app.api.triggers import router as triggers_router
    from app.api.tasks import router as tasks_router

    # Include core API routers
    app.include_router(health_router)      # Health check endpoints
    app.include_router(tc_router)          # Test case management
    app.include_router(triggers_router)    # Evaluation triggers
    app.include_router(tasks_router)       # Task status queries

    # Conditionally register mock evaluation routes
    if config.mock_eval.enabled:
        from app.api.mock_eval import router as mock_router

        app.include_router(mock_router)    # Mock evaluation endpoints

    return app


# Entry point for running the application directly
if __name__ == "__main__":
    import uvicorn

    # Setup logging before application start
    setup_logging()

    # Load configuration
    cfg = load_config()

    # Create application instance
    app = create_app(cfg)

    # Start Uvicorn server
    # Use --reload flag during development for auto-reload on code changes
    uvicorn.run(app, host=cfg.service.host, port=cfg.service.port)
