from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.enums import TaskStatus
from app.models.tables import EvalTask
from app.repositories.base import BaseRepository


class EvalTaskRepo(BaseRepository):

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
        status: TaskStatus | str,
        error_message: str | None = None,
    ) -> None:
        task = self.get_by_id(task_id)
        if task is None:
            return
        task.status = status.value if isinstance(status, TaskStatus) else status
        status_str = status.value if isinstance(status, TaskStatus) else status
        if status_str in (TaskStatus.COMPLETED.value, TaskStatus.FAILED.value):
            task.completed_at = datetime.now(timezone.utc)
        if error_message:
            task.error_message = error_message
        if status_str == TaskStatus.FAILED.value:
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
        return all(t.status == TaskStatus.COMPLETED.value for t in tasks)

    def get_completion_status_batch(
        self, source_guids: list[str]
    ) -> dict[str, bool]:
        """Get completion status for multiple source guids in a single query.

        Args:
            source_guids: List of source GUIDs to check

        Returns:
            Dictionary mapping source_guid to completion status
        """
        if not source_guids:
            return {}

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
                status[guid] = False
            else:
                status[guid] = all(t.status == TaskStatus.COMPLETED.value for t in tasks_for_guid)

        return status

    def get_tasks_for_source(self, source_guid: str) -> list[EvalTask]:
        result = self.session.execute(
            select(EvalTask).where(EvalTask.source_guid == source_guid)
        )
        return list(result.scalars().all())
