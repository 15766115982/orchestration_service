from __future__ import annotations

import asyncio
import logging

import httpx

from app.schemas import EvalRequest, EvalResponse

logger = logging.getLogger(__name__)


class EvalClient:
    def __init__(
        self,
        http_client: httpx.AsyncClient,
        retry_attempts: int = 3,
        retry_delay: float = 5.0,
    ):
        self.http_client = http_client
        self.retry_attempts = retry_attempts
        self.retry_delay = retry_delay

    async def evaluate(self, request: EvalRequest) -> EvalResponse:
        """Call the evaluation service with retries."""
        last_error: Exception | None = None

        for attempt in range(1, self.retry_attempts + 1):
            try:
                response = await self.http_client.post(
                    "/api/v1/evaluate",
                    json=request.model_dump(by_alias=True),
                )
                if response.status_code == 200:
                    return EvalResponse(**response.json())

                logger.warning(
                    "Eval service returned %d on attempt %d/%d for task %s",
                    response.status_code,
                    attempt,
                    self.retry_attempts,
                    request.task_id,
                )
                last_error = RuntimeError(
                    f"HTTP {response.status_code}: {response.text}"
                )
            except httpx.RequestError as e:
                logger.warning(
                    "Request error on attempt %d/%d for task %s: %s",
                    attempt,
                    self.retry_attempts,
                    request.task_id,
                    str(e),
                )
                last_error = e

            if attempt < self.retry_attempts:
                await asyncio.sleep(self.retry_delay)

        raise RuntimeError(
            f"Evaluation for task {request.task_id} failed after "
            f"{self.retry_attempts} attempts: {last_error}"
        )
