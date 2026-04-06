"""Enumeration classes for the application."""

from __future__ import annotations

from enum import Enum


class TaskStatus(str, Enum):
    """Evaluation task status."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class EvalMetric(str, Enum):
    """Supported evaluation metrics."""

    ANSWER_RELEVANCE = "answer_relevance"
    GROUNDEDNESS = "groundedness"
    CONTEXT_RELEVANCE = "context_relevance"
