from __future__ import annotations

import pytest

from app.repositories.test_case_repo import TestCaseRepo


def test_create_test_case(db_session):
    repo = TestCaseRepo(db_session)
    tc = repo.create(
        project_name="my-chatbot",
        metrics=["answer_relevance", "groundedness"],
        eval_interval_seconds=86400,
        data_source_config={"query": "SELECT *"},
    )
    assert tc.project_name == "my-chatbot"
    assert tc.id is not None


def test_create_duplicate_project_name_raises(db_session):
    repo = TestCaseRepo(db_session)
    repo.create(project_name="dup-project", metrics=["m1"], eval_interval_seconds=3600)
    with pytest.raises(ValueError, match="already exists"):
        repo.create(project_name="dup-project", metrics=["m2"], eval_interval_seconds=3600)


def test_get_by_id(db_session):
    repo = TestCaseRepo(db_session)
    tc = repo.create(project_name="get-test", metrics=["m1"], eval_interval_seconds=3600)
    found = repo.get_by_id(tc.id)
    assert found is not None
    assert found.project_name == "get-test"


def test_get_by_id_not_found(db_session):
    repo = TestCaseRepo(db_session)
    found = repo.get_by_id("nonexistent-id")
    assert found is None


def test_list_active(db_session):
    repo = TestCaseRepo(db_session)
    repo.create(project_name="active-1", metrics=["m1"], eval_interval_seconds=3600)
    tc2 = repo.create(project_name="inactive-1", metrics=["m1"], eval_interval_seconds=3600)
    tc2.is_active = False
    db_session.commit()

    active, total = repo.list_test_cases(is_active=True, page=1, page_size=20)
    assert total == 1  # Only one active test case
    names = [tc.project_name for tc in active]
    assert "active-1" in names
    assert "inactive-1" not in names


def test_update(db_session):
    repo = TestCaseRepo(db_session)
    tc = repo.create(project_name="update-test", metrics=["m1"], eval_interval_seconds=3600)
    updated = repo.update(
        test_case_id=tc.id,
        project_name="update-test",
        metrics=["m1", "m2"],
        eval_interval_seconds=7200,
    )
    assert updated.metrics == ["m1", "m2"]
    assert updated.eval_interval_seconds == 7200


def test_update_project_name_conflict(db_session):
    repo = TestCaseRepo(db_session)
    repo.create(project_name="existing-name", metrics=["m1"], eval_interval_seconds=3600)
    tc2 = repo.create(project_name="other-name", metrics=["m1"], eval_interval_seconds=3600)
    with pytest.raises(ValueError, match="already exists"):
        repo.update(test_case_id=tc2.id, project_name="existing-name")


def test_get_due_for_evaluation(db_session):
    repo = TestCaseRepo(db_session)
    tc = repo.create(
        project_name="due-test", metrics=["m1"], eval_interval_seconds=1
    )
    due = repo.get_due_for_evaluation()
    ids = [t.id for t in due]
    assert tc.id in ids
