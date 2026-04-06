"""
Test case management service layer.

This module provides business logic for test case operations, acting as an
intermediary between API endpoints and data repositories. It handles:
- Test case CRUD operations
- Business rule validation
- Transaction coordination
- Data transformation between schemas and models
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.tables import TestCase
from app.repositories.test_case_repo import TestCaseRepo
from app.schemas.test_case import TestCaseCreate, TestCaseUpdate


class TestCaseService:
    """
    Service layer for test case business logic.

    This class encapsulates all business operations related to test cases,
    providing a clean API for the presentation layer while delegating
    data access to repository classes.

    Attributes:
        repo: TestCaseRepo instance for database operations

    Example:
        >>> with db.get_session() as session:
        ...     service = TestCaseService(session)
        ...     test_case = service.create_test_case(data)
    """

    def __init__(self, session: Session):
        """
        Initialize service with database session.

        Args:
            session: SQLAlchemy session for database operations.
                    The session is passed to repositories for transaction control.
        """
        # Initialize repository with session for data access
        self.repo = TestCaseRepo(session)

    def create_test_case(self, data: TestCaseCreate) -> TestCase:
        """
        Create a new test case.

        Validates input data and delegates creation to repository.
        The repository handles uniqueness constraints for project_name.

        Args:
            data: Test case creation data containing:
                - project_name: Unique project identifier
                - metrics: List of evaluation metrics to apply
                - eval_interval_seconds: Time between evaluations
                - data_source_config: Optional source configuration

        Returns:
            Created test case ORM model with generated ID and timestamps

        Raises:
            DuplicateProjectError: If project_name already exists

        Example:
            >>> data = TestCaseCreate(
            ...     project_name="my-project",
            ...     metrics=["accuracy", "relevance"],
            ...     eval_interval_seconds=3600
            ... )
            >>> tc = service.create_test_case(data)
        """
        # Delegate creation to repository which handles uniqueness constraints
        return self.repo.create(
            project_name=data.project_name,
            metrics=data.metrics,
            eval_interval_seconds=data.eval_interval_seconds,
            data_source_config=data.data_source_config,
        )

    def get_test_case(self, test_case_id: str) -> TestCase | None:
        """
        Get a test case by ID.

        Retrieves complete test case information including all fields
        and relationships.

        Args:
            test_case_id: Unique identifier (UUID) of the test case

        Returns:
            Test case ORM model if found, None otherwise

        Example:
            >>> tc = service.get_test_case("550e8400-e29b-41d4-a716-446655440000")
            >>> if tc:
            ...     print(tc.project_name)
        """
        # Query repository for test case by primary key
        return self.repo.get_by_id(test_case_id)

    def list_test_cases(
        self,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[TestCase], int]:
        """
        List test cases with optional filtering and pagination.

        Provides paginated access to test cases with filtering by active status.
        Returns both the page of results and total count for pagination UI.

        Args:
            is_active: Filter by active status (None returns all)
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            Tuple containing:
                - List of test cases for the requested page
                - Total count of matching test cases

        Example:
            >>> items, total = service.list_test_cases(
            ...     is_active=True,
            ...     page=1,
            ...     page_size=10
            ... )
            >>> print(f"Showing {len(items)} of {total} test cases")
        """
        # Delegate to repository with pagination parameters
        return self.repo.list_test_cases(
            is_active=is_active,
            page=page,
            page_size=page_size,
        )

    def update_test_case(self, test_case_id: str, data: TestCaseUpdate) -> TestCase:
        """
        Update an existing test case.

        Applies partial updates to a test case. Only provided fields
        are modified; null fields are ignored. Handles project_name
        uniqueness validation if changed.

        Args:
            test_case_id: ID of test case to update
            data: Update data (only non-None fields are applied)

        Returns:
            Updated test case ORM model

        Raises:
            NotFoundError: If test case doesn't exist
            DuplicateProjectError: If new project_name conflicts

        Example:
            >>> data = TestCaseUpdate(is_active=False)
            >>> updated = service.update_test_case(test_case_id, data)
        """
        # Delegate update to repository which handles validation
        return self.repo.update(
            test_case_id=test_case_id,
            project_name=data.project_name,
            metrics=data.metrics,
            eval_interval_seconds=data.eval_interval_seconds,
            data_source_config=data.data_source_config,
            is_active=data.is_active,
        )
