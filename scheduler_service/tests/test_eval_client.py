from __future__ import annotations

import pytest
import httpx
import asyncio

from app.clients.eval_client import EvalClient
from app.schemas import EvalRequest, EvalTestCasePayload, EvalResponse


def test_call_evaluate_success():
    """Test eval client with a mock transport that returns a valid response."""

    async def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "task_id": "task-1",
                "metric": "answer_relevance",
                "score": 0.9,
                "reason": "Good answer",
                "model_used": "mock-model",
                "eval_duration_ms": 100,
            },
        )

    async def run():
        transport = httpx.MockTransport(mock_handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            client = EvalClient(http_client=http, retry_attempts=1, retry_delay=0)
            req = EvalRequest(
                task_id="task-1",
                metric="answer_relevance",
                test_case=EvalTestCasePayload(
                    guid="guid-1", user_input="Q", output="A"
                ),
            )
            result = await client.evaluate(req)
            assert isinstance(result, EvalResponse)
            assert result.score == pytest.approx(0.9)

    asyncio.run(run())


def test_call_evaluate_retry_on_failure():
    """Test that client retries on HTTP errors."""
    call_count = 0

    async def flaky_handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count < 3:
            return httpx.Response(500, json={"error": "internal"})
        return httpx.Response(
            200,
            json={
                "task_id": "task-2",
                "metric": "m1",
                "score": 0.8,
                "reason": "ok",
                "model_used": "mock-model",
                "eval_duration_ms": 50,
            },
        )

    async def run():
        nonlocal call_count
        transport = httpx.MockTransport(flaky_handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            client = EvalClient(http_client=http, retry_attempts=3, retry_delay=0)
            req = EvalRequest(
                task_id="task-2",
                metric="m1",
                test_case=EvalTestCasePayload(guid="g2", user_input="Q", output="A"),
            )
            result = await client.evaluate(req)
            assert result.score == pytest.approx(0.8)
            assert call_count == 3

    asyncio.run(run())


def test_call_evaluate_all_retries_exhausted():
    """Test that client raises after all retries fail."""

    async def fail_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, json={"error": "always fails"})

    async def run():
        transport = httpx.MockTransport(fail_handler)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:
            client = EvalClient(http_client=http, retry_attempts=2, retry_delay=0)
            req = EvalRequest(
                task_id="task-3",
                metric="m1",
                test_case=EvalTestCasePayload(guid="g3", user_input="Q", output="A"),
            )
            with pytest.raises(RuntimeError, match="failed after"):
                await client.evaluate(req)

    asyncio.run(run())
