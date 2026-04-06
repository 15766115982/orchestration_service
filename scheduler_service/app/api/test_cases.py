"""
Test case management API endpoints.

This module provides REST API endpoints for managing evaluation test cases,
including creating, reading, updating test cases with proper error handling
and pagination support.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_test_case_service
from app.core.test_case_service import TestCaseService
from app.exceptions import DuplicateProjectError, NotFoundError
from app.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError as DuplicateProjectErrorSchema,
)
from app.schemas.common import PaginatedResponse, ErrorResponse

# Create API router with prefix and tags for automatic documentation
router = APIRouter(prefix="/api/v1/test-cases", tags=["test-cases"])


@router.post(
    "",
    status_code=201,
    response_model=TestCaseCreatedResponse,
    summary="Create a new test case",
    description=("Create a new evaluation test case with project name, metrics, and evaluation interval. "
                 "The project name must be unique across all test cases."),
)
def create_test_case(
    body: TestCaseCreate,
    service: TestCaseService = Depends(get_test_case_service),
) -> TestCaseCreatedResponse:
    """
    Create a new evaluation test case.

    Args:
        body: Test case creation data including project_name, metrics, and eval_interval_seconds
        service: Injected TestCaseService instance for business logic execution

    Returns:
        TestCaseCreatedResponse: The created test case with generated ID and timestamp

    Raises:
        HTTPException: 409 Conflict if project name already exists
    """
    try:
        # Delegate creation to service layer which handles business logic
        tc = service.create_test_case(body)
        return TestCaseCreatedResponse.model_validate(tc)
    except DuplicateProjectError as e:
        # Convert domain exception to HTTP 409 Conflict with structured error response
        raise HTTPException(
            status_code=409,
            detail=ErrorResponse(
                error="duplicate_project",
                message=f"Project '{e.project_name}' already exists",
                details={"existing_id": e.existing_id}
            ).model_dump(),
        )


@router.get(
    "/{test_case_id}",
    response_model=TestCaseResponse,
    summary="Get test case by ID",
    description="Retrieve detailed information about a specific test case by its unique identifier.",
)
def get_test_case(
    test_case_id: str,
    service: TestCaseService = Depends(get_test_case_service),
) -> TestCaseResponse:
    """
    Retrieve a single test case by its ID.

    Args:
        test_case_id: Unique identifier (UUID) of the test case
        service: Injected TestCaseService instance

    Returns:
        TestCaseResponse: Complete test case information

    Raises:
        HTTPException: 404 Not Found if test case doesn't exist
    """
    # Query service layer for the test case
    tc = service.get_test_case(test_case_id)
    if tc is None:
        # Return structured error response for missing resource
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error="not_found",
                message=f"Test case '{test_case_id}' not found",
                details={"resource_type": "test_case", "resource_id": test_case_id}
            ).model_dump()
        )
    # Convert ORM model to response schema using Pydantic validation
    return TestCaseResponse.model_validate(tc)


@router.get(
    "",
    response_model=PaginatedResponse[TestCaseResponse],
    summary="List test cases",
    description="Retrieve a paginated list of test cases with optional filtering by active status.",
)
def list_test_cases(
    is_active: bool | None = Query(
        None,
        description="Filter by active status (null to include all)"
    ),
    page: int = Query(
        1,
        ge=1,
        description="Page number (1-indexed)"
    ),
    page_size: int = Query(
        20,
        ge=1,
        le=100,
        description="Number of items per page (max 100)"
    ),
    service: TestCaseService = Depends(get_test_case_service),
) -> PaginatedResponse[TestCaseResponse]:
    """
    List test cases with pagination and optional filtering.

    Args:
        is_active: Optional filter for active/inactive test cases
        page: Page number for pagination (starts at 1)
        page_size: Number of items per page (1-100)
        service: Injected TestCaseService instance

    Returns:
        PaginatedResponse: List of test cases with pagination metadata
    """
    # Retrieve paginated results from service layer
    items, total = service.list_test_cases(
        is_active=is_active,
        page=page,
        page_size=page_size,
    )
    # Build paginated response with validated items
    return PaginatedResponse(
        items=[TestCaseResponse.model_validate(tc) for tc in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.put(
    "/{test_case_id}",
    response_model=TestCaseResponse,
    summary="Update test case",
    description=("Update an existing test case. Only provided fields will be updated. "
                 "Project name must remain unique across all test cases."),
)
def update_test_case(
    test_case_id: str,
    body: TestCaseUpdate,
    service: TestCaseService = Depends(get_test_case_service),
) -> TestCaseResponse:
    """
    Update an existing test case.

    Args:
        test_case_id: Unique identifier of the test case to update
        body: Update data (only provided fields will be modified)
        service: Injected TestCaseService instance

    Returns:
        TestCaseResponse: Updated test case information

    Raises:
        HTTPException: 404 Not Found if test case doesn't exist
        HTTPException: 409 Conflict if new project name conflicts with existing
    """
    try:
        # Delegate update to service layer
        tc = service.update_test_case(test_case_id, body)
        return TestCaseResponse.model_validate(tc)
    except NotFoundError as e:
        # Handle case where test case doesn't exist
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error="not_found",
                message=str(e),
                details={"resource_type": e.resource_type, "resource_id": e.resource_id}
            ).model_dump(),
        )
    except DuplicateProjectError as e:
        # Handle case where new project name already exists
        raise HTTPException(
            status_code=409,
            detail=ErrorResponse(
                error="duplicate_project",
                message=f"Project '{e.project_name}' already exists",
                details={"existing_id": e.existing_id}
            ).model_dump(),
        )
