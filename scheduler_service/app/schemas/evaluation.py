from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class EvalTestCasePayload(BaseModel):
    """Payload for evaluation request containing source data."""
    guid: str
    user_input: str
    output: str
    trace: dict | None = None
    context: dict | None = None
    metadata: dict | None = Field(default=None, alias="metadata_")


class EvalRequest(BaseModel):
    task_id: str
    metric: str
    test_case: EvalTestCasePayload


class EvalResponse(BaseModel):
    task_id: str
    metric: str
    score: float
    reason: str
    details: dict | None = None
    model_used: str
    eval_duration_ms: int


class TaskStatusResponse(BaseModel):
    task_id: str
    source_guid: str
    test_case_id: str
    metric: str
    status: str
    retry_count: int
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class TriggerEvaluationRequest(BaseModel):
    test_case_id: str


class TriggerEvaluationResponse(BaseModel):
    message: str
    test_case_id: str
    items_queued: int
