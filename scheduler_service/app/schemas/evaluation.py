"""
Pydantic schemas for evaluation API requests and responses.

This module defines the data models for evaluation operations including
evaluation requests, responses, task status, and trigger operations.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class EvalTestCasePayload(BaseModel):
    """
    Payload containing source data for evaluation.

    This schema represents the actual content to be evaluated,
    including user input, model output, and optional context.

    Attributes:
        guid: Unique identifier of the source data
        user_input: The user's query or prompt
        output: The model's generated response
        trace: Optional execution trace (e.g., langchain trace)
        context: Optional retrieved context (RAG context)
        metadata: Optional additional metadata

    Note:
        The metadata field uses an alias to handle the underscore
        prefix in the ORM model (metadata_).
    """

    guid: str
    user_input: str
    output: str
    trace: dict | None = None
    context: dict | None = None
    metadata: dict | None = Field(default=None, alias="metadata_")


class EvalRequest(BaseModel):
    """
    Request schema for evaluation service.

    Contains all information needed to perform a single metric
    evaluation on a source data item.

    Attributes:
        task_id: Evaluation task identifier
        metric: Name of the metric to evaluate
        test_case: Source data payload for evaluation
    """

    task_id: str
    metric: str
    test_case: EvalTestCasePayload


class EvalResponse(BaseModel):
    """
    Response schema from evaluation service.

    Contains the result of a metric evaluation including score,
    reasoning, and execution metadata.

    Attributes:
        task_id: Associated task identifier
        metric: Metric that was evaluated
        score: Numerical score (typically 0.0 to 1.0)
        reason: Explanation of the score
        details: Additional structured details
        model_used: Identifier of the evaluation model
        eval_duration_ms: Execution time in milliseconds
    """

    task_id: str
    metric: str
    score: float
    reason: str
    details: dict | None = None
    model_used: str
    eval_duration_ms: int


class TaskStatusResponse(BaseModel):
    """
    Response schema for evaluation task status.

    Provides complete information about an evaluation task's
    current state and history.

    Attributes:
        task_id: Unique task identifier
        source_guid: Associated source data ID
        test_case_id: Associated test case ID
        metric: Metric being evaluated
        status: Current status (pending/processing/completed/failed)
        retry_count: Number of retry attempts
        error_message: Error details if failed
        created_at: Task creation timestamp
        completed_at: Completion timestamp (None if not completed)
    """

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
    """
    Request schema for manual evaluation trigger.

    Attributes:
        test_case_id: ID of the test case to evaluate
    """

    test_case_id: str


class TriggerEvaluationResponse(BaseModel):
    """
    Response schema for evaluation trigger.

    Confirms the evaluation was triggered and provides
    statistics about queued items.

    Attributes:
        message: Status message
        test_case_id: ID of the evaluated test case
        items_queued: Number of evaluation tasks created
    """

    message: str
    test_case_id: str
    items_queued: int
