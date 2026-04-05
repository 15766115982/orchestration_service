import random
import time

from fastapi import APIRouter

from scheduler_service.schemas import EvalRequest, EvalResponse

router = APIRouter()


@router.post("/api/v1/evaluate", response_model=EvalResponse)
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


@router.get("/api/v1/metrics")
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
