from pydantic import BaseModel

from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)
from scheduler_service.schemas.evaluation import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
    TaskStatusResponse,
    EvalTestCasePayload,
    EvalRequest,
    EvalResponse,
)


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
