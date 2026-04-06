from __future__ import annotations

import pytest

from app.repositories.eval_result_repo import EvalResultRepo
from app.models.tables import TestCase, SourceData, EvalTask


def test_create_result(db_session):
    tc = TestCase(project_name="er-test", metrics=["m1"], eval_interval_seconds=3600)
    db_session.add(tc)
    db_session.flush()
    sd = SourceData(test_case_id=tc.id, user_input="Q", output="A")
    db_session.add(sd)
    db_session.flush()
    task = EvalTask(source_guid=sd.guid, test_case_id=tc.id, metric="m1")
    db_session.add(task)
    db_session.flush()

    repo = EvalResultRepo(db_session)
    result = repo.create(
        task_id=task.task_id,
        source_guid=sd.guid,
        metric="m1",
        score=0.92,
        reason="Highly relevant",
        model_used="claude-sonnet-4",
        eval_duration_ms=1500,
    )
    assert result.score == pytest.approx(0.92)
    assert result.id is not None
