from __future__ import annotations

from typing import Generic, TypeVar, Type, List, Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

T = TypeVar("T")


class BaseRepository(Generic[T]):
    """Base repository with common CRUD operations."""

    model: Type[T] = None

    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, id: str) -> Optional[T]:
        """Get entity by ID."""
        return self.session.get(self.model, id)

    def list_all(
        self,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[List[T], int]:
        """List all entities with pagination.

        Returns:
            Tuple of (list of entities, total count)
        """
        # Get total count
        count_stmt = select(func.count()).select_from(self.model)
        total = self.session.execute(count_stmt).scalar_one()

        # Get paginated items
        stmt = select(self.model)
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = self.session.execute(stmt)
        items = list(result.scalars().all())

        return items, total

    def create(self, obj: T) -> T:
        """Create a new entity."""
        self.session.add(obj)
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def update(self, obj: T) -> T:
        """Update an existing entity."""
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def delete(self, obj: T) -> None:
        """Delete an entity."""
        self.session.delete(obj)
        self.session.commit()

    def commit(self) -> None:
        """Commit the current transaction."""
        self.session.commit()

    def rollback(self) -> None:
        """Rollback the current transaction."""
        self.session.rollback()

    def refresh(self, instance: T) -> None:
        """Refresh an instance from the database."""
        self.session.refresh(instance)
