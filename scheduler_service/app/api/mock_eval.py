from __future__ import annotations

import random
import time

from fastapi import APIRouter, Request

from app.schemas import EvalRequest, EvalResponse
from app.repositories.test_case_repo import TestCaseRepo
from app.repositories.source_data_repo import SourceDataRepo
from app.repositories.eval_task_repo import EvalTaskRepo
from app.repositories.eval_result_repo import EvalResultRepo

router = APIRouter(prefix="/api/v1", tags=["mock-evaluation"])


@router.post("/evaluate", response_model=EvalResponse)
async def mock_evaluate(request: EvalRequest) -> EvalResponse:
    """Mock evaluation endpoint for development/testing.
    Returns a random score between 0.5 and 1.0.
    """
    start = time.time()
    score = round(random.uniform(0.5, 1.0), 4)
    duration_ms = int((time.time() - start) * 1000) + random.randint(50, 200)

    return EvalResponse(
        task_id=request.task_id,
        metric=request.metric,
        score=score,
        reason=f"Mock evaluation for metric '{request.metric}': score={score}",
        details={"mock": True},
        model_used="mock-model",
        eval_duration_ms=duration_ms,
    )


@router.get("/metrics")
async def mock_metrics():
    """Return list of supported mock metrics."""
    return {
        "metrics": [
            {
                "name": "answer_relevance",
                "description": "Evaluates answer relevance to the question",
                "required_fields": ["user_input", "output"],
                "score_range": [0, 1],
            },
            {
                "name": "groundedness",
                "description": "Evaluates if the answer is grounded in context",
                "required_fields": ["user_input", "output", "context"],
                "score_range": [0, 1],
            },
            {
                "name": "context_relevance",
                "description": "Evaluates context relevance",
                "required_fields": ["user_input", "context"],
                "score_range": [0, 1],
            },
        ]
    }


@router.post("/mock/trigger-test")
async def mock_trigger_test(request: Request):
    """
    Mock trigger to test DB connection and full evaluation flow.
    Creates a test case, source data, executes evaluation, and stores results.
    """
    db = request.app.state.db

    with db.session_scope() as session:
        test_case_repo = TestCaseRepo(session)
        source_data_repo = SourceDataRepo(session)
        eval_task_repo = EvalTaskRepo(session)
        eval_result_repo = EvalResultRepo(session)

        # Create or get test case
        project_name = f"mock_test_project_{int(time.time())}"
        metrics = ["answer_relevance", "groundedness", "context_relevance"]

        test_case = test_case_repo.create(
            project_name=project_name,
            metrics=metrics,
            eval_interval_seconds=3600,
            data_source_config={"type": "mock", "enabled": True}
        )

        # Create sample source data
        sample_data = [
            {
                "user_input": "What is the capital of France?",
                "output": "The capital of France is Paris.",
                "context": {"country": "France", "topic": "geography"},
            },
            {
                "user_input": "How does photosynthesis work?",
                "output": "Photosynthesis is the process by which plants convert light energy into chemical energy.",
                "context": {"subject": "biology", "topic": "plant science"},
            },
            {
                "user_input": "What is machine learning?",
                "output": "Machine learning is a subset of AI that enables systems to learn from data.",
                "context": {"field": "computer science", "topic": "AI"},
            },
        ]

        created_sources = []
        for data in sample_data:
            source = source_data_repo.create(
                test_case_id=test_case.id,
                user_input=data["user_input"],
                output=data["output"],
                context=data["context"],
                metadata={"mock": True, "created_by": "mock_trigger"}
            )
            created_sources.append(source)

        # Create eval tasks and execute evaluations
        results_summary = []
        for source in created_sources:
            for metric in metrics:
                # Create eval task
                task = eval_task_repo.create(
                    source_guid=source.guid,
                    test_case_id=test_case.id,
                    metric=metric
                )

                # Execute mock evaluation
                start = time.time()
                score = round(random.uniform(0.5, 1.0), 4)
                duration_ms = int((time.time() - start) * 1000) + random.randint(50, 200)

                # Store eval result
                result = eval_result_repo.create(
                    task_id=task.task_id,
                    source_guid=source.guid,
                    metric=metric,
                    score=score,
                    reason=f"Mock evaluation for metric '{metric}': score={score}",
                    details={"mock": True, "test_mode": True},
                    model_used="mock-model-v1",
                    eval_duration_ms=duration_ms
                )

                # Update task status
                eval_task_repo.update_status(task.task_id, "completed")

                results_summary.append({
                    "task_id": task.task_id,
                    "source_guid": source.guid,
                    "metric": metric,
                    "score": score,
                    "duration_ms": duration_ms
                })

            # Mark source as evaluated
            source_data_repo.mark_evaluated(source.guid)

        # Update test case last eval time
        test_case_repo.update_last_eval_time(test_case.id)

    return {
        "message": "Mock evaluation test completed successfully",
        "test_case_id": test_case.id,
        "project_name": project_name,
        "sources_created": len(created_sources),
        "tasks_executed": len(results_summary),
        "results": results_summary,
        "database": "MySQL - eval_system",
        "status": "success"
    }
