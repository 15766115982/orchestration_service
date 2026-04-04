import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from scheduler_service.db.tables import Base


@pytest.fixture
def engine():
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def db_session(engine) -> Session:
    factory = sessionmaker(engine, class_=Session, expire_on_commit=False)
    with factory() as session:
        yield session
        session.rollback()
