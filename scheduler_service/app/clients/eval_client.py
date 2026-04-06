"""
HTTP client for the external evaluation service.

This module provides the EvalClient class for communicating with the
evaluation service API. It handles HTTP requests with retry logic for
resilience against transient failures.
"""

from __future__ import annotations

import asyncio
import logging

import httpx

from app.schemas import EvalRequest, EvalResponse

# Module-level logger for client operations
logger = logging.getLogger(__name__)


class EvalClient:
    """
    HTTP client for evaluation service API.

    This client handles communication with the external evaluation service,
    including request serialization, response parsing, and retry logic
    for handling transient failures.

    Attributes:
        http_client: Configured httpx.AsyncClient instance
        retry_attempts: Maximum number of retry attempts
        retry_delay: Delay between retry attempts in seconds

    Example:
        >>> async with httpx.AsyncClient(base_url="http://eval-service:8001") as http:
        ...     client = EvalClient(http, retry_attempts=3)
        ...     result = await client.evaluate(request)
    """

    def __init__(
        self,
        http_client: httpx.AsyncClient,
        retry_attempts: int = 3,
        retry_delay: float = 5.0,
    ):
        """
        Initialize the evaluation client.

        Args:
            http_client: Configured httpx.AsyncClient (should have base_url set)
            retry_attempts: Maximum number of retry attempts for failed requests
            retry_delay: Delay in seconds between retry attempts
        """
        self.http_client = http_client
        self.retry_attempts = retry_attempts
        self.retry_delay = retry_delay

    async def evaluate(self, request: EvalRequest) -> EvalResponse:
        """
        Call the evaluation service with retries.

        Sends an evaluation request to the external service and returns
        the parsed response. Implements exponential backoff retry logic
        for handling transient failures.

        Args:
            request: Evaluation request containing task_id, metric, and test data

        Returns:
            EvalResponse with score, reasoning, and execution details

        Raises:
            RuntimeError: If all retry attempts fail

        Retry Logic:
            - Retries on HTTP errors (non-2xx status codes)
            - Retries on network errors (RequestError)
            - Waits retry_delay seconds between attempts
            - Preserves last error for debugging
        """
        last_error: Exception | None = None

        for attempt in range(1, self.retry_attempts + 1):
            try:
                # Send POST request to evaluation endpoint
                response = await self.http_client.post(
                    "/api/v1/evaluate",
                    json=request.model_dump(by_alias=True),
                )

                # Check for successful response
                if response.status_code == 200:
                    return EvalResponse(**response.json())

                # Log warning for non-success status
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
                # Log network/request errors
                logger.warning(
                    "Request error on attempt %d/%d for task %s: %s",
                    attempt,
                    self.retry_attempts,
                    request.task_id,
                    str(e),
                )
                last_error = e

            # Wait before retry (except on final attempt)
            if attempt < self.retry_attempts:
                await asyncio.sleep(self.retry_delay)

        # All retries exhausted - raise comprehensive error
        raise RuntimeError(
            f"Evaluation for task {request.task_id} failed after "
            f"{self.retry_attempts} attempts: {last_error}"
        )
