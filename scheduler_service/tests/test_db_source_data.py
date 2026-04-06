from __future__ import annotations

from app.repositories.source_data_repo import SourceDataRepo
from app.models.tables import TestCase


def test_get_unevaluated(db_session):
    tc = TestCase(project_name="sd-test", metrics=["m1"], eval_interval_seconds=3600)
    db_session.add(tc)
    db_session.flush()

    repo = SourceDataRepo(db_session)
    repo.create(test_case_id=tc.id, user_input="Q1", output="A1")
    repo.create(test_case_id=tc.id, user_input="Q2", output="A2")

    items = repo.get_unevaluated(test_case_id=tc.id, limit=10)
    assert len(items) == 2
    assert all(not item.is_evaluated for item in items)


def test_mark_evaluated(db_session):
    tc = TestCase(project_name="sd-mark", metrics=["m1"], eval_interval_seconds=3600)
    db_session.add(tc)
    db_session.flush()

    repo = SourceDataRepo(db_session)
    sd = repo.create(test_case_id=tc.id, user_input="Q", output="A")
    repo.mark_evaluated(sd.guid)

    items = repo.get_unevaluated(test_case_id=tc.id, limit=10)
    assert len(items) == 0
