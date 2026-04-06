from __future__ import annotations

import pytest
import asyncio

from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from main import create_app
from app.utils.config import AppConfig, DatabaseConfig, MockEvalConfig, SchedulerConfig
from app.models.tables import Base, TestCase, SourceData, EvalTask
from app.database import Database


@pytest.fixture
def app_and_client():
    # Create config with in-memory database
    config = AppConfig.__new__(AppConfig)
    config.database = DatabaseConfig()
    config.database.DATABASE_URL = "sqlite:///:memory:"
    config.mock_eval = MockEvalConfig()
    config.mock_eval.MOCK_EVAL_ENABLED = True
    config.scheduler = SchedulerConfig()
    config.scheduler.SCHEDULER_SCAN_INTERVAL_SECONDS = 999999
    config.service = type('ServiceConfig', (), {'host': '0.0.0.0', 'port': 8002})()
    config.evaluation_service = type('EvalServiceConfig', (), {'base_url': 'http://localhost:8001', 'retry_attempts': 3, 'retry_delay_seconds': 5})()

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
