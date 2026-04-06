from __future__ import annotations

from typing import Generic, List, TypeVar, Any

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    page: int
    page_size: int
    total: int


class ErrorResponse(BaseModel):
    """Standard error response model."""
    error: str
    message: str
    details: dict[str, Any] | None = None
