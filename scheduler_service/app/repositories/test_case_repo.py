"""
Test case repository for data access operations.

This module provides the TestCaseRepo class for managing test case entities
in the database. It extends the BaseRepository with test case-specific
operations including pagination, filtering, and evaluation scheduling.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.exceptions import DuplicateProjectError, NotFoundError
from app.models.tables import TestCase
from app.repositories.base import BaseRepository


class TestCaseRepo(BaseRepository[TestCase]):
    """
    Repository for test case database operations.

    This class provides data access methods specific to test cases,
    including project name uniqueness enforcement, pagination with
    filtering, and evaluation scheduling queries.

    Attributes:
        model: TestCase ORM model class
        session: SQLAlchemy session for database operations

    Example:
        >>> with db.get_session() as session:
        ...     repo = TestCaseRepo(session)
        ...     tc = repo.create(project_name="test", metrics=["accuracy"])
    """

    # Specify the ORM model for this repository
    model = TestCase

    def create(
        self,
        project_name: str,
        metrics: list[str],
        eval_interval_seconds: int,
        data_source_config: dict | None = None,
    ) -> TestCase:
        """
        Create a new test case with uniqueness validation.

        Validates that the project_name is unique before creating.
        Raises DuplicateProjectError if a test case with the same
        project name already exists.

        Args:
            project_name: Unique project identifier (enforced unique constraint)
            metrics: List of evaluation metric names to apply
            eval_interval_seconds: Time interval between evaluations in seconds
            data_source_config: Optional configuration for data source connection

        Returns:
            Created TestCase entity with generated ID and timestamps

        Raises:
            DuplicateProjectError: If project_name already exists

        Example:
            >>> tc = repo.create(
            ...     project_name="chatbot-v2",
            ...     metrics=["relevance", "accuracy"],
            ...     eval_interval_seconds=3600
            ... )
        """
        # Check for existing project with same name
        existing = self._get_by_project_name(project_name)
        if existing:
            raise DuplicateProjectError(project_name, existing.id)

        # Create new test case entity
        tc = TestCase(
            project_name=project_name,
            metrics=metrics,
            eval_interval_seconds=eval_interval_seconds,
            data_source_config=data_source_config,
        )
        # Add to session and commit
        self.session.add(tc)
        self.session.commit()
        self.session.refresh(tc)
        return tc

    def get_by_id(self, test_case_id: str) -> TestCase | None:
        """
        Get test case by primary key ID.

        Args:
            test_case_id: Unique identifier (UUID) of the test case

        Returns:
            TestCase entity if found, None otherwise
        """
        # Execute select query for specific ID
        result = self.session.execute(
            select(TestCase).where(TestCase.id == test_case_id)
        )
        return result.scalar_one_or_none()

    def _get_by_project_name(self, project_name: str) -> TestCase | None:
        """
        Get test case by project name (private method).

        Used internally for uniqueness validation.

        Args:
            project_name: Project name to search for

        Returns:
            TestCase entity if found, None otherwise
        """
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
        """
        List test cases with optional filtering and pagination.

        Retrieves paginated test cases with optional active status filter.
        Returns both the page of results and total count.

        Args:
            is_active: Optional filter for active status (None = all)
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            Tuple of (list of test cases, total count)

        Example:
            >>> items, total = repo.list_test_cases(
            ...     is_active=True,
            ...     page=1,
            ...     page_size=20
            ... )
        """
        # Build base query
        base_stmt = select(TestCase)
        if is_active is not None:
            base_stmt = base_stmt.where(TestCase.is_active == is_active)

        # Get total count using subquery
        count_stmt = select(func.count()).select_from(base_stmt.subquery())
        total = self.session.execute(count_stmt).scalar_one()

        # Apply pagination with ordering by creation time (newest first)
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
        """
        Update an existing test case.

        Performs partial update - only provided (non-None) fields are modified.
        Validates project name uniqueness if changed.

        Args:
            test_case_id: ID of test case to update
            project_name: New project name (optional)
            metrics: New metrics list (optional)
            eval_interval_seconds: New interval (optional)
            data_source_config: New source config (optional)
            is_active: New active status (optional)

        Returns:
            Updated TestCase entity

        Raises:
            NotFoundError: If test case doesn't exist
            DuplicateProjectError: If new project_name conflicts
        """
        # Retrieve existing test case
        tc = self.get_by_id(test_case_id)
        if tc is None:
            raise NotFoundError("test_case", test_case_id)

        # Update project name with uniqueness check
        if project_name is not None and project_name != tc.project_name:
            existing = self._get_by_project_name(project_name)
            if existing:
                raise DuplicateProjectError(project_name, existing.id)
            tc.project_name = project_name

        # Update other fields if provided
        if metrics is not None:
            tc.metrics = metrics
        if eval_interval_seconds is not None:
            tc.eval_interval_seconds = eval_interval_seconds
        if data_source_config is not None:
            tc.data_source_config = data_source_config
        if is_active is not None:
            tc.is_active = is_active

        # Commit changes and refresh
        self.session.commit()
        self.session.refresh(tc)
        return tc

    def update_last_eval_time(self, test_case_id: str) -> None:
        """
        Update the last evaluation timestamp.

        Called by the scheduler after successful evaluation to track
        when the test case was last processed.

        Args:
            test_case_id: ID of test case to update
        """
        tc = self.get_by_id(test_case_id)
        if tc:
            # Set to current UTC time
            tc.last_eval_time = datetime.now(timezone.utc)
            self.session.commit()

    def get_due_for_evaluation(self) -> list[TestCase]:
        """
        Get active test cases that are due for evaluation.

        A test case is due if:
        - It is active (is_active=True)
        - It has never been evaluated (last_eval_time is None), OR
        - The time since last evaluation exceeds eval_interval_seconds

        Returns:
            List of test cases due for evaluation

        Example:
            >>> due_cases = repo.get_due_for_evaluation()
            >>> for tc in due_cases:
            ...     print(f"Evaluating: {tc.project_name}")
        """
        # Get current UTC time for comparison
        now = datetime.now(timezone.utc)

        # Query all active test cases
        result = self.session.execute(
            select(TestCase).where(TestCase.is_active.is_(True))
        )
        all_active = list(result.scalars().all())

        # Filter to find due test cases
        due = []
        for tc in all_active:
            if tc.last_eval_time is None:
                # Never evaluated - definitely due
                due.append(tc)
            else:
                # Check if interval has elapsed
                elapsed = (now - tc.last_eval_time).total_seconds()
                if elapsed >= tc.eval_interval_seconds:
                    due.append(tc)
        return due
