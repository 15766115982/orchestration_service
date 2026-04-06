from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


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
