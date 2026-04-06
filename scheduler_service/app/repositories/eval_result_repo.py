"""
Evaluation result repository for data access operations.

This module provides the EvalResultRepo class for managing evaluation result entities.
Evaluation results store the outcome of metric evaluations including scores,
explanations, and execution metadata.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.tables import EvalResult
from app.repositories.base import BaseRepository


class EvalResultRepo(BaseRepository[EvalResult]):
    """
    Repository for evaluation result database operations.

    This class manages evaluation results which represent the outcome
    of evaluating a single metric for a specific source data item.
    Results include the score, reasoning, execution details, and timing.

    Attributes:
        model: EvalResult ORM model class
        session: SQLAlchemy session for database operations

    Example:
        >>> with db.get_session() as session:
        ...     repo = EvalResultRepo(session)
        ...     result = repo.create(
        ...         task_id="uuid",
        ...         source_guid="uuid",
        ...         metric="accuracy",
        ...         score=0.95
        ...     )
    """

    # Specify the ORM model for this repository
    model = EvalResult

    def create(
        self,
        task_id: str,
        source_guid: str,
        metric: str,
        score: float,
        reason: str | None = None,
        details: dict | None = None,
        model_used: str | None = None,
        eval_duration_ms: int | None = None,
    ) -> EvalResult:
        """
        Create a new evaluation result.

        Stores the outcome of an evaluation task execution including
        the computed score, explanatory reasoning, and execution metadata.

        Args:
            task_id: ID of the associated evaluation task
            source_guid: GUID of the evaluated source data
            metric: Name of the metric that was evaluated
            score: Numerical score (typically 0.0 to 1.0)
            reason: Optional explanation of the score
            details: Optional additional details (structured data)
            model_used: Optional name/identifier of the evaluation model
            eval_duration_ms: Optional execution time in milliseconds

        Returns:
            Created EvalResult entity with generated ID and timestamp

        Example:
            >>> result = repo.create(
            ...     task_id="task-uuid",
            ...     source_guid="source-uuid",
            ...     metric="answer_relevance",
            ...     score=0.92,
            ...     reason="The answer directly addresses the question",
            ...     model_used="gpt-4",
            ...     eval_duration_ms=1250
            ... )
        """
        # Create result entity with all provided fields
        result = EvalResult(
            task_id=task_id,
            source_guid=source_guid,
            metric=metric,
            score=score,
            reason=reason,
            details=details,
            model_used=model_used,
            eval_duration_ms=eval_duration_ms,
        )
        # Persist to database
        self.session.add(result)
        self.session.commit()
        self.session.refresh(result)
        return result
