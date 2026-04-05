from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from scheduler_service.config import AppConfig


class Database:
    def __init__(self, config: AppConfig):
        self.engine = create_engine(
            config.database.url,
            echo=False,
            pool_size=10,
            max_overflow=20,
        )
        self.session_factory = sessionmaker(
            self.engine,
            class_=Session,
            expire_on_commit=False,
        )

    def create_tables(self):
        from scheduler_service.models.tables import Base
        Base.metadata.create_all(self.engine)

    def close(self):
        self.engine.dispose()

    def get_session(self) -> Session:
        return self.session_factory()
