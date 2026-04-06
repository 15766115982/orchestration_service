"""
Common Pydantic schemas shared across the application.

This module contains reusable schema components used by multiple
API endpoints, including pagination and error response models.
"""

from __future__ import annotations

from typing import Generic, List, TypeVar, Any

from pydantic import BaseModel

# Generic type variable for paginated items
T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """
    Generic paginated response schema.

    Provides a standard structure for list endpoints that support
    pagination. The generic type parameter allows reuse with any
    item type.

    Type Parameters:
        T: The type of items in the paginated list

    Attributes:
        items: List of items for the current page
        page: Current page number (1-indexed)
        page_size: Number of items per page
        total: Total number of items across all pages

    Example:
        PaginatedResponse[TestCaseResponse](
            items=[test_case_1, test_case_2],
            page=1,
            page_size=20,
            total=100
        )
    """

    items: List[T]
    page: int
    page_size: int
    total: int


class ErrorResponse(BaseModel):
    """
    Standard error response schema.

    Provides a consistent structure for API error responses
    across all endpoints. Includes machine-readable error codes
    and human-readable messages.

    Attributes:
        error: Machine-readable error type identifier
        message: Human-readable error description
        details: Optional additional error context

    Example:
        {
            "error": "not_found",
            "message": "Test case '123' not found",
            "details": {"resource_type": "test_case", "resource_id": "123"}
        }
    """

    error: str
    message: str
    details: dict[str, Any] | None = None
