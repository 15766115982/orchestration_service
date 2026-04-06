"""
Pydantic schemas for test case API requests and responses.

This module defines the data models for test case operations including
creation, updates, and responses. These schemas provide validation,
serialization, and documentation for the API.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class TestCaseCreate(BaseModel):
    """
    Request schema for creating a new test case.

    Attributes:
        project_name: Unique project identifier (e.g., "chatbot-v2")
        metrics: List of evaluation metrics to apply (e.g., ["accuracy", "relevance"])
        eval_interval_seconds: Time between evaluations in seconds (default: 24 hours)
        data_source_config: Optional configuration for data ingestion

    Example:
        {
            "project_name": "my-chatbot",
            "metrics": ["answer_relevance", "groundedness"],
            "eval_interval_seconds": 3600
        }
    """

    project_name: str
    metrics: list[str]
    eval_interval_seconds: int = 86400
    data_source_config: dict | None = None


class TestCaseUpdate(BaseModel):
    """
    Request schema for updating an existing test case.

    All fields are optional - only provided fields will be updated.
    This supports partial updates (PATCH-style semantics).

    Attributes:
        project_name: New project name (optional)
        metrics: New metrics list (optional)
        eval_interval_seconds: New evaluation interval (optional)
        data_source_config: New data source configuration (optional)
        is_active: New active status (optional)
    """

    project_name: str | None = None
    metrics: list[str] | None = None
    eval_interval_seconds: int | None = None
    data_source_config: dict | None = None
    is_active: bool | None = None


class TestCaseResponse(BaseModel):
    """
    Response schema for test case data.

    Contains complete test case information including timestamps
    and current state. Used for GET responses.

    Attributes:
        id: Unique identifier (UUID)
        project_name: Project identifier
        metrics: List of configured metrics
        eval_interval_seconds: Evaluation interval in seconds
        last_eval_time: Timestamp of last evaluation (None if never)
        data_source_config: Data source configuration
        is_active: Whether test case is active
        created_at: Creation timestamp
        updated_at: Last update timestamp
    """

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
    """
    Response schema for successful test case creation.

    Contains minimal information about the created test case,
    suitable for POST response.

    Attributes:
        id: Generated unique identifier
        project_name: Project name as provided
        created_at: Creation timestamp
    """

    id: str
    project_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DuplicateProjectError(BaseModel):
    """
    Error response schema for duplicate project name.

    Returned when attempting to create or update to a project name
    that already exists.

    Attributes:
        error: Error type identifier
        message: Human-readable error description
        existing_id: ID of the existing test case with this name
    """

    error: str = "duplicate_project"
    message: str
    existing_id: str
