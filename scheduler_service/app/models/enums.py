"""
Enumeration classes for the application.

This module defines Enum classes used throughout the application for
type-safe status values and constants. Using enums ensures consistency
and enables IDE autocompletion for valid values.
"""

from __future__ import annotations

from enum import Enum


class TaskStatus(str, Enum):
    """
    Evaluation task lifecycle status values.

    These statuses represent the state machine of an evaluation task:
    pending → processing → completed/failed

    Values:
        PENDING: Task created but not yet started
        PROCESSING: Task currently being executed
        COMPLETED: Task finished successfully with results
        FAILED: Task failed with error

    Example:
        >>> task.status = TaskStatus.PROCESSING
        >>> if task.status == TaskStatus.COMPLETED:
        ...     print("Evaluation complete")
    """

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class EvalMetric(str, Enum):
    """
    Supported evaluation metrics.

    These are the built-in metrics available for evaluation.
    Additional metrics can be defined but may require custom evaluators.

    Values:
        ANSWER_RELEVANCE: Measures how relevant the answer is to the question
        GROUNDEDNESS: Measures if answer is grounded in provided context
        CONTEXT_RELEVANCE: Measures relevance of retrieved context

    Example:
        >>> metrics = [EvalMetric.ANSWER_RELEVANCE, EvalMetric.GROUNDEDNESS]
        >>> for metric in metrics:
        ...     print(metric.value)
    """

    ANSWER_RELEVANCE = "answer_relevance"
    GROUNDEDNESS = "groundedness"
    CONTEXT_RELEVANCE = "context_relevance"
