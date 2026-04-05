from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from scheduler_service.models.tables import EvalTask


class EvalTaskRepo:
    def __init__(self, session: Session):
        self.session = session

    def create(self, source_guid: str, test_case_id: str, metric: str) -> EvalTask:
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
        result = self.session.execute(
            select(EvalTask).where(EvalTask.task_id == task_id)
        )
        return result.scalar_one_or_none()

    def update_status(
        self,
        task_id: str,
        status: str,
        error_message: str | None = None,
    ) -> None:
        task = self.get_by_id(task_id)
        if task is None:
            return
        task.status = status
        if status in ("completed", "failed"):
            task.completed_at = datetime.now(timezone.utc)
        if error_message:
            task.error_message = error_message
        if status == "failed":
            task.retry_count += 1
        self.session.commit()

    def all_metrics_completed(self, source_guid: str) -> bool:
        """Check if all eval tasks for a source_guid are completed."""
        result = self.session.execute(
            select(EvalTask).where(EvalTask.source_guid == source_guid)
        )
        tasks = list(result.scalars().all())
        if not tasks:
            return False
        return all(t.status == "completed" for t in tasks)

    def get_tasks_for_source(self, source_guid: str) -> list[EvalTask]:
        result = self.session.execute(
            select(EvalTask).where(EvalTask.source_guid == source_guid)
        )
        return list(result.scalars().all())
