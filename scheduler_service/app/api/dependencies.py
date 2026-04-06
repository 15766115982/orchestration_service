from __future__ import annotations

from typing import Generator

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.test_case_service import TestCaseService
from app.core.evaluation_service import EvaluationService


def get_session(request: Request) -> Generator[Session, None, None]:
    """Get database session from app state with automatic cleanup.

    Yields:
        Session: SQLAlchemy database session

    Usage:
        Use with FastAPI Depends:
        def endpoint(session: Session = Depends(get_session)):
            # session is automatically committed/rolled back and closed
    """
    db = request.app.state.db
    session = db.get_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_test_case_service(request: Request) -> TestCaseService:
    """Get test case service with database session.

    Note: This creates a new session. For better session management,
    use get_session() directly in your endpoint.
    """
    session = request.app.state.db.get_session()
    try:
        return TestCaseService(session)
    except Exception:
        session.close()
        raise


def get_evaluation_service(request: Request) -> EvaluationService:
    """Get evaluation service with database session.

    Note: This creates a new session. For better session management,
    use get_session() directly in your endpoint.
    """
    session = request.app.state.db.get_session()
    try:
        return EvaluationService(session)
    except Exception:
        session.close()
        raise
