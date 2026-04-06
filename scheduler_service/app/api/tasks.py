"""
Evaluation task management API endpoints.

This module provides endpoints for querying the status of evaluation tasks,
allowing clients to track the progress and results of individual evaluations.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, HTTPException

from app.repositories.eval_task_repo import EvalTaskRepo
from app.schemas import TaskStatusResponse

# Create API router with prefix and tags for automatic documentation
router = APIRouter(prefix="/api/v1", tags=["tasks"])


@router.get(
    "/tasks/{task_id}/status",
    response_model=TaskStatusResponse,
    summary="Get task status",
    description=("Retrieve the current status of an evaluation task by its ID. "
                 "The status indicates whether the task is pending, processing, completed, or failed."),
)
def get_task_status(
    task_id: str,
    request: Request,
) -> TaskStatusResponse:
    """
    Retrieve the status of an evaluation task.

    Evaluation tasks track the processing of a single metric evaluation
    for a specific source data item. The task lifecycle is:
    pending → processing → completed/failed

    Args:
        task_id: Unique identifier (UUID) of the evaluation task
        request: FastAPI request object for accessing app state (database)

    Returns:
        TaskStatusResponse: Complete task information including status,
                           metric name, retry count, and timestamps

    Raises:
        HTTPException: 404 Not Found if task doesn't exist
    """
    # Access database from application state
    db = request.app.state.db

    # Use database session for query execution
    with db.get_session() as session:
        # Query task repository for the specific task
        repo = EvalTaskRepo(session)
        task = repo.get_by_id(task_id)

        if task is None:
            # Return 404 if task not found
            raise HTTPException(
                status_code=404,
                detail=f"Task '{task_id}' not found"
            )

        # Convert ORM model to response schema
        # model_validate handles the mapping from SQLAlchemy model to Pydantic schema
        return TaskStatusResponse.model_validate(task)
