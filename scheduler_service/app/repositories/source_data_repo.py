"""
Source data repository for data access operations.

This module provides the SourceDataRepo class for managing source data entities
in the database. Source data represents the actual content to be evaluated,
including user input, model output, and contextual information.
"""

from __future__ import annotations

from sqlalchemy import select, and_, update
from sqlalchemy.orm import Session

from app.models.tables import SourceData
from app.repositories.base import BaseRepository


class SourceDataRepo(BaseRepository[SourceData]):
    """
    Repository for source data database operations.

    This class provides data access methods for source data entities,
    including creation, retrieval of unevaluated items, and marking
    items as evaluated.

    Attributes:
        model: SourceData ORM model class
        session: SQLAlchemy session for database operations

    Example:
        >>> with db.get_session() as session:
        ...     repo = SourceDataRepo(session)
        ...     source = repo.create(
        ...         test_case_id="uuid",
        ...         user_input="What is AI?",
        ...         output="AI is artificial intelligence..."
        ...     )
    """

    # Specify the ORM model for this repository
    model = SourceData

    def create(
        self,
        test_case_id: str,
        user_input: str,
        output: str,
        trace: dict | None = None,
        context: dict | None = None,
        metadata: dict | None = None,
    ) -> SourceData:
        """
        Create a new source data entry.

        Source data represents a single conversation or interaction
        to be evaluated, including the user's input and the model's
        response along with any contextual information.

        Args:
            test_case_id: ID of the associated test case
            user_input: The user's input/query text
            output: The model's generated response
            trace: Optional trace information (e.g., langchain trace)
            context: Optional context data (retrieved documents, etc.)
            metadata: Optional additional metadata

        Returns:
            Created SourceData entity with generated GUID

        Example:
            >>> source = repo.create(
            ...     test_case_id="550e8400...",
            ...     user_input="What is the capital of France?",
            ...     output="The capital of France is Paris.",
            ...     context={"country": "France"}
            ... )
        """
        # Create new source data entity
        sd = SourceData(
            test_case_id=test_case_id,
            user_input=user_input,
            output=output,
            trace=trace,
            context=context,
            metadata_=metadata,  # Note: mapped to 'metadata' column in model
        )
        # Persist to database
        self.session.add(sd)
        self.session.commit()
        self.session.refresh(sd)
        return sd

    def get_unevaluated(self, test_case_id: str, limit: int = 100) -> list[SourceData]:
        """
        Get unevaluated source data for a test case.

        Retrieves source data entries that have not yet been evaluated,
        ordered by creation time (oldest first). These are candidates
        for the next evaluation batch.

        Args:
            test_case_id: ID of the test case to query
            limit: Maximum number of items to return

        Returns:
            List of unevaluated SourceData entities

        Example:
            >>> sources = repo.get_unevaluated("550e8400...", limit=50)
            >>> print(f"Found {len(sources)} items to evaluate")
        """
        # Build query for unevaluated items with ordering
        stmt = (
            select(SourceData)
            .where(
                and_(
                    SourceData.test_case_id == test_case_id,
                    SourceData.is_evaluated.is_(False),
                )
            )
            .order_by(SourceData.created_at.asc())  # Oldest first
            .limit(limit)
        )
        result = self.session.execute(stmt)
        return list(result.scalars().all())

    def mark_evaluated(self, guid: str) -> None:
        """
        Mark a single source data entry as evaluated.

        Sets is_evaluated flag to True, indicating that all metrics
        have been evaluated for this source data.

        Args:
            guid: Unique identifier of the source data entry
        """
        # Retrieve the source data entry
        result = self.session.execute(
            select(SourceData).where(SourceData.guid == guid)
        )
        sd = result.scalar_one_or_none()
        if sd:
            # Update flag and commit
            sd.is_evaluated = True
            self.session.commit()

    def mark_evaluated_batch(self, guids: list[str]) -> int:
        """
        Mark multiple source data entries as evaluated in a single query.

        More efficient than calling mark_evaluated() multiple times
        when processing batches of completed evaluations.

        Args:
            guids: List of source data GUIDs to mark as evaluated

        Returns:
            Number of rows actually updated

        Example:
            >>> guids = ["guid1", "guid2", "guid3"]
            >>> updated = repo.mark_evaluated_batch(guids)
            >>> print(f"Marked {updated} items as evaluated")
        """
        # Handle empty list case
        if not guids:
            return 0

        # Execute bulk update query
        stmt = (
            update(SourceData)
            .where(SourceData.guid.in_(guids))
            .values(is_evaluated=True)
        )
        result = self.session.execute(stmt)
        self.session.commit()
        return result.rowcount
