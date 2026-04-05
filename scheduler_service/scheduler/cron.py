import asyncio
import logging

import httpx
from apscheduler.schedulers.background import BackgroundScheduler

from scheduler_service.config import AppConfig
from scheduler_service.db.connection import Database
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.http_client.eval_client import EvalClient
from scheduler_service.scheduler.evaluator import Evaluator

logger = logging.getLogger(__name__)


def scan_and_evaluate(db: Database, config: AppConfig):
    """Scan for due test cases and run evaluations."""
    logger.info("Starting scheduled evaluation scan...")

    with db.get_session() as session:
        repo = TestCaseRepo(session)
        due_cases = repo.get_due_for_evaluation()

        if not due_cases:
            logger.info("No test cases due for evaluation.")
            return

        logger.info("Found %d test cases due for evaluation.", len(due_cases))

        if config.mock_eval.enabled:
            base_url = f"http://localhost:{config.service.port}"
        else:
            base_url = config.evaluation_service.base_url

        async def _run():
            async with httpx.AsyncClient(
                base_url=base_url,
                timeout=config.scheduler.request_timeout,
            ) as http_client:
                eval_client = EvalClient(
                    http_client=http_client,
                    retry_attempts=config.evaluation_service.retry_attempts,
                    retry_delay=config.evaluation_service.retry_delay_seconds,
                )

                for tc in due_cases:
                    try:
                        evaluator = Evaluator(
                            session=session,
                            eval_client=eval_client,
                            max_concurrent=config.scheduler.max_concurrent_requests,
                            batch_size=config.scheduler.batch_size,
                        )
                        count = await evaluator.evaluate_test_case(tc)
                        if count > 0:
                            repo.update_last_eval_time(tc.id)
                        logger.info(
                            "Completed evaluation for '%s': %d tasks processed.",
                            tc.project_name,
                            count,
                        )
                    except Exception:
                        logger.exception(
                            "Failed evaluation for test case '%s'", tc.project_name
                        )

        asyncio.run(_run())

    logger.info("Evaluation scan completed.")


def setup_scheduler(db: Database, config: AppConfig) -> BackgroundScheduler:
    """Create and configure the BackgroundScheduler."""
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        scan_and_evaluate,
        "interval",
        seconds=config.scheduler.scan_interval_seconds,
        args=[db, config],
        id="eval_scan",
        name="Periodic evaluation scan",
        max_instances=1,
    )
    return scheduler
