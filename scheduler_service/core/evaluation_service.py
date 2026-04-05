from sqlalchemy.orm import Session

from scheduler_service.models.tables import EvalTask
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo


class EvaluationService:
    """Service layer for evaluation orchestration business logic."""

    def __init__(self, session: Session):
        self.test_case_repo = TestCaseRepo(session)
        self.source_data_repo = SourceDataRepo(session)
        self.eval_task_repo = EvalTaskRepo(session)

    def trigger_evaluation(self, test_case_id: str) -> int:
        """Trigger evaluation for a test case.

        Creates evaluation tasks for all unevaluated source data
        for each metric defined in the test case.

        Args:
            test_case_id: Test case ID

        Returns:
            Count of evaluation tasks queued

        Raises:
            ValueError: If test case not found
        """
        test_case = self.test_case_repo.get_by_id(test_case_id)
        if test_case is None:
            raise ValueError(f"Test case '{test_case_id}' not found")

        # Get unevaluated source data
        unevaluated = self.source_data_repo.get_unevaluated(test_case_id)

        # Create eval tasks for each source data and each metric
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
        """Get evaluation task status.

        Args:
            task_id: Task ID

        Returns:
            EvalTask if found, None otherwise
        """
        return self.eval_task_repo.get_by_id(task_id)
