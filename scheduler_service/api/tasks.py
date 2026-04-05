from fastapi import APIRouter, Request, HTTPException

from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.schemas import TaskStatusResponse

router = APIRouter(prefix="/api/v1", tags=["tasks"])


@router.get("/tasks/{task_id}/status", response_model=TaskStatusResponse)
def get_task_status(task_id: str, request: Request):
    db = request.app.state.db
    with db.get_session() as session:
        repo = EvalTaskRepo(session)
        task = repo.get_by_id(task_id)
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return TaskStatusResponse.model_validate(task)
