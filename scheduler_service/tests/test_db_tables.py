from __future__ import annotations

import pytest
from sqlalchemy import select

from app.models.tables import TestCase, SourceData, EvalTask, EvalResult


def test_create_test_case(db_session):
    tc = TestCase(
        project_name="test-project",
        metrics=["answer_relevance"],
        eval_interval_seconds=3600,
    )
    db_session.add(tc)
    db_session.commit()

    result = db_session.execute(
        select(TestCase).where(TestCase.project_name == "test-project")
    )
    row = result.scalar_one()
    assert row.project_name == "test-project"
    assert row.metrics == ["answer_relevance"]
    assert row.is_active is True


def test_create_source_data(db_session):
    tc = TestCase(
        project_name="test-project-sd",
        metrics=["answer_relevance"],
        eval_interval_seconds=3600,
    )
    db_session.add(tc)
    db_session.flush()

    sd = SourceData(
        test_case_id=tc.id,
        user_input="What is ML?",
        output="ML is...",
    )
    db_session.add(sd)
    db_session.commit()

    result = db_session.execute(
        select(SourceData).where(SourceData.test_case_id == tc.id)
    )
    row = result.scalar_one()
    assert row.user_input == "What is ML?"
    assert row.is_evaluated is False


def test_create_eval_task_and_result(db_session):
    tc = TestCase(
        project_name="test-project-et",
        metrics=["groundedness"],
        eval_interval_seconds=3600,
    )
    db_session.add(tc)
    db_session.flush()

    sd = SourceData(
        test_case_id=tc.id,
        user_input="Hello",
        output="Hi there",
    )
    db_session.add(sd)
    db_session.flush()

    task = EvalTask(
        source_guid=sd.guid,
        test_case_id=tc.id,
        metric="groundedness",
    )
    db_session.add(task)
    db_session.flush()

    result = EvalResult(
        task_id=task.task_id,
        source_guid=sd.guid,
        metric="groundedness",
        score=0.85,
        reason="Well grounded",
    )
    db_session.add(result)
    db_session.commit()

    row = db_session.execute(
        select(EvalResult).where(EvalResult.task_id == task.task_id)
    )
    r = row.scalar_one()
    assert r.score == pytest.approx(0.85)
    assert r.reason == "Well grounded"
