"""Tests for health check endpoints."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

from main import create_app
from app.utils.config import AppConfig


@pytest.fixture
def test_client():
    """Create test client with initialized database."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker, Session
    from app.database import Database
    from app.utils.config import AppConfig

    app = create_app()

    # Create in-memory SQLite engine with StaticPool for testing
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    # Create tables
    from app.models.tables import Base
    Base.metadata.create_all(engine)

    # Mock Database class
    db = Database.__new__(Database)
    db.engine = engine
    db.session_factory = sessionmaker(engine, class_=Session, expire_on_commit=False)

    # Set db in app state
    app.state.db = db

    return TestClient(app)


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_health_check_returns_200(self, test_client):
        """Test health check returns 200 when healthy."""
        response = test_client.get("/health")
        assert response.status_code == 200

    def test_health_check_response_structure(self, test_client):
        """Test health check response has correct structure."""
        response = test_client.get("/health")
        data = response.json()

        assert "status" in data
        assert "timestamp" in data
        assert "version" in data
        assert "components" in data

    def test_health_check_status_healthy(self, test_client):
        """Test health check returns healthy status."""
        response = test_client.get("/health")
        data = response.json()

        assert data["status"] == "healthy"

    def test_health_check_has_database_component(self, test_client):
        """Test health check includes database component."""
        response = test_client.get("/health")
        data = response.json()

        assert "database" in data["components"]
        assert data["components"]["database"]["status"] == "ok"

    def test_health_check_version(self, test_client):
        """Test health check includes version."""
        response = test_client.get("/health")
        data = response.json()

        assert data["version"] == "0.1.0"

    def test_readiness_check(self, test_client):
        """Test readiness probe endpoint."""
        response = test_client.get("/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"

    def test_liveness_check(self, test_client):
        """Test liveness probe endpoint."""
        response = test_client.get("/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "alive"
