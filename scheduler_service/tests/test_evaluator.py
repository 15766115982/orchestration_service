import pytest
import httpx
import asyncio
import json

from scheduler_service.models.tables import TestCase, SourceData
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.http_client.eval_client import EvalClient
from scheduler_service.scheduler.evaluator import Evaluator


def _make_mock_client():
    """Create a mock HTTP client that always returns a valid eval response."""

    async def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        return httpx.Response(
            200,
            json={
                "task_id": body["task_id"],
                "metric": body["metric"],
                "score": 0.85,
                "reason": "Mock result",
                "model_used": "mock",
                "eval_duration_ms": 100,
            },
        )

    transport = httpx.MockTransport(handler)
    http_client = httpx.AsyncClient(transport=transport, base_url="http://mock")
    eval_client = EvalClient(http_client=http_client, retry_attempts=1, retry_delay=0)
    return http_client, eval_client


def test_evaluate_test_case(db_session):
    tc = TestCase(
        project_name="eval-test",
        metrics=["answer_relevance", "groundedness"],
        eval_interval_seconds=3600,
    )
    db_session.add(tc)
    db_session.flush()

    sd_repo = SourceDataRepo(db_session)
    sd_repo.create(test_case_id=tc.id, user_input="What is AI?", output="AI is...")
    sd_repo.create(test_case_id=tc.id, user_input="What is ML?", output="ML is...")

    http_client, eval_client = _make_mock_client()

    evaluator = Evaluator(
        session=db_session,
        eval_client=eval_client,
        max_concurrent=5,
        batch_size=100,
    )

    async def run():
        async with http_client:
            return await evaluator.evaluate_test_case(tc)

    count = asyncio.run(run())

    # 2 source data items x 2 metrics = 4 tasks
    assert count == 4

    # Verify source data is marked evaluated
    remaining = sd_repo.get_unevaluated(tc.id, limit=10)
    assert len(remaining) == 0


def test_evaluate_test_case_no_data(db_session):
    tc = TestCase(
        project_name="eval-empty",
        metrics=["m1"],
        eval_interval_seconds=3600,
    )
    db_session.add(tc)
    db_session.flush()

    http_client, eval_client = _make_mock_client()
    evaluator = Evaluator(
        session=db_session,
        eval_client=eval_client,
        max_concurrent=5,
        batch_size=100,
    )

    async def run():
        async with http_client:
            return await evaluator.evaluate_test_case(tc)

    count = asyncio.run(run())
    assert count == 0
