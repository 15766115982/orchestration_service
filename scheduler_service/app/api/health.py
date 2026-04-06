"""Health check endpoints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Request, status
from pydantic import BaseModel

from app.database import Database

router = APIRouter(prefix="/health", tags=["health"])


class HealthResponse(BaseModel):
    """Health check response model."""

    status: str
    timestamp: str
    version: str = "0.1.0"
    components: dict[str, Any]


class HealthErrorResponse(BaseModel):
    """Health check error response model."""

    status: str
    timestamp: str
    version: str = "0.1.0"
    components: dict[str, Any]
    error: str


def check_database(db: Database) -> dict[str, Any]:
    """Check database connectivity.

    Returns:
        Component status dict with 'status' key ('ok' or 'error')
    """
    try:
        # Try to get a session and execute a simple query
        with db.session_scope() as session:
            from sqlalchemy import text

            result = session.execute(text("SELECT 1"))
            result.scalar_one()
            return {"status": "ok", "type": "mysql"}
    except Exception as e:
        return {"status": "error", "type": "mysql", "error": str(e)}


@router.get(
    "",
    response_model=HealthResponse,
    responses={
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthErrorResponse},
    },
)
async def health_check(request: Request) -> dict[str, Any]:
    """Health check endpoint.

    Returns the overall health status of the service and its components.

    Components checked:
    - database: MySQL connectivity

    Returns:
        Health status response
    """
    db: Database = request.app.state.db

    # Check components
    components = {
        "database": check_database(db),
    }

    # Determine overall status
    all_ok = all(c.get("status") == "ok" for c in components.values())
    status_str = "healthy" if all_ok else "unhealthy"

    response = {
        "status": status_str,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "0.1.0",
        "components": components,
    }

    if not all_ok:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=response,
        )

    return response


@router.get("/ready")
async def readiness_check(request: Request) -> dict[str, str]:
    """Readiness probe for Kubernetes.

    Checks if the service is ready to accept traffic.
    """
    return {"status": "ready"}


@router.get("/live")
async def liveness_check(request: Request) -> dict[str, str]:
    """Liveness probe for Kubernetes.

    Checks if the service is running and should not be restarted.
    """
    return {"status": "alive"}
