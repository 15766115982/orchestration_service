"""
FastAPI dependency injection providers.

This module provides dependency functions for FastAPI's Depends() system,
enabling clean dependency injection of database sessions and service instances
into API endpoint handlers.
"""

from __future__ import annotations

from typing import Generator

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.test_case_service import TestCaseService
from app.core.evaluation_service import EvaluationService


def get_session(request: Request) -> Generator[Session, None, None]:
    """
    Get database session from app state with automatic cleanup.

    This dependency provides a SQLAlchemy session that is automatically
    committed on success or rolled back on exception, with proper cleanup.

    Yields:
        Session: Active SQLAlchemy database session

    Usage:
        Use with FastAPI Depends in endpoint definitions:

        >>> @router.get("/items")
        ... def get_items(session: Session = Depends(get_session)):
        ...     return repo.get_all(session)

    Transaction Behavior:
        - Success: Session is committed after endpoint execution
        - Exception: Session is rolled back, exception is re-raised
        - Cleanup: Session is always closed in the finally block
    """
    # Access database instance from application state
    db = request.app.state.db
    # Create new database session
    session = db.get_session()
    try:
        # Yield session to endpoint handler
        yield session
        # Commit transaction on successful completion
        session.commit()
    except Exception:
        # Rollback transaction on any exception
        session.rollback()
        # Re-raise the exception for error handling
        raise
    finally:
        # Ensure session is always closed to free connections
        session.close()


def get_test_case_service(request: Request) -> TestCaseService:
    """
    Get test case service with database session.

    Creates a TestCaseService instance with a fresh database session.
    Note: This creates a new session that is not automatically managed.
    For better session management, consider using get_session() directly.

    Args:
        request: FastAPI request object with access to app state

    Returns:
        TestCaseService: Service instance configured with database session

    Note:
        This function creates a new unmanaged session. The caller is
        responsible for proper session cleanup in case of errors.
    """
    # Create new database session from app state
    session = request.app.state.db.get_session()
    try:
        # Return configured service instance
        return TestCaseService(session)
    except Exception:
        # Clean up session on initialization failure
        session.close()
        raise


def get_evaluation_service(request: Request) -> EvaluationService:
    """
    Get evaluation service with database session.

    Creates an EvaluationService instance with a fresh database session.
    Note: This creates a new session that is not automatically managed.
    For better session management, consider using get_session() directly.

    Args:
        request: FastAPI request object with access to app state

    Returns:
        EvaluationService: Service instance configured with database session

    Note:
        This function creates a new unmanaged session. The caller is
        responsible for proper session cleanup in case of errors.
    """
    # Create new database session from app state
    session = request.app.state.db.get_session()
    try:
        # Return configured service instance
        return EvaluationService(session)
    except Exception:
        # Clean up session on initialization failure
        session.close()
        raise
