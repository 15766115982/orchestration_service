from __future__ import annotations

import pytest

from app.repositories.eval_task_repo import EvalTaskRepo
from app.models.tables import TestCase, SourceData


def test_create_and_get(db_session):
    tc = TestCase(project_name="et-test", metrics=["m1"], eval_interval_seconds=3600)
    db_session.add(tc)
    db_session.flush()
    sd = SourceData(test_case_id=tc.id, user_input="Q", output="A")
    db_session.add(sd)
    db_session.flush()

    repo = EvalTaskRepo(db_session)
    task = repo.create(source_guid=sd.guid, test_case_id=tc.id, metric="m1")
    assert task.status == "pending"

    found = repo.get_by_id(task.task_id)
    assert found is not None
    assert found.metric == "m1"


def test_update_status(db_session):
    tc = TestCase(project_name="et-status", metrics=["m1"], eval_interval_seconds=3600)
    db_session.add(tc)
    db_session.flush()
    sd = SourceData(test_case_id=tc.id, user_input="Q", output="A")
    db_session.add(sd)
    db_session.flush()

    repo = EvalTaskRepo(db_session)
    task = repo.create(source_guid=sd.guid, test_case_id=tc.id, metric="m1")
    repo.update_status(task.task_id, "completed")

    updated = repo.get_by_id(task.task_id)
    assert updated.status == "completed"
    assert updated.completed_at is not None


def test_all_metrics_completed(db_session):
    tc = TestCase(project_name="et-all", metrics=["m1", "m2"], eval_interval_seconds=3600)
    db_session.add(tc)
    db_session.flush()
    sd = SourceData(test_case_id=tc.id, user_input="Q", output="A")
    db_session.add(sd)
    db_session.flush()

    repo = EvalTaskRepo(db_session)
    t1 = repo.create(source_guid=sd.guid, test_case_id=tc.id, metric="m1")
    t2 = repo.create(source_guid=sd.guid, test_case_id=tc.id, metric="m2")

    assert repo.all_metrics_completed(sd.guid) is False

    repo.update_status(t1.task_id, "completed")
    assert repo.all_metrics_completed(sd.guid) is False

    repo.update_status(t2.task_id, "completed")
    assert repo.all_metrics_completed(sd.guid) is True
