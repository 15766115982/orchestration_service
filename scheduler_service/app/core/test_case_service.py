from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.tables import TestCase
from app.repositories.test_case_repo import TestCaseRepo
from app.schemas.test_case import TestCaseCreate, TestCaseUpdate


class TestCaseService:
    """Service layer for test case business logic."""

    def __init__(self, session: Session):
        self.repo = TestCaseRepo(session)

    def create_test_case(self, data: TestCaseCreate) -> TestCase:
        """Create a new test case.

        Args:
            data: Test case creation data

        Returns:
            Created test case

        Raises:
            ValueError: If project name already exists
        """
        return self.repo.create(
            project_name=data.project_name,
            metrics=data.metrics,
            eval_interval_seconds=data.eval_interval_seconds,
            data_source_config=data.data_source_config,
        )

    def get_test_case(self, test_case_id: str) -> TestCase | None:
        """Get a test case by ID.

        Args:
            test_case_id: Test case ID

        Returns:
            Test case if found, None otherwise
        """
        return self.repo.get_by_id(test_case_id)

    def list_test_cases(
        self,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[TestCase], int]:
        """List test cases with optional filtering and pagination.

        Args:
            is_active: Filter by active status (None for all)
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            Tuple of (list of test cases, total count)
        """
        return self.repo.list_test_cases(
            is_active=is_active,
            page=page,
            page_size=page_size,
        )

    def update_test_case(self, test_case_id: str, data: TestCaseUpdate) -> TestCase:
        """Update a test case.

        Args:
            test_case_id: Test case ID
            data: Update data

        Returns:
            Updated test case

        Raises:
            ValueError: If test case not found or project name conflict
        """
        return self.repo.update(
            test_case_id=test_case_id,
            project_name=data.project_name,
            metrics=data.metrics,
            eval_interval_seconds=data.eval_interval_seconds,
            data_source_config=data.data_source_config,
            is_active=data.is_active,
        )
