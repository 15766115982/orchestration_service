"""
Scheduled evaluation jobs using APScheduler.

This module manages the periodic execution of evaluation scans. It sets up
a background scheduler that periodically checks for test cases due for
evaluation and triggers the evaluation workflow.
"""

from __future__ import annotations

import asyncio
import logging

import httpx
from apscheduler.schedulers.background import BackgroundScheduler

from app.utils.config import AppConfig
from app.database import Database
from app.repositories.test_case_repo import TestCaseRepo
from app.clients.eval_client import EvalClient
from app.scheduler.evaluator import Evaluator

# Module-level logger for scheduler operations
logger = logging.getLogger(__name__)


def scan_and_evaluate(db: Database, config: AppConfig):
    """
    Scheduled job: Scan for due test cases and run evaluations.

    This function is called periodically by the APScheduler. It:
    1. Queries for test cases due for evaluation
    2. For each due test case, fetches unevaluated source data
    3. Creates and executes evaluation tasks using the Evaluator
    4. Updates last_eval_time for processed test cases

    Args:
        db: Database instance for session management
        config: Application configuration

    Note:
        This function runs synchronously in the scheduler thread but
        uses asyncio.run() to execute async evaluation operations.
    """
    logger.info("Starting scheduled evaluation scan...")

    # Use session context manager for proper cleanup
    with db.get_session() as session:
        # Initialize repository for test case queries
        repo = TestCaseRepo(session)

        # Query all test cases due for evaluation
        due_cases = repo.get_due_for_evaluation()

        if not due_cases:
            logger.info("No test cases due for evaluation.")
            return

        logger.info("Found %d test cases due for evaluation.", len(due_cases))

        # Determine evaluation service URL based on configuration
        if config.mock_eval.enabled:
            # Use local service for mock evaluations
            base_url = f"http://localhost:{config.service.port}"
        else:
            # Use configured external evaluation service
            base_url = config.evaluation_service.base_url

        async def _run():
            """
            Async evaluation execution for all due test cases.

            Creates an HTTP client with configured timeout and processes
            each test case through the Evaluator.
            """
            async with httpx.AsyncClient(
                base_url=base_url,
                timeout=config.scheduler.request_timeout,
            ) as http_client:
                # Initialize evaluation client with retry configuration
                eval_client = EvalClient(
                    http_client=http_client,
                    retry_attempts=config.evaluation_service.retry_attempts,
                    retry_delay=config.evaluation_service.retry_delay_seconds,
                )

                # Process each due test case
                for tc in due_cases:
                    try:
                        # Create evaluator with batch processing config
                        evaluator = Evaluator(
                            session=session,
                            eval_client=eval_client,
                            max_concurrent=config.scheduler.max_concurrent_requests,
                            batch_size=config.scheduler.batch_size,
                        )

                        # Execute evaluation for this test case
                        count = await evaluator.evaluate_test_case(tc)

                        # Update timestamp if any items were processed
                        if count > 0:
                            repo.update_last_eval_time(tc.id)

                        logger.info(
                            "Completed evaluation for '%s': %d tasks processed.",
                            tc.project_name,
                            count,
                        )
                    except Exception:
                        # Log error but continue with other test cases
                        logger.exception(
                            "Failed evaluation for test case '%s'", tc.project_name
                        )

        # Run async evaluation in the synchronous scheduler context
        asyncio.run(_run())

    logger.info("Evaluation scan completed.")


def setup_scheduler(db: Database, config: AppConfig) -> BackgroundScheduler:
    """
    Create and configure the BackgroundScheduler.

    Sets up APScheduler with a periodic job for evaluation scans.
    The scheduler runs in a background thread and executes scans
    at configured intervals.

    Args:
        db: Database instance for the scheduled job
        config: Application configuration containing scan interval

    Returns:
        Configured BackgroundScheduler instance (not started)

    Example:
        >>> scheduler = setup_scheduler(db, config)
        >>> scheduler.start()
        >>> # Later...
        >>> scheduler.shutdown(wait=False)
    """
    # Create scheduler instance
    scheduler = BackgroundScheduler()

    # Add periodic evaluation scan job
    scheduler.add_job(
        scan_and_evaluate,           # Function to execute
        "interval",                   # Trigger type
        seconds=config.scheduler.scan_interval_seconds,
        args=[db, config],           # Arguments passed to function
        id="eval_scan",              # Unique job identifier
        name="Periodic evaluation scan",
        max_instances=1,             # Prevent concurrent executions
    )

    return scheduler
