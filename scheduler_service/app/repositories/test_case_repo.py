from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.exceptions import DuplicateProjectError, NotFoundError
from app.models.tables import TestCase
from app.repositories.base import BaseRepository


class TestCaseRepo(BaseRepository[TestCase]):
    model = TestCase

    def create(
        self,
        project_name: str,
        metrics: list[str],
        eval_interval_seconds: int,
        data_source_config: dict | None = None,
    ) -> TestCase:
        existing = self._get_by_project_name(project_name)
        if existing:
            raise DuplicateProjectError(project_name, existing.id)


        tc = TestCase(
            project_name=project_name,
            metrics=metrics,
            eval_interval_seconds=eval_interval_seconds,
            data_source_config=data_source_config,
        )
        self.session.add(tc)
        self.session.commit()
        self.session.refresh(tc)
        return tc

    def get_by_id(self, test_case_id: str) -> TestCase | None:
        result = self.session.execute(
            select(TestCase).where(TestCase.id == test_case_id)
        )
        return result.scalar_one_or_none()

    def _get_by_project_name(self, project_name: str) -> TestCase | None:
        result = self.session.execute(
            select(TestCase).where(TestCase.project_name == project_name)
        )
        return result.scalar_one_or_none()

    def list_test_cases(
        self,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[TestCase], int]:
        """List test cases with pagination.

        Args:
            is_active: Filter by active status (None for all)
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            Tuple of (list of test cases, total count)
        """
        # Build base query
        base_stmt = select(TestCase)
        if is_active is not None:
            base_stmt = base_stmt.where(TestCase.is_active == is_active)

        # Get total count
        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = self.session.execute(count_stmt).scalar_one()

        # Get paginated items
        stmt = base_stmt.order_by(TestCase.created_at.desc())
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = self.session.execute(stmt)
        items = list(result.scalars().all())

        return items, total

    def update(
        self,
        test_case_id: str,
        project_name: str | None = None,
        metrics: list[str] | None = None,
        eval_interval_seconds: int | None = None,
        data_source_config: dict | None = None,
        is_active: bool | None = None,
    ) -> TestCase:
        tc = self.get_by_id(test_case_id)
        if tc is None:
            raise NotFoundError("Test case", test_case_id)

        if project_name is not None and project_name != tc.project_name:
            existing = self._get_by_project_name(project_name)
            if existing:
                raise DuplicateProjectError(project_name, existing.id)
            tc.project_name = project_name

        if metrics is not None:
            tc.metrics = metrics
        if eval_interval_seconds is not None:
            tc.eval_interval_seconds = eval_interval_seconds
        if data_source_config is not None:
            tc.data_source_config = data_source_config
        if is_active is not None:
            tc.is_active = is_active

        self.session.commit()
        self.session.refresh(tc)
        return tc

    def update_last_eval_time(self, test_case_id: str) -> None:
        tc = self.get_by_id(test_case_id)
        if tc:
            tc.last_eval_time = datetime.now(timezone.utc)
            self.session.commit()

    def get_due_for_evaluation(self) -> list[TestCase]:
        """Get active test cases that are due for evaluation."""
        now = datetime.now(timezone.utc)
        result = self.session.execute(
            select(TestCase).where(TestCase.is_active.is_(True))
        )
        all_active = list(result.scalars().all())

        due = []
        for tc in all_active:
            if tc.last_eval_time is None:
                due.append(tc)
            else:
                elapsed = (now - tc.last_eval_time).total_seconds()
                if elapsed >= tc.eval_interval_seconds:
                    due.append(tc)
        return due
