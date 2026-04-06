"""
Evaluation execution engine.

This module provides the Evaluator class which orchestrates the concurrent
execution of evaluation tasks. It manages the evaluation workflow from
task creation through result storage, including error handling and retry logic.
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy.orm import Session

from app.models.enums import TaskStatus
from app.models.tables import TestCase
from app.repositories.source_data_repo import SourceDataRepo
from app.repositories.eval_task_repo import EvalTaskRepo
from app.repositories.eval_result_repo import EvalResultRepo
from app.clients.eval_client import EvalClient
from app.schemas import EvalRequest, EvalTestCasePayload

# Module-level logger for evaluation operations
logger = logging.getLogger(__name__)


class Evaluator:
    """
    Evaluation execution engine.

    This class handles the concurrent execution of evaluation tasks using
    the eval client. It manages the full evaluation lifecycle:
    - Creating evaluation tasks for source data
    - Executing evaluations with concurrency control
    - Storing results and updating task status
    - Marking source data as evaluated when complete

    Attributes:
        session: SQLAlchemy session for data operations
        eval_client: HTTP client for evaluation service
        semaphore: Concurrency limiter for evaluation requests
        batch_size: Maximum number of source items per batch
        source_data_repo: Repository for source data operations
        eval_task_repo: Repository for task operations
        eval_result_repo: Repository for result operations

    Example:
        >>> async with httpx.AsyncClient() as http_client:
        ...     eval_client = EvalClient(http_client)
        ...     evaluator = Evaluator(session, eval_client, max_concurrent=10)
        ...     count = await evaluator.evaluate_test_case(test_case)
    """

    def __init__(
        self,
        session: Session,
        eval_client: EvalClient,
        max_concurrent: int = 10,
        batch_size: int = 100,
    ):
        """
        Initialize the evaluator.

        Args:
            session: SQLAlchemy database session
            eval_client: Client for evaluation service API
            max_concurrent: Maximum concurrent evaluation requests
            batch_size: Maximum source items to process in one batch
        """
        self.session = session
        self.eval_client = eval_client

        # Semaphore controls concurrent HTTP requests
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.batch_size = batch_size

        # Initialize repositories for data access
        self.source_data_repo = SourceDataRepo(session)
        self.eval_task_repo = EvalTaskRepo(session)
        self.eval_result_repo = EvalResultRepo(session)

    async def evaluate_test_case(self, test_case: TestCase) -> int:
        """
        Run evaluation for a single test case.

        Processes unevaluated source data for the test case, creating
        and executing evaluation tasks for each metric defined in the
        test case configuration.

        Args:
            test_case: The test case to evaluate

        Returns:
            Number of evaluation tasks created/executed

        Workflow:
            1. Fetch unevaluated source data (limited by batch_size)
            2. Create evaluation tasks for each (source, metric) pair
            3. Execute evaluations concurrently with semaphore control
            4. Store results and update task status
            5. Mark source data as evaluated when all metrics complete
        """
        # Fetch unevaluated source data for this test case
        source_items = self.source_data_repo.get_unevaluated(
            test_case_id=test_case.id, limit=self.batch_size
        )

        if not source_items:
            logger.info("No unevaluated data for test case %s", test_case.project_name)
            return 0

        logger.info(
            "Found %d unevaluated items for test case %s with metrics %s",
            len(source_items),
            test_case.project_name,
            test_case.metrics,
        )

        # Create eval tasks for each source item x metric combination
        eval_tasks = []
        for sd in source_items:
            for metric in test_case.metrics:
                task = self.eval_task_repo.create(
                    source_guid=sd.guid,
                    test_case_id=test_case.id,
                    metric=metric,
                )
                eval_tasks.append((task, sd))

        # Execute evaluations concurrently with semaphore-controlled concurrency
        async def run_single(eval_task, source_data):
            """
            Execute a single evaluation task with error handling.

            Args:
                eval_task: The evaluation task to execute
                source_data: The source data being evaluated
            """
            async with self.semaphore:
                try:
                    # Update task status to processing
                    self.eval_task_repo.update_status(eval_task.task_id, TaskStatus.PROCESSING)

                    # Build evaluation request
                    request = EvalRequest(
                        task_id=eval_task.task_id,
                        metric=eval_task.metric,
                        test_case=EvalTestCasePayload(
                            guid=source_data.guid,
                            user_input=source_data.user_input,
                            output=source_data.output,
                            trace=source_data.trace,
                            context=source_data.context,
                            metadata=source_data.metadata_,
                        ),
                    )

                    # Call evaluation service
                    response = await self.eval_client.evaluate(request)

                    # Store evaluation result
                    self.eval_result_repo.create(
                        task_id=eval_task.task_id,
                        source_guid=source_data.guid,
                        metric=eval_task.metric,
                        score=response.score,
                        reason=response.reason,
                        details=response.details,
                        model_used=response.model_used,
                        eval_duration_ms=response.eval_duration_ms,
                    )

                    # Mark task as completed
                    self.eval_task_repo.update_status(eval_task.task_id, TaskStatus.COMPLETED)

                except Exception as e:
                    # Log error and mark task as failed
                    logger.error(
                        "Evaluation failed for task %s: %s",
                        eval_task.task_id,
                        str(e),
                    )
                    self.eval_task_repo.update_status(
                        eval_task.task_id, "failed", error_message=str(e)
                    )

        # Run all evaluation tasks concurrently
        await asyncio.gather(
            *(run_single(task, sd) for task, sd in eval_tasks)
        )

        # Mark source data as evaluated if all metrics completed
        # Use batch query to avoid N+1 problem
        source_guids = [sd.guid for sd in source_items]
        completion_status = self.eval_task_repo.get_completion_status_batch(source_guids)

        # Collect guids that need to be marked as evaluated
        guids_to_mark = [
            guid for guid, is_completed in completion_status.items()
            if is_completed
        ]

        # Batch update for efficiency
        if guids_to_mark:
            self.source_data_repo.mark_evaluated_batch(guids_to_mark)

        return len(eval_tasks)
