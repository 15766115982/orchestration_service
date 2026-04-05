import asyncio
import logging

import httpx
from fastapi import APIRouter, Request, HTTPException

from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.http_client.eval_client import EvalClient
from scheduler_service.scheduler.evaluator import Evaluator
from scheduler_service.schemas import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
    TaskStatusResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["evaluation"])


@router.post("/trigger-evaluation", response_model=TriggerEvaluationResponse)
async def trigger_evaluation(body: TriggerEvaluationRequest, request: Request):
    config = request.app.state.config
    db = request.app.state.db

    with db.get_session() as session:
        repo = TestCaseRepo(session)
        tc = repo.get_by_id(body.test_case_id)
        if tc is None:
            raise HTTPException(status_code=404, detail="Test case not found")

        if config.mock_eval.enabled:
            base_url = f"http://localhost:{config.service.port}"
        else:
            base_url = config.evaluation_service.base_url

        async with httpx.AsyncClient(
            base_url=base_url,
            timeout=config.scheduler.request_timeout,
        ) as http_client:
            eval_client = EvalClient(
                http_client=http_client,
                retry_attempts=config.evaluation_service.retry_attempts,
                retry_delay=config.evaluation_service.retry_delay_seconds,
            )
            evaluator = Evaluator(
                session=session,
                eval_client=eval_client,
                max_concurrent=config.scheduler.max_concurrent_requests,
                batch_size=config.scheduler.batch_size,
            )
            count = await evaluator.evaluate_test_case(tc)

        repo.update_last_eval_time(tc.id)

    return TriggerEvaluationResponse(
        message="Evaluation triggered successfully",
        test_case_id=body.test_case_id,
        items_queued=count,
    )


@router.get("/tasks/{task_id}/status", response_model=TaskStatusResponse)
def get_task_status(task_id: str, request: Request):
    db = request.app.state.db
    with db.get_session() as session:
        repo = EvalTaskRepo(session)
        task = repo.get_by_id(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return TaskStatusResponse.model_validate(task)
