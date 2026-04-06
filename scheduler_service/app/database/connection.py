"""
Database connection and session management.

This module provides the Database class for managing SQLAlchemy engine
and session lifecycle. It includes connection pooling configuration and
context managers for proper transaction handling.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.utils.config import AppConfig


class Database:
    """
    Database connection manager.

    This class manages the SQLAlchemy engine and session factory,
    providing connection pooling and session lifecycle management.

    Attributes:
        engine: SQLAlchemy engine instance with connection pooling
        session_factory: Configured sessionmaker for creating sessions

    Example:
        >>> db = Database(config)
        >>> db.create_tables()  # Create all tables
        >>> with db.session_scope() as session:
        ...     # Use session for transactions
        >>> db.close()  # Cleanup on shutdown
    """

    def __init__(self, config: AppConfig):
        """
        Initialize database with configuration.

        Sets up the SQLAlchemy engine with connection pooling optimized
        for production use.

        Connection Pool Settings:
            pool_size: Base number of connections to maintain (10)
            max_overflow: Additional connections allowed under load (20)
            pool_recycle: Connection lifetime before replacement (1 hour)
            pool_pre_ping: Verify connections before use (prevents stale)
            pool_timeout: Max wait time for available connection (30s)

        Args:
            config: Application configuration with database URL
        """
        self.engine = create_engine(
            config.database.url,
            echo=False,  # Set to True for SQL query logging
            pool_size=10,
            max_overflow=20,
            pool_recycle=3600,  # Recycle connections after 1 hour
            pool_pre_ping=True,  # Verify connections before using
            pool_timeout=30,  # Timeout for getting connection from pool
        )
        self.session_factory = sessionmaker(
            self.engine,
            class_=Session,
            expire_on_commit=False,  # Prevent expired object errors
        )

    def create_tables(self) -> None:
        """
        Create all database tables defined in the models.

        Uses SQLAlchemy's metadata to generate and execute CREATE TABLE
        statements for all defined models.

        Note:
            This is safe to call multiple times - existing tables are
            not recreated (use Alembic for migrations).
        """
        from app.models.tables import Base

        Base.metadata.create_all(self.engine)

    def close(self) -> None:
        """
        Close the database connection pool.

        Should be called during application shutdown to release
        all database connections gracefully.
        """
        self.engine.dispose()

    def get_session(self) -> Session:
        """
        Get a new database session.

        Creates a new SQLAlchemy session. The caller is responsible
        for closing the session when done.

        Returns:
            New SQLAlchemy Session instance

        Note:
            Prefer using session_scope() for automatic cleanup.
        """
        return self.session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        Provide a transactional scope around a series of operations.

        This context manager handles session lifecycle automatically:
        - Creates new session on entry
        - Commits on successful exit
        - Rolls back on exception
        - Always closes the session

        Yields:
            SQLAlchemy Session instance

        Usage:
            >>> with db.session_scope() as session:
            ...     repo = MyRepo(session)
            ...     repo.create(data)
            ...     # Auto-committed if no exception
        """
        session = self.session_factory()
        try:
            # Yield session to caller
            yield session
            # Commit transaction on successful completion
            session.commit()
        except Exception:
            # Rollback on any exception
            session.rollback()
            raise
        finally:
            # Always close session to free connection
            session.close()
