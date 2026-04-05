import pytest
import asyncio

from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from scheduler_service.main import create_app
from scheduler_service.config import AppConfig, DatabaseConfig, MockEvalConfig, SchedulerConfig
from scheduler_service.models.tables import Base, TestCase, SourceData, EvalTask
from scheduler_service.db.connection import Database


@pytest.fixture
def app_and_client():
    config = AppConfig(
        database=DatabaseConfig(url="sqlite:///:memory:"),
        mock_eval=MockEvalConfig(enabled=True),
        scheduler=SchedulerConfig(scan_interval_seconds=999999),
    )

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    db = Database.__new__(Database)
    db.engine = engine
    db.session_factory = sessionmaker(engine, class_=Session, expire_on_commit=False)

    app = create_app(config)
    app.state.db = db
    app.state.config = config

    transport = ASGITransport(app=app)
    client = AsyncClient(transport=transport, base_url="http://test")

    yield app, client, db

    asyncio.run(client.aclose())
    engine.dispose()


def test_trigger_evaluation(app_and_client):
    app, client, db = app_and_client

    with db.get_session() as session:
        tc = TestCase(
            project_name="trigger-test",
            metrics=["answer_relevance"],
            eval_interval_seconds=3600,
        )
        session.add(tc)
        session.flush()
        tc_id = tc.id

        sd = SourceData(test_case_id=tc.id, user_input="Q1", output="A1")
        session.add(sd)
        session.commit()

    async def run():
        resp = await client.post(
            "/api/v1/trigger-evaluation",
            json={"test_case_id": tc_id},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["items_queued"] == 1

    asyncio.run(run())


def test_trigger_evaluation_nonexistent(app_and_client):
    _, client, _ = app_and_client

    async def run():
        resp = await client.post(
            "/api/v1/trigger-evaluation",
            json={"test_case_id": "nonexistent"},
        )
        assert resp.status_code == 404

    asyncio.run(run())


def test_task_status(app_and_client):
    _, client, db = app_and_client

    with db.get_session() as session:
        tc = TestCase(
            project_name="status-test",
            metrics=["m1"],
            eval_interval_seconds=3600,
        )
        session.add(tc)
        session.flush()
        sd = SourceData(test_case_id=tc.id, user_input="Q", output="A")
        session.add(sd)
        session.flush()
        task = EvalTask(source_guid=sd.guid, test_case_id=tc.id, metric="m1")
        session.add(task)
        session.flush()
        task_id = task.task_id
        session.commit()

    async def run():
        resp = await client.get(f"/api/v1/tasks/{task_id}/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["task_id"] == task_id
        assert data["status"] == "pending"

    asyncio.run(run())
