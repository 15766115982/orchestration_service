from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.utils.config import AppConfig


class Database:
    def __init__(self, config: AppConfig):
        self.engine = create_engine(
            config.database.url,
            echo=False,
            pool_size=10,
            max_overflow=20,
            pool_recycle=3600,  # Recycle connections after 1 hour
            pool_pre_ping=True,  # Verify connections before using
            pool_timeout=30,  # Timeout for getting connection from pool
        )
        self.session_factory = sessionmaker(
            self.engine,
            class_=Session,
            expire_on_commit=False,
        )

    def create_tables(self):
        from app.models.tables import Base
        Base.metadata.create_all(self.engine)

    def close(self):
        self.engine.dispose()

    def get_session(self) -> Session:
        """Get a new session. Caller is responsible for closing."""
        return self.session_factory()

    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """Provide a transactional scope around a series of operations.

        Usage:
            with db.session_scope() as session:
                session.add(some_object)
                # session is committed if no exception
        """
        session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
