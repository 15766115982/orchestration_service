from datetime import datetime
from pydantic import BaseModel, Field

from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)


# --- Evaluation Trigger (will be moved in Task 4) ---

class TriggerEvaluationRequest(BaseModel):
    test_case_id: str


class TriggerEvaluationResponse(BaseModel):
    message: str
    test_case_id: str
    items_queued: int


# --- Task Status (will be moved in Task 4) ---

class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    metric: str
    source_guid: str
    retry_count: int
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


# --- Evaluation Service Communication (will be moved in Task 4) ---

class EvalTestCasePayload(BaseModel):
    guid: str
    user_input: str
    output: str
    trace: dict | None = None
    context: dict | None = None
    metadata: dict | None = None


class EvalRequest(BaseModel):
    task_id: str
    metric: str
    test_case: EvalTestCasePayload
    model_config_payload: dict | None = Field(None, alias="model_config")


class EvalResponse(BaseModel):
    task_id: str
    metric: str
    score: float
    reason: str | None = None
    details: dict | None = None
    model_used: str | None = None
    eval_duration_ms: int | None = None


# --- Pagination (will be moved in Task 5) ---

class PaginatedResponse(BaseModel):
    items: list[TestCaseResponse]
    page: int
    page_size: int
    total: int


__all__ = [
    # Test case schemas
    "TestCaseCreate",
    "TestCaseUpdate",
    "TestCaseResponse",
    "TestCaseCreatedResponse",
    "DuplicateProjectError",
    # Evaluation trigger
    "TriggerEvaluationRequest",
    "TriggerEvaluationResponse",
    # Task status
    "TaskStatusResponse",
    # Evaluation service communication
    "EvalTestCasePayload",
    "EvalRequest",
    "EvalResponse",
    # Pagination
    "PaginatedResponse",
]
