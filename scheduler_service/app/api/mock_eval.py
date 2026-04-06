"""
Mock evaluation API endpoints for development and testing.

This module provides mock implementations of the evaluation service API
for local development and testing. It simulates evaluation results without
calling external LLM services, enabling rapid development and integration testing.
"""

from __future__ import annotations

import random
import time

from fastapi import APIRouter, Request

from app.schemas import EvalRequest, EvalResponse
from app.repositories.test_case_repo import TestCaseRepo
from app.repositories.source_data_repo import SourceDataRepo
from app.repositories.eval_task_repo import EvalTaskRepo
from app.repositories.eval_result_repo import EvalResultRepo

# Create API router with prefix and tags for automatic documentation
router = APIRouter(prefix="/api/v1", tags=["mock-evaluation"])

# Define supported evaluation metrics with their schemas
SUPPORTED_METRICS = [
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


@router.post(
    "/evaluate",
    response_model=EvalResponse,
    summary="Mock evaluation endpoint",
    description=("Returns a simulated evaluation score for development/testing. "
                 "The score is randomly generated between 0.5 and 1.0."),
)
async def mock_evaluate(request: EvalRequest) -> EvalResponse:
    """
    Mock evaluation endpoint for development/testing.

    Simulates the evaluation process by returning a random score
    with realistic timing and response structure. Useful for:
    - Local development without external API keys
    - Integration testing of the evaluation pipeline
    - Performance testing with controlled response times

    Args:
        request: Evaluation request containing task_id, metric, and test case data

    Returns:
        EvalResponse: Simulated evaluation result with random score
    """
    # Record start time for simulated processing duration
    start = time.time()

    # Generate random score between 0.5 and 1.0 (biased toward positive)
    # This simulates a reasonably well-performing LLM system
    score = round(random.uniform(0.5, 1.0), 4)

    # Calculate simulated duration including some randomness
    # to mimic real network and processing variability
    duration_ms = int((time.time() - start) * 1000) + random.randint(50, 200)

    return EvalResponse(
        task_id=request.task_id,
        metric=request.metric,
        score=score,
        reason=f"Mock evaluation for metric '{request.metric}': score={score}",
        details={"mock": True, "note": "This is a simulated evaluation"},
        model_used="mock-model",
        eval_duration_ms=duration_ms,
    )


@router.get(
    "/metrics",
    summary="Get supported metrics",
    description=("Returns the list of supported evaluation metrics with their "
                 "descriptions, required fields, and score ranges."),
)
async def mock_metrics() -> dict:
    """
    Return list of supported mock metrics.

    Provides metadata about available evaluation metrics including:
    - Metric name for API calls
    - Human-readable description
    - Required input fields
    - Valid score range

    Returns:
        Dictionary containing list of metric definitions
    """
    return {"metrics": SUPPORTED_METRICS}


@router.post(
    "/mock/trigger-test",
    summary="End-to-end test trigger",
    description=("Creates a complete test scenario with test case, source data, "
                 "evaluation tasks, and results. Useful for testing the entire pipeline."),
)
async def mock_trigger_test(request: Request) -> dict:
    """
    Mock trigger to test the complete DB connection and evaluation flow.

    This endpoint creates a full evaluation workflow for testing:
    1. Creates a test case with multiple metrics
    2. Generates sample source data
    3. Creates evaluation tasks for each metric/data pair
    4. Executes mock evaluations
    5. Stores results and updates task status

    Args:
        request: FastAPI request object for accessing app state (database)

    Returns:
        Dictionary with test results summary including created records
        and evaluation statistics
    """
    # Access database instance from application state
    db = request.app.state.db

    # Use session scope for transaction management
    with db.session_scope() as session:
        # Initialize repositories for data operations
        test_case_repo = TestCaseRepo(session)
        source_data_repo = SourceDataRepo(session)
        eval_task_repo = EvalTaskRepo(session)
        eval_result_repo = EvalResultRepo(session)

        # Generate unique project name using timestamp
        project_name = f"mock_test_project_{int(time.time())}"

        # Define metrics to evaluate
        metrics = ["answer_relevance", "groundedness", "context_relevance"]

        # Step 1: Create test case
        test_case = test_case_repo.create(
            project_name=project_name,
            metrics=metrics,
            eval_interval_seconds=3600,  # 1 hour interval
            data_source_config={"type": "mock", "enabled": True}
        )

        # Step 2: Create sample source data for evaluation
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

        # Store created source records for summary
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

        # Step 3 & 4: Create tasks and execute evaluations
        results_summary = []
        for source in created_sources:
            for metric in metrics:
                # Create evaluation task
                task = eval_task_repo.create(
                    source_guid=source.guid,
                    test_case_id=test_case.id,
                    metric=metric
                )

                # Execute mock evaluation
                start = time.time()
                score = round(random.uniform(0.5, 1.0), 4)
                duration_ms = int((time.time() - start) * 1000) + random.randint(50, 200)

                # Store evaluation result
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

                # Update task status to completed
                eval_task_repo.update_status(task.task_id, "completed")

                # Collect result for summary
                results_summary.append({
                    "task_id": task.task_id,
                    "source_guid": source.guid,
                    "metric": metric,
                    "score": score,
                    "duration_ms": duration_ms
                })

            # Mark source data as fully evaluated
            source_data_repo.mark_evaluated(source.guid)

        # Update test case last evaluation timestamp
        test_case_repo.update_last_eval_time(test_case.id)

    # Return comprehensive test results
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
