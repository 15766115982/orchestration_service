"""
Evaluation trigger API endpoints.

This module provides endpoints for manually triggering evaluation workflows
for specific test cases, including async processing and external service calls.
"""

from __future__ import annotations

import asyncio
import logging

import httpx
from fastapi import APIRouter, Request, HTTPException

from app.repositories.test_case_repo import TestCaseRepo
from app.clients.eval_client import EvalClient
from app.scheduler.evaluator import Evaluator
from app.schemas import TriggerEvaluationRequest, TriggerEvaluationResponse

# Configure module-level logger
logger = logging.getLogger(__name__)

# Create API router with prefix and tags for automatic documentation
router = APIRouter(prefix="/api/v1", tags=["triggers"])


@router.post(
    "/trigger-evaluation",
    response_model=TriggerEvaluationResponse,
    summary="Trigger evaluation manually",
    description=("Manually trigger evaluation for a specific test case. "
                 "This will immediately process all pending source data for the test case, "
                 "bypassing the scheduled scan interval."),
)
async def trigger_evaluation(
    body: TriggerEvaluationRequest,
    request: Request,
) -> TriggerEvaluationResponse:
    """
    Manually trigger evaluation for a test case.

    This endpoint allows immediate evaluation of a test case without waiting
    for the scheduled cron job. It fetches unevaluated source data, creates
    evaluation tasks, and processes them through the external evaluation service.

    Args:
        body: Request containing the test_case_id to evaluate
        request: FastAPI request object for accessing app state (config, db)

    Returns:
        TriggerEvaluationResponse: Result with count of items queued for evaluation

    Raises:
        HTTPException: 404 if test case not found
        HTTPException: 500 if evaluation fails
    """
    # Access application configuration and database from app state
    config = request.app.state.config
    db = request.app.state.db

    # Use database session scope for proper transaction management
    with db.get_session() as session:
        # Query test case repository to verify existence
        repo = TestCaseRepo(session)
        tc = repo.get_by_id(body.test_case_id)
        if tc is None:
            raise HTTPException(
                status_code=404,
                detail=f"Test case '{body.test_case_id}' not found"
            )

        # Determine evaluation service URL based on mock configuration
        # When mock is enabled, use the local service itself as the evaluator
        if config.mock_eval.enabled:
            base_url = f"http://localhost:{config.service.port}"
        else:
            base_url = config.evaluation_service.base_url

        # Create async HTTP client with configured timeout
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
            # Create evaluator instance with batch processing configuration
            evaluator = Evaluator(
                session=session,
                eval_client=eval_client,
                max_concurrent=config.scheduler.max_concurrent_requests,
                batch_size=config.scheduler.batch_size,
            )
            # Execute evaluation workflow for the test case
            count = await evaluator.evaluate_test_case(tc)

        # Update last evaluation timestamp for the test case
        repo.update_last_eval_time(tc.id)

    # Return success response with evaluation statistics
    return TriggerEvaluationResponse(
        message="Evaluation triggered successfully",
        test_case_id=body.test_case_id,
        items_queued=count,
    )
