"""
Evaluation task repository for data access operations.

This module provides the EvalTaskRepo class for managing evaluation task entities.
Evaluation tasks track the status of individual metric evaluations for source data,
maintaining state through the lifecycle: pending → processing → completed/failed.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import TaskStatus
from app.models.tables import EvalTask
from app.repositories.base import BaseRepository


class EvalTaskRepo(BaseRepository[EvalTask]):
    """
    Repository for evaluation task database operations.

    This class manages evaluation tasks which represent the evaluation
    of a single metric for a specific source data item. It provides
    methods for task creation, status updates, and completion tracking.

    Attributes:
        model: EvalTask ORM model class
        session: SQLAlchemy session for database operations

    Example:
        >>> with db.get_session() as session:
        ...     repo = EvalTaskRepo(session)
        ...     task = repo.create(
        ...         source_guid="uuid",
        ...         test_case_id="uuid",
        ...         metric="accuracy"
        ...     )
    """

    # Specify the ORM model for this repository
    model = EvalTask

    def create(self, source_guid: str, test_case_id: str, metric: str) -> EvalTask:
        """
        Create a new evaluation task.

        Creates a pending evaluation task for the specified source data
        and metric. The task will be picked up by the evaluator for processing.

        Args:
            source_guid: GUID of the source data to evaluate
            test_case_id: ID of the associated test case
            metric: Name of the metric to evaluate (e.g., "accuracy")

        Returns:
            Created EvalTask entity with generated task_id
        """
        # Create task with default pending status
        task = EvalTask(
            source_guid=source_guid,
            test_case_id=test_case_id,
            metric=metric,
        )
        self.session.add(task)
        self.session.commit()
        self.session.refresh(task)
        return task

    def get_by_id(self, task_id: str) -> EvalTask | None:
        """
        Get evaluation task by ID.

        Args:
            task_id: Unique identifier (UUID) of the task

        Returns:
            EvalTask entity if found, None otherwise
        """
        result = self.session.execute(
            select(EvalTask).where(EvalTask.task_id == task_id)
        )
        return result.scalar_one_or_none()

    def update_status(
        self,
        task_id: str,
        status: TaskStatus | str,
        error_message: str | None = None,
    ) -> None:
        """
        Update task status and related fields.

        Updates the task status and automatically manages related fields:
        - Sets completed_at timestamp for completed/failed statuses
        - Increments retry_count on failure
        - Stores error messages for failed tasks

        Args:
            task_id: ID of the task to update
            status: New status (TaskStatus enum or string)
            error_message: Optional error message for failed tasks
        """
        # Retrieve task
        task = self.get_by_id(task_id)
        if task is None:
            return

        # Normalize status to string value
        task.status = status.value if isinstance(status, TaskStatus) else status
        status_str = status.value if isinstance(status, TaskStatus) else status

        # Set completion timestamp for terminal states
        if status_str in (TaskStatus.COMPLETED.value, TaskStatus.FAILED.value):
            task.completed_at = datetime.now(timezone.utc)

        # Store error message if provided
        if error_message:
            task.error_message = error_message

        # Increment retry count on failure
        if status_str == TaskStatus.FAILED.value:
            task.retry_count += 1

        self.session.commit()

    def all_metrics_completed(self, source_guid: str) -> bool:
        """
        Check if all evaluation tasks for a source are completed.

        Used to determine if source data can be marked as fully evaluated.

        Args:
            source_guid: GUID of the source data to check

        Returns:
            True if all tasks for this source are completed, False otherwise
        """
        result = self.session.execute(
            select(EvalTask).where(EvalTask.source_guid == source_guid)
        )
        tasks = list(result.scalars().all())

        # No tasks means not completed
        if not tasks:
            return False

        # Check all tasks are in completed state
        return all(t.status == TaskStatus.COMPLETED.value for t in tasks)

    def get_completion_status_batch(
        self, source_guids: list[str]
    ) -> dict[str, bool]:
        """
        Get completion status for multiple sources in a single query.

        Efficiently checks completion status for multiple source GUIDs,
        useful for batch processing of evaluation results.

        Args:
            source_guids: List of source GUIDs to check

        Returns:
            Dictionary mapping source_guid to completion status (True/False)

        Example:
            >>> guids = ["guid1", "guid2"]
            >>> status = repo.get_completion_status_batch(guids)
            >>> print(status)  # {"guid1": True, "guid2": False}
        """
        if not source_guids:
            return {}

        # Fetch all tasks for the provided GUIDs
        result = self.session.execute(
            select(EvalTask).where(EvalTask.source_guid.in_(source_guids))
        )
        tasks = list(result.scalars().all())

        # Group tasks by source_guid
        tasks_by_guid: dict[str, list[EvalTask]] = {}
        for task in tasks:
            if task.source_guid not in tasks_by_guid:
                tasks_by_guid[task.source_guid] = []
            tasks_by_guid[task.source_guid].append(task)

        # Determine completion status for each guid
        status = {}
        for guid in source_guids:
            tasks_for_guid = tasks_by_guid.get(guid, [])
            if not tasks_for_guid:
                # No tasks means not complete
                status[guid] = False
            else:
                status[guid] = all(
                    t.status == TaskStatus.COMPLETED.value for t in tasks_for_guid
                )

        return status

    def get_tasks_for_source(self, source_guid: str) -> list[EvalTask]:
        """
        Get all evaluation tasks for a source data entry.

        Args:
            source_guid: GUID of the source data

        Returns:
            List of all EvalTask entities for this source
        """
        result = self.session.execute(
            select(EvalTask).where(EvalTask.source_guid == source_guid)
        )
        return list(result.scalars().all())
