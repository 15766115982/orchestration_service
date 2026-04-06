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

router = APIRouter(prefix="/api/v1/test-cases", tags=["test-cases"])


@router.post("", status_code=201, response_model=TestCaseCreatedResponse)
def create_test_case(
    body: TestCaseCreate,
    service: TestCaseService = Depends(get_test_case_service),
):
    try:
        tc = service.create_test_case(body)
        return TestCaseCreatedResponse.model_validate(tc)
    except DuplicateProjectError as e:
        raise HTTPException(
            status_code=409,
            detail=ErrorResponse(
                error="duplicate_project",
                message=f"Project '{e.project_name}' already exists",
                details={"existing_id": e.existing_id}
            ).model_dump(),
        )


@router.get("/{test_case_id}", response_model=TestCaseResponse)
def get_test_case(
    test_case_id: str,
    service: TestCaseService = Depends(get_test_case_service),
):
    tc = service.get_test_case(test_case_id)
    if tc is None:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error="not_found",
                message=f"Test case '{test_case_id}' not found",
                details={"resource_type": "test_case", "resource_id": test_case_id}
            ).model_dump()
        )
    return TestCaseResponse.model_validate(tc)


@router.get("", response_model=PaginatedResponse[TestCaseResponse])
def list_test_cases(
    is_active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: TestCaseService = Depends(get_test_case_service),
):
    items, total = service.list_test_cases(
        is_active=is_active, page=page, page_size=page_size
    )
    return PaginatedResponse(
        items=[TestCaseResponse.model_validate(tc) for tc in items],
        page=page,
        page_size=page_size,
        total=total,
    )


@router.put("/{test_case_id}", response_model=TestCaseResponse)
def update_test_case(
    test_case_id: str,
    body: TestCaseUpdate,
    service: TestCaseService = Depends(get_test_case_service),
):
    try:
        tc = service.update_test_case(test_case_id, body)
        return TestCaseResponse.model_validate(tc)
    except NotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail=ErrorResponse(
                error="not_found",
                message=str(e),
                details={"resource_type": e.resource_type, "resource_id": e.resource_id}
            ).model_dump(),
        )
    except DuplicateProjectError as e:
        raise HTTPException(
            status_code=409,
            detail=ErrorResponse(
                error="duplicate_project",
                message=f"Project '{e.project_name}' already exists",
                details={"existing_id": e.existing_id}
            ).model_dump(),
        )
