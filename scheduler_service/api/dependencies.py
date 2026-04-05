from fastapi import Request
from sqlalchemy.orm import Session

from scheduler_service.core.test_case_service import TestCaseService
from scheduler_service.core.evaluation_service import EvaluationService


def get_session(request: Request) -> Session:
    """Get database session from app state."""
    return request.app.state.db.get_session()


def get_test_case_service(request: Request) -> TestCaseService:
    """Get test case service with database session."""
    session = get_session(request)
    return TestCaseService(session)


def get_evaluation_service(request: Request) -> EvaluationService:
    """Get evaluation service with database session."""
    session = get_session(request)
    return EvaluationService(session)
