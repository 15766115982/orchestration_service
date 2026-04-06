"""
Evaluation orchestration service layer.

This module provides business logic for managing the evaluation workflow,
including triggering evaluations, tracking task status, and coordinating
between test cases, source data, and evaluation tasks.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.tables import EvalTask
from app.repositories.test_case_repo import TestCaseRepo
from app.repositories.source_data_repo import SourceDataRepo
from app.repositories.eval_task_repo import EvalTaskRepo


class EvaluationService:
    """
    Service layer for evaluation orchestration business logic.

    This class manages the evaluation workflow, coordinating between:
    - Test cases (define what to evaluate and how often)
    - Source data (the actual content to be evaluated)
    - Evaluation tasks (individual metric evaluations)

    It provides high-level operations for triggering evaluations and
    querying task status without exposing implementation details.

    Attributes:
        test_case_repo: Repository for test case operations
        source_data_repo: Repository for source data operations
        eval_task_repo: Repository for evaluation task operations

    Example:
        >>> with db.get_session() as session:
        ...     service = EvaluationService(session)
        ...     count = service.trigger_evaluation(test_case_id)
    """

    def __init__(self, session: Session):
        """
        Initialize service with database session.

        Creates repository instances for data access. Each repository
        shares the same session for transactional consistency.

        Args:
            session: SQLAlchemy session for database operations
        """
        # Initialize repositories for coordinated data access
        self.test_case_repo = TestCaseRepo(session)
        self.source_data_repo = SourceDataRepo(session)
        self.eval_task_repo = EvalTaskRepo(session)

    def trigger_evaluation(self, test_case_id: str) -> int:
        """
        Trigger evaluation for a test case.

        Creates evaluation tasks for all unevaluated source data items
        for each metric defined in the test case. This is the entry point
        for manual evaluation triggers.

        Workflow:
            1. Validate test case exists
            2. Fetch unevaluated source data
            3. Create eval task for each (source, metric) combination
            4. Return count of tasks created

        Args:
            test_case_id: Unique identifier of the test case to evaluate

        Returns:
            Number of evaluation tasks created/queued

        Raises:
            ValueError: If test case not found

        Example:
            >>> count = service.trigger_evaluation("550e8400-e29b-41d4-a716-446655440000")
            >>> print(f"Created {count} evaluation tasks")
        """
        # Verify test case exists before proceeding
        test_case = self.test_case_repo.get_by_id(test_case_id)
        if test_case is None:
            raise ValueError(f"Test case '{test_case_id}' not found")

        # Get all unevaluated source data for this test case
        unevaluated = self.source_data_repo.get_unevaluated(test_case_id)

        # Create evaluation tasks for each source/metric combination
        task_count = 0
        for source in unevaluated:
            for metric in test_case.metrics:
                self.eval_task_repo.create(
                    source_guid=source.guid,
                    test_case_id=test_case_id,
                    metric=metric,
                )
                task_count += 1

        return task_count

    def get_task_status(self, task_id: str) -> EvalTask | None:
        """
        Get evaluation task status.

        Retrieves the current state of an evaluation task including:
        - Status (pending, processing, completed, failed)
        - Metric being evaluated
        - Associated source data
        - Retry count and error messages
        - Timestamps

        Args:
            task_id: Unique identifier (UUID) of the evaluation task

        Returns:
            EvalTask ORM model if found, None otherwise

        Example:
            >>> task = service.get_task_status("task-uuid")
            >>> if task:
            ...     print(f"Status: {task.status}, Metric: {task.metric}")
        """
        # Query repository for task by primary key
        return self.eval_task_repo.get_by_id(task_id)

    def process_evaluation_batch(
        self,
        test_case_id: str,
        batch_size: int = 100,
    ) -> int:
        """
        Process a batch of pending evaluations for a test case.

        Retrieves pending evaluation tasks and executes them in batches.
        This method is typically called by the scheduler cron job.

        Args:
            test_case_id: Test case to process
            batch_size: Maximum number of tasks to process

        Returns:
            Number of tasks processed

        Note:
            This is a placeholder for batch processing implementation.
            The actual evaluation execution is handled by Evaluator class
            in the scheduler module.
        """
        # Placeholder for batch processing logic
        # Actual implementation delegates to Evaluator in scheduler.evaluator
        pending = self.eval_task_repo.get_pending_tasks(test_case_id, batch_size)
        return len(pending)
