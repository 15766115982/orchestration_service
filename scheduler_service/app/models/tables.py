"""
SQLAlchemy ORM models for database tables.

This module defines the database schema using SQLAlchemy 2.0 declarative syntax
with Mapped and mapped_column. It includes four main entities:

- TestCase: Evaluation configuration and scheduling
- SourceData: Content to be evaluated (user input, model output)
- EvalTask: Individual metric evaluation tasks
- EvalResult: Evaluation outcomes and scores

Relationships:
    TestCase 1:N SourceData (one test case has many source data)
    TestCase 1:N EvalTask (one test case has many evaluation tasks)
    SourceData 1:N EvalTask (one source data has many metric evaluations)
    SourceData 1:N EvalResult (one source data has many evaluation results)
    EvalTask 1:1 EvalResult (one task produces one result)
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    Index,
    Integer,
    String,
    Text,
    ForeignKey,
    JSON,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for all ORM models."""
    pass


def generate_uuid() -> str:
    """
    Generate a unique UUID string for primary keys.

    Returns:
        String representation of a UUID4 value
    """
    return str(uuid.uuid4())


class TestCase(Base):
    """
    Evaluation test case configuration.

    A test case defines what to evaluate (project), how to evaluate it
    (metrics), and when to evaluate (interval). It serves as the
    container for source data and evaluation scheduling.

    Attributes:
        id: Unique identifier (UUID)
        project_name: Unique project identifier (human-readable)
        metrics: List of metric names to evaluate (JSON array)
        eval_interval_seconds: Time between evaluations
        last_eval_time: Timestamp of last evaluation (None if never)
        data_source_config: Optional configuration for data ingestion
        is_active: Whether this test case should be evaluated
        created_at: Record creation timestamp
        updated_at: Record last update timestamp

    Indexes:
        ix_test_cases_active_eval: Optimizes queries for due evaluations
    """

    __tablename__ = "test_cases"

    # Primary key with UUID generation
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid
    )

    # Unique project identifier
    project_name: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False
    )

    # Metrics to evaluate (stored as JSON array)
    metrics: Mapped[dict] = mapped_column(JSON, nullable=False)

    # Evaluation scheduling configuration
    eval_interval_seconds: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=86400  # Default: 24 hours
    )

    # Last evaluation timestamp (None if never evaluated)
    last_eval_time: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Optional data source configuration
    data_source_config: Mapped[dict | None] = mapped_column(
        JSON,
        nullable=True
    )

    # Activation status
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    # Timestamps with automatic management
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False
    )

    # Database indexes for query optimization
    __table_args__ = (
        Index("ix_test_cases_active_eval", "is_active", "last_eval_time"),
    )


class SourceData(Base):
    """
    Source data to be evaluated.

    Represents a single interaction or conversation to be evaluated,
    including the user's input, the model's output, and any context.

    Attributes:
        guid: Unique identifier (UUID)
        test_case_id: Foreign key to parent test case
        user_input: The user's query/prompt
        output: The model's generated response
        trace: Optional execution trace (e.g., langchain trace)
        context: Optional retrieved context (RAG context)
        metadata_: Additional metadata (mapped to 'metadata' column)
        is_evaluated: Whether evaluation is complete
        created_at: Record creation timestamp

    Indexes:
        ix_source_data_eval: Optimizes queries for unevaluated items
    """

    __tablename__ = "source_data"

    # Primary key
    guid: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid
    )

    # Foreign key to test case
    test_case_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("test_cases.id"),
        nullable=False
    )

    # Core content fields
    user_input: Mapped[str] = mapped_column(Text, nullable=False)
    output: Mapped[str] = mapped_column(Text, nullable=False)

    # Optional fields for additional context
    trace: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    context: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Metadata field (note: column name is 'metadata' to avoid keyword conflict)
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata",
        JSON,
        nullable=True
    )

    # Evaluation status tracking
    is_evaluated: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False
    )

    # Creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

    # Indexes for common queries
    __table_args__ = (
        Index(
            "ix_source_data_eval",
            "test_case_id",
            "is_evaluated",
            "created_at"
        ),
    )


class EvalTask(Base):
    """
    Evaluation task for tracking metric evaluation.

    Represents a single metric evaluation for a specific source data item.
    Tracks the task through its lifecycle: pending → processing → completed/failed.

    Attributes:
        task_id: Unique identifier (UUID)
        source_guid: Foreign key to source data being evaluated
        test_case_id: Foreign key to parent test case
        metric: Name of the metric to evaluate
        status: Current task status (pending/processing/completed/failed)
        retry_count: Number of retry attempts
        error_message: Error details if failed
        created_at: Task creation timestamp
        completed_at: Task completion timestamp

    Indexes:
        ix_eval_tasks_status: Optimizes status-based queries
        ix_eval_tasks_source_metric: Ensures unique metric per source
    """

    __tablename__ = "eval_tasks"

    # Primary key
    task_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid
    )

    # Foreign keys
    source_guid: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_data.guid"),
        nullable=False
    )
    test_case_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("test_cases.id"),
        nullable=False
    )

    # Task configuration
    metric: Mapped[str] = mapped_column(String(100), nullable=False)

    # Status tracking with default 'pending'
    status: Mapped[str] = mapped_column(
        String(50),
        default="pending",
        nullable=False
    )

    # Retry tracking
    retry_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        nullable=False
    )

    # Error tracking
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime,
        nullable=True
    )

    # Indexes for task management queries
    __table_args__ = (
        Index("ix_eval_tasks_status", "status", "created_at"),
        Index("ix_eval_tasks_source_metric", "source_guid", "metric"),
    )


class EvalResult(Base):
    """
    Evaluation result storing the outcome of metric evaluation.

    Contains the score, reasoning, and execution details for a completed
    evaluation task. One result corresponds to one completed EvalTask.

    Attributes:
        id: Unique identifier (UUID)
        task_id: Foreign key to the evaluation task
        source_guid: Foreign key to the evaluated source data
        metric: Name of the evaluated metric (denormalized)
        score: Numerical evaluation score (typically 0.0-1.0)
        reason: Explanatory text for the score
        details: Structured additional details (JSON)
        model_used: Identifier of the evaluation model/service
        eval_duration_ms: Execution time in milliseconds
        created_at: Result creation timestamp

    Indexes:
        ix_eval_results_source_metric: Optimizes result lookups by source
        ix_eval_results_created: Optimizes time-based queries
    """

    __tablename__ = "eval_results"

    # Primary key
    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=generate_uuid
    )

    # Foreign keys
    task_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("eval_tasks.task_id"),
        nullable=False
    )
    source_guid: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_data.guid"),
        nullable=False
    )

    # Evaluation details (metric denormalized for convenience)
    metric: Mapped[str] = mapped_column(String(100), nullable=False)

    # Score (typically 0.0 to 1.0, but can vary by metric)
    score: Mapped[float] = mapped_column(Float, nullable=False)

    # Explanatory reasoning
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Structured details
    details: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Execution metadata
    model_used: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )
    eval_duration_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    # Creation timestamp
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

    # Indexes for result queries
    __table_args__ = (
        Index("ix_eval_results_source_metric", "source_guid", "metric"),
        Index("ix_eval_results_created", "created_at"),
    )
