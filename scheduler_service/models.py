from datetime import datetime

from pydantic import BaseModel, Field


# --- Test Case Schemas ---

class TestCaseCreate(BaseModel):
    project_name: str
    metrics: list[str]
    eval_interval_seconds: int = 86400
    data_source_config: dict | None = None


class TestCaseUpdate(BaseModel):
    project_name: str | None = None
    metrics: list[str] | None = None
    eval_interval_seconds: int | None = None
    data_source_config: dict | None = None
    is_active: bool | None = None


class TestCaseResponse(BaseModel):
    id: str
    project_name: str
    metrics: list[str]
    eval_interval_seconds: int
    last_eval_time: datetime | None = None
    data_source_config: dict | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TestCaseCreatedResponse(BaseModel):
    id: str
    project_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DuplicateProjectError(BaseModel):
    error: str = "duplicate_project"
    message: str
    existing_id: str


# --- Evaluation Trigger ---

class TriggerEvaluationRequest(BaseModel):
    test_case_id: str


class TriggerEvaluationResponse(BaseModel):
    message: str
    test_case_id: str
    items_queued: int


# --- Task Status ---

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


# --- Evaluation Service Communication ---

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


# --- Pagination ---

class PaginatedResponse(BaseModel):
    items: list[TestCaseResponse]
    page: int
    page_size: int
    total: int
