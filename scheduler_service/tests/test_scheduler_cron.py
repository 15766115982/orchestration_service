"""Tests for scheduler cron module."""

from __future__ import annotations

import asyncio
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, Mock, patch, MagicMock

from apscheduler.schedulers.background import BackgroundScheduler

from app.scheduler.cron import scan_and_evaluate, setup_scheduler
from app.models.tables import TestCase


@pytest.fixture
def mock_db():
    """Create mock database with session context manager."""
    db = Mock()
    mock_session = Mock()

    # Setup context manager
    db.get_session.return_value.__enter__ = Mock(return_value=mock_session)
    db.get_session.return_value.__exit__ = Mock(return_value=False)

    return db, mock_session


@pytest.fixture
def mock_config():
    """Create mock configuration."""
    config = Mock()
    config.mock_eval.enabled = True
    config.service.port = 8002
    config.scheduler.scan_interval_seconds = 1800
    config.scheduler.request_timeout = 120
    config.scheduler.max_concurrent_requests = 5
    config.scheduler.batch_size = 100
    config.evaluation_service.retry_attempts = 3
    config.evaluation_service.retry_delay_seconds = 5
    return config


@pytest.fixture
def mock_config_no_mock():
    """Create mock configuration with mock disabled."""
    config = Mock()
    config.mock_eval.enabled = False
    config.evaluation_service.base_url = "http://eval-service:8001"
    config.scheduler.request_timeout = 120
    config.scheduler.max_concurrent_requests = 5
    config.scheduler.batch_size = 100
    config.evaluation_service.retry_attempts = 3
    config.evaluation_service.retry_delay_seconds = 5
    return config


