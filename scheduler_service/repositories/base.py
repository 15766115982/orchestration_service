from sqlalchemy.orm import Session


class BaseRepository:
    """Base repository with common database operations."""

    def __init__(self, session: Session):
        self.session = session

    def commit(self):
        """Commit the current transaction."""
        self.session.commit()

    def rollback(self):
        """Rollback the current transaction."""
        self.session.rollback()

    def refresh(self, instance):
        """Refresh an instance from the database."""
        self.session.refresh(instance)
