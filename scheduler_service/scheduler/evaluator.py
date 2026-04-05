import asyncio
import logging

from sqlalchemy.orm import Session

from scheduler_service.models.tables import TestCase
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.repositories.eval_result_repo import EvalResultRepo
from scheduler_service.clients.eval_client import EvalClient
from scheduler_service.schemas import EvalRequest, EvalTestCasePayload

logger = logging.getLogger(__name__)


class Evaluator:
    """Evaluation execution engine.

    Handles concurrent execution of evaluation tasks using the eval client.
    Uses repository layer for data access.
    """

    def __init__(
        self,
        session: Session,
        eval_client: EvalClient,
        max_concurrent: int = 10,
        batch_size: int = 100,
    ):
        self.session = session
        self.eval_client = eval_client
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self.batch_size = batch_size

        # Initialize repositories
        self.source_data_repo = SourceDataRepo(session)
        self.eval_task_repo = EvalTaskRepo(session)
        self.eval_result_repo = EvalResultRepo(session)

    async def evaluate_test_case(self, test_case: TestCase) -> int:
        """Run evaluation for a single test case. Returns number of tasks created."""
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

        # Create eval tasks for each source item x metric
        eval_tasks = []
        for sd in source_items:
            for metric in test_case.metrics:
                task = self.eval_task_repo.create(
                    source_guid=sd.guid,
                    test_case_id=test_case.id,
                    metric=metric,
                )
                eval_tasks.append((task, sd))

        # Execute evaluations concurrently with semaphore
        async def run_single(eval_task, source_data):
            async with self.semaphore:
                try:
                    self.eval_task_repo.update_status(eval_task.task_id, "processing")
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
                    response = await self.eval_client.evaluate(request)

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
                    self.eval_task_repo.update_status(eval_task.task_id, "completed")

                except Exception as e:
                    logger.error(
                        "Evaluation failed for task %s: %s",
                        eval_task.task_id,
                        str(e),
                    )
                    self.eval_task_repo.update_status(
                        eval_task.task_id, "failed", error_message=str(e)
                    )

        # Run all tasks concurrently
        await asyncio.gather(
            *(run_single(task, sd) for task, sd in eval_tasks)
        )

        # Mark source data as evaluated if all metrics completed
        for sd in source_items:
            if self.eval_task_repo.all_metrics_completed(sd.guid):
                self.source_data_repo.mark_evaluated(sd.guid)

        return len(eval_tasks)
