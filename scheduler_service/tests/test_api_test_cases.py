from __future__ import annotations

import pytest
import asyncio

from httpx import AsyncClient, ASGITransport
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool

from main import create_app
from app.utils.config import AppConfig, DatabaseConfig, MockEvalConfig, SchedulerConfig
from app.models.tables import Base
from app.database import Database


@pytest.fixture
def app_client():
    # Create config with in-memory database
    config = AppConfig.__new__(AppConfig)
    config.database = DatabaseConfig()
    config.database.DATABASE_URL = "sqlite:///:memory:"
    config.mock_eval = MockEvalConfig()
    config.mock_eval.MOCK_EVAL_ENABLED = False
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

    yield client

    asyncio.run(client.aclose())
    engine.dispose()


def test_create_test_case(app_client):
    async def run():
        resp = await app_client.post(
            "/api/v1/test-cases",
            json={
                "project_name": "my-bot",
                "metrics": ["answer_relevance"],
                "eval_interval_seconds": 3600,
            },
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["project_name"] == "my-bot"
        assert "id" in data

    asyncio.run(run())


def test_create_duplicate_returns_409(app_client):
    async def run():
        payload = {
            "project_name": "dup-bot",
            "metrics": ["m1"],
            "eval_interval_seconds": 3600,
        }
        resp1 = await app_client.post("/api/v1/test-cases", json=payload)
        assert resp1.status_code == 201

        resp2 = await app_client.post("/api/v1/test-cases", json=payload)
        assert resp2.status_code == 409
        assert resp2.json()["detail"]["error"] == "duplicate_project"

    asyncio.run(run())


def test_get_test_case(app_client):
    async def run():
        resp = await app_client.post(
            "/api/v1/test-cases",
            json={"project_name": "get-bot", "metrics": ["m1"], "eval_interval_seconds": 3600},
        )
        tc_id = resp.json()["id"]

        resp2 = await app_client.get(f"/api/v1/test-cases/{tc_id}")
        assert resp2.status_code == 200
        assert resp2.json()["project_name"] == "get-bot"

    asyncio.run(run())


def test_get_nonexistent_returns_404(app_client):
    async def run():
        resp = await app_client.get("/api/v1/test-cases/nonexistent-id")
        assert resp.status_code == 404

    asyncio.run(run())


def test_list_test_cases(app_client):
    async def run():
        await app_client.post(
            "/api/v1/test-cases",
            json={"project_name": "list-1", "metrics": ["m1"], "eval_interval_seconds": 3600},
        )
        await app_client.post(
            "/api/v1/test-cases",
            json={"project_name": "list-2", "metrics": ["m1"], "eval_interval_seconds": 3600},
        )
        resp = await app_client.get("/api/v1/test-cases?page=1&page_size=20")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) >= 2

    asyncio.run(run())


def test_update_test_case(app_client):
    async def run():
        resp = await app_client.post(
            "/api/v1/test-cases",
            json={"project_name": "upd-bot", "metrics": ["m1"], "eval_interval_seconds": 3600},
        )
        tc_id = resp.json()["id"]

        resp2 = await app_client.put(
            f"/api/v1/test-cases/{tc_id}",
            json={"project_name": "upd-bot", "metrics": ["m1", "m2"]},
        )
        assert resp2.status_code == 200
        assert resp2.json()["metrics"] == ["m1", "m2"]

    asyncio.run(run())
