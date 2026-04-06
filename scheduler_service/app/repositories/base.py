"""
Base repository class with common CRUD operations.

This module provides a generic base repository implementing the Repository pattern
for database operations. It uses SQLAlchemy 2.0 style queries and generic typing
for type-safe data access across different entity types.
"""

from __future__ import annotations

from typing import Generic, TypeVar, Type, List, Optional

from sqlalchemy import select, func
from sqlalchemy.orm import Session

# Define generic type variable for repository entities
T = TypeVar("T")


class BaseRepository(Generic[T]):
    """
    Base repository with common CRUD operations.

    This generic base class provides standard database operations that can be
    inherited by specific entity repositories. It uses SQLAlchemy 2.0 style
    queries with proper type hints for compile-time type safety.

    Type Parameters:
        T: The entity type this repository manages (e.g., TestCase, EvalTask)

    Attributes:
        model: The SQLAlchemy model class. Must be set by subclasses.
        session: The SQLAlchemy session for database operations

    Example:
        >>> class TestCaseRepo(BaseRepository[TestCase]):
        ...     model = TestCase
        ...
        ...     def get_by_name(self, name: str) -> TestCase | None:
        ...         stmt = select(TestCase).where(TestCase.name == name)
        ...         return self.session.execute(stmt).scalar_one_or_none()
    """

    # Class attribute to be set by subclasses
    model: Type[T] = None

    def __init__(self, session: Session):
        """
        Initialize repository with database session.

        Args:
            session: SQLAlchemy session for executing queries.
                    The session is typically managed by the service layer
                    which handles transaction boundaries.
        """
        self.session = session

    def get_by_id(self, id: str) -> Optional[T]:
        """
        Get entity by primary key ID.

        Uses SQLAlchemy's Session.get() for efficient primary key lookup
        which may use identity map caching.

        Args:
            id: Primary key value (UUID string for this project)

        Returns:
            Entity instance if found, None otherwise

        Example:
            >>> tc = repo.get_by_id("550e8400-e29b-41d4-a716-446655440000")
            >>> if tc:
            ...     print(tc.project_name)
        """
        return self.session.get(self.model, id)

    def list_all(
        self,
        page: int = 1,
        page_size: int = 100,
    ) -> tuple[List[T], int]:
        """
        List all entities with pagination.

        Retrieves a paginated list of all entities with total count
        for pagination UI support.

        Args:
            page: Page number (1-indexed)
            page_size: Number of items per page

        Returns:
            Tuple containing:
                - List of entities for the current page
                - Total count of all entities

        Example:
            >>> items, total = repo.list_all(page=1, page_size=20)
            >>> print(f"Showing {len(items)} of {total} items")
        """
        # Get total count using SQL COUNT function
        count_stmt = select(func.count()).select_from(self.model)
        total = self.session.execute(count_stmt).scalar_one()

        # Build paginated query with offset and limit
        stmt = select(self.model)
        stmt = stmt.offset((page - 1) * page_size).limit(page_size)
        result = self.session.execute(stmt)
        items = list(result.scalars().all())

        return items, total

    def create(self, obj: T) -> T:
        """
        Create a new entity in the database.

        Adds the entity to the session, commits the transaction,
        and refreshes to load database-generated values.

        Args:
            obj: Entity instance to persist

        Returns:
            The persisted entity with generated fields (id, timestamps)

        Example:
            >>> tc = TestCase(project_name="test", metrics=["accuracy"])
            >>> created = repo.create(tc)
            >>> print(created.id)  # Generated UUID
        """
        self.session.add(obj)
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def update(self, obj: T) -> T:
        """
        Update an existing entity.

        Commits pending changes and refreshes to synchronize
        with database state.

        Args:
            obj: Modified entity instance

        Returns:
            The updated entity with synchronized state

        Note:
            The entity must already be attached to the session.
            Modifications should be made before calling this method.
        """
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def delete(self, obj: T) -> None:
        """
        Delete an entity from the database.

        Marks the entity for deletion and commits the transaction.

        Args:
            obj: Entity instance to delete

        Example:
            >>> tc = repo.get_by_id(id)
            >>> if tc:
            ...     repo.delete(tc)
        """
        self.session.delete(obj)
        self.session.commit()

    def commit(self) -> None:
        """
        Commit the current transaction.

        Persists all pending changes in the current session.
        Typically called by the service layer after operations.
        """
        self.session.commit()

    def rollback(self) -> None:
        """
        Rollback the current transaction.

        Discards all pending changes in the current session.
        Called on error to maintain database consistency.
        """
        self.session.rollback()

    def refresh(self, instance: T) -> None:
        """
        Refresh an instance from the database.

        Reloads the entity's state from the database, overwriting
        any in-memory changes. Useful for loading lazy relationships
        or synchronizing with database triggers.

        Args:
            instance: Entity instance to refresh
        """
        self.session.refresh(instance)
