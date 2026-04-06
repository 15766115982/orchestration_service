from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.tables import EvalResult
from app.repositories.base import BaseRepository


class EvalResultRepo(BaseRepository):

    def create(
        self,
        task_id: str,
        source_guid: str,
        metric: str,
        score: float,
        reason: str | None = None,
        details: dict | None = None,
        model_used: str | None = None,
        eval_duration_ms: int | None = None,
    ) -> EvalResult:
        result = EvalResult(
            task_id=task_id,
            source_guid=source_guid,
            metric=metric,
            score=score,
            reason=reason,
            details=details,
            model_used=model_used,
            eval_duration_ms=eval_duration_ms,
        )
        self.session.add(result)
        self.session.commit()
        self.session.refresh(result)
        return result