@pytest.fixture
def sample_test_cases():
    """Create sample test cases for testing."""
    tc1 = TestCase(
        id="tc-001",
        project_name="test-project-1",
        metrics=["metric1", "metric2"],
        eval_interval_seconds=3600,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    tc2 = TestCase(
        id="tc-002",
        project_name="test-project-2",
        metrics=["metric3"],
        eval_interval_seconds=7200,
        is_active=True,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    return [tc1, tc2]


class TestScanAndEvaluate:
    """Tests for scan_and_evaluate function."""

    def test_scan_no_due_cases(self, mock_db, mock_config):
        """Test scan exits early when no cases are due."""
        db, mock_session = mock_db

        with patch('app.scheduler.cron.TestCaseRepo') as mock_repo_class:
            mock_repo = Mock()
            mock_repo_class.return_value = mock_repo
            mock_repo.get_due_for_evaluation.return_value = []

            scan_and_evaluate(db, mock_config)

            mock_repo.get_due_for_evaluation.assert_called_once()
            mock_repo.update_last_eval_time.assert_not_called()

    def test_scan_with_due_cases(self, mock_db, mock_config, sample_test_cases):
        """Test scan processes due cases successfully."""
        db, mock_session = mock_db

        with patch('app.scheduler.cron.TestCaseRepo') as mock_repo_class, \
             patch('app.scheduler.cron.Evaluator') as mock_evaluator_class:

            mock_repo = Mock()
            mock_repo_class.return_value = mock_repo
            mock_repo.get_due_for_evaluation.return_value = sample_test_cases

            mock_evaluator = AsyncMock()
            mock_evaluator.evaluate_test_case.return_value = 5
            mock_evaluator_class.return_value = mock_evaluator

            scan_and_evaluate(db, mock_config)

            # Verify evaluator was created for each test case
            assert mock_evaluator_class.call_count == len(sample_test_cases)
            assert mock_evaluator.evaluate_test_case.call_count == len(sample_test_cases)

            # Verify last_eval_time was updated for each case
            assert mock_repo.update_last_eval_time.call_count == len(sample_test_cases)
            mock_repo.update_last_eval_time.assert_any_call("tc-001")
            mock_repo.update_last_eval_time.assert_any_call("tc-002")

    def test_scan_handles_evaluation_error(self, mock_db, mock_config, sample_test_cases):
        """Test scan continues when one case fails."""
        db, mock_session = mock_db

        with patch('app.scheduler.cron.TestCaseRepo') as mock_repo_class, \
             patch('app.scheduler.cron.Evaluator') as mock_evaluator_class:

            mock_repo = Mock()
            mock_repo_class.return_value = mock_repo
            mock_repo.get_due_for_evaluation.return_value = sample_test_cases

            mock_evaluator = AsyncMock()
            # First call raises exception, second succeeds
            mock_evaluator.evaluate_test_case.side_effect = [
                Exception("Evaluation failed"),
                3
            ]
            mock_evaluator_class.return_value = mock_evaluator

            # Should not raise
            scan_and_evaluate(db, mock_config)

            # Both test cases should be processed
            assert mock_evaluator.evaluate_test_case.call_count == len(sample_test_cases)

            # Only successful case should have last_eval_time updated
            mock_repo.update_last_eval_time.assert_called_once_with("tc-002")

    def test_scan_with_zero_tasks_processed(self, mock_db, mock_config):
        """Test scan handles case where no tasks are processed."""
        db, mock_session = mock_db

        tc = TestCase(
            id="tc-003",
            project_name="test-project-3",
            metrics=["metric1"],
            eval_interval_seconds=3600,
            is_active=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )

        with patch('app.scheduler.cron.TestCaseRepo') as mock_repo_class, \
             patch('app.scheduler.cron.Evaluator') as mock_evaluator_class:

            mock_repo = Mock()
            mock_repo_class.return_value = mock_repo
            mock_repo.get_due_for_evaluation.return_value = [tc]

            mock_evaluator = AsyncMock()
            mock_evaluator.evaluate_test_case.return_value = 0  # No tasks processed
            mock_evaluator_class.return_value = mock_evaluator

            scan_and_evaluate(db, mock_config)

            # Should not update last_eval_time when no tasks processed
            mock_repo.update_last_eval_time.assert_not_called()

    def test_scan_uses_mock_base_url(self, mock_db, mock_config, sample_test_cases):
        """Test scan uses localhost base URL when mock is enabled."""
        db, mock_session = mock_db

        with patch('app.scheduler.cron.TestCaseRepo') as mock_repo_class, \
             patch('app.scheduler.cron.httpx.AsyncClient') as mock_http_class:

            mock_repo = Mock()
            mock_repo_class.return_value = mock_repo
            mock_repo.get_due_for_evaluation.return_value = sample_test_cases

            mock_http = AsyncMock()
            mock_http_class.return_value.__aenter__ = AsyncMock(return_value=mock_http)
            mock_http_class.return_value.__aexit__ = AsyncMock(return_value=False)

            scan_and_evaluate(db, mock_config)

            # Verify HTTP client was created with localhost URL
            mock_http_class.assert_called_once()
            call_kwargs = mock_http_class.call_args.kwargs
            assert call_kwargs['base_url'] == "http://localhost:8002"
            assert call_kwargs['timeout'] == mock_config.scheduler.request_timeout

    def test_scan_uses_eval_service_base_url(self, mock_db, mock_config_no_mock, sample_test_cases):
        """Test scan uses eval service URL when mock is disabled."""
        db, mock_session = mock_db

        with patch('app.scheduler.cron.TestCaseRepo') as mock_repo_class, \
             patch('app.scheduler.cron.httpx.AsyncClient') as mock_http_class:

            mock_repo = Mock()
            mock_repo_class.return_value = mock_repo
            mock_repo.get_due_for_evaluation.return_value = sample_test_cases

            mock_http = AsyncMock()
            mock_http_class.return_value.__aenter__ = AsyncMock(return_value=mock_http)
            mock_http_class.return_value.__aexit__ = AsyncMock(return_value=False)

            scan_and_evaluate(db, mock_config_no_mock)

            # Verify HTTP client was created with eval service URL
            call_kwargs = mock_http_class.call_args.kwargs
            assert call_kwargs['base_url'] == "http://eval-service:8001"


class TestSetupScheduler:
    """Tests for setup_scheduler function."""

    def test_setup_scheduler_creates_background_scheduler(self, mock_db, mock_config):
        """Test scheduler is created with correct configuration."""
        db, _ = mock_db

        scheduler = setup_scheduler(db, mock_config)

        assert isinstance(scheduler, BackgroundScheduler)

        # Verify job is configured
        job = scheduler.get_job('eval_scan')
        assert job is not None
        assert job.name == "Periodic evaluation scan"

        # Clean up
        if scheduler.running:
            scheduler.shutdown()

    def test_setup_scheduler_configures_interval(self, mock_db, mock_config):
        """Test scheduler job uses correct interval."""
        db, _ = mock_db
        mock_config.scheduler.scan_interval_seconds = 3600

        scheduler = setup_scheduler(db, mock_config)

        # Verify job exists and has correct interval
        assert 'eval_scan' in [j.id for j in scheduler.get_jobs()]

        job = scheduler.get_job('eval_scan')
        assert job.trigger.interval.total_seconds() == 3600

        # Clean up
        if scheduler.running:
            scheduler.shutdown()

    def test_setup_scheduler_sets_max_instances(self, mock_db, mock_config):
        """Test scheduler job has max_instances set to 1."""
        db, _ = mock_db

        scheduler = setup_scheduler(db, mock_config)

        job = scheduler.get_job('eval_scan')
        assert job.max_instances == 1

        # Clean up
        if scheduler.running:
            scheduler.shutdown()

    def test_setup_scheduler_adds_correct_args(self, mock_db, mock_config):
        """Test scheduler job is configured with correct arguments."""
        db, _ = mock_db

        scheduler = setup_scheduler(db, mock_config)

        job = scheduler.get_job('eval_scan')
        # job.args is a tuple, so compare with tuple
        assert job.args == (db, mock_config)

        # Clean up
        if scheduler.running:
            scheduler.shutdown()


class TestSchedulerIntegration:
    """Integration tests for scheduler."""

    def test_scheduler_job_is_callable(self, mock_db, mock_config):
        """Test that the scheduled job function can be called."""
        db, mock_session = mock_db

        scheduler = setup_scheduler(db, mock_config)
        job = scheduler.get_job('eval_scan')

        # Verify the job function is our scan_and_evaluate
        assert job.func == scan_and_evaluate

        # Clean up
        if scheduler.running:
            scheduler.shutdown()

    def test_scheduler_multiple_setups(self, mock_db, mock_config):
        """Test that multiple schedulers can be created independently."""
        db, _ = mock_db

        scheduler1 = setup_scheduler(db, mock_config)
        scheduler2 = setup_scheduler(db, mock_config)

        assert scheduler1 is not scheduler2
        assert scheduler1.get_job('eval_scan') is not None
        assert scheduler2.get_job('eval_scan') is not None

        # Clean up
        if scheduler1.running:
            scheduler1.shutdown()
        if scheduler2.running:
            scheduler2.shutdown()
