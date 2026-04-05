import re

from fastapi import APIRouter, Request, HTTPException, Query

from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)
from scheduler_service.schemas.common import PaginatedResponse

router = APIRouter(prefix="/api/v1/test-cases", tags=["test-cases"])


def _get_session(request: Request):
    return request.app.state.db.get_session()


@router.post("", status_code=201, response_model=TestCaseCreatedResponse)
def create_test_case(body: TestCaseCreate, request: Request):
    with _get_session(request) as session:
        repo = TestCaseRepo(session)
        try:
            tc = repo.create(
                project_name=body.project_name,
                metrics=body.metrics,
                eval_interval_seconds=body.eval_interval_seconds,
                data_source_config=body.data_source_config,
            )
            return TestCaseCreatedResponse.model_validate(tc)
        except ValueError as e:
            msg = str(e)
            match = re.search(r"id=([^\)]+)", msg)
            existing_id = match.group(1) if match else "unknown"
            raise HTTPException(
                status_code=409,
                detail=DuplicateProjectError(
                    message=msg, existing_id=existing_id
                ).model_dump(),
            )


@router.get("/{test_case_id}", response_model=TestCaseResponse)
def get_test_case(test_case_id: str, request: Request):
    with _get_session(request) as session:
        repo = TestCaseRepo(session)
        tc = repo.get_by_id(test_case_id)
        if tc is None:
            raise HTTPException(status_code=404, detail="Test case not found")
        return TestCaseResponse.model_validate(tc)


@router.get("", response_model=PaginatedResponse[TestCaseResponse])
def list_test_cases(
    request: Request,
    is_active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
):
    with _get_session(request) as session:
        repo = TestCaseRepo(session)
        items = repo.list_test_cases(
            is_active=is_active, page=page, page_size=page_size
        )
        return PaginatedResponse(
            items=[TestCaseResponse.model_validate(tc) for tc in items],
            page=page,
            page_size=page_size,
            total=len(items),
        )


@router.put("/{test_case_id}", response_model=TestCaseResponse)
def update_test_case(test_case_id: str, body: TestCaseUpdate, request: Request):
    with _get_session(request) as session:
        repo = TestCaseRepo(session)
        try:
            tc = repo.update(
                test_case_id=test_case_id,
                project_name=body.project_name,
                metrics=body.metrics,
                eval_interval_seconds=body.eval_interval_seconds,
                data_source_config=body.data_source_config,
                is_active=body.is_active,
            )
            return TestCaseResponse.model_validate(tc)
        except ValueError as e:
            msg = str(e)
            if "not found" in msg:
                raise HTTPException(status_code=404, detail=msg)
            match = re.search(r"id=([^\)]+)", msg)
            existing_id = match.group(1) if match else "unknown"
            raise HTTPException(
                status_code=409,
                detail=DuplicateProjectError(
                    message=msg, existing_id=existing_id
                ).model_dump(),
            )
