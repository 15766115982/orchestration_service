from __future__ import annotations

import pytest

from app.core.test_case_service import TestCaseService
from app.schemas.test_case import TestCaseCreate, TestCaseUpdate


def test_create_test_case(db_session):
    service = TestCaseService(db_session)
    data = TestCaseCreate(
        project_name="my-chatbot",
        metrics=["answer_relevance", "groundedness"],
        eval_interval_seconds=86400,
        data_source_config={"query": "SELECT * FROM data"},
    )
    tc = service.create_test_case(data)

    assert tc.id is not None
    assert tc.project_name == "my-chatbot"
    assert tc.metrics == ["answer_relevance", "groundedness"]
    assert tc.eval_interval_seconds == 86400
    assert tc.data_source_config == {"query": "SELECT * FROM data"}
    assert tc.is_active is True


def test_create_test_case_duplicate_project_raises(db_session):
    service = TestCaseService(db_session)
    data1 = TestCaseCreate(
        project_name="duplicate-project",
        metrics=["metric1"],
        eval_interval_seconds=3600,
    )
    service.create_test_case(data1)

    data2 = TestCaseCreate(
        project_name="duplicate-project",
        metrics=["metric2"],
        eval_interval_seconds=7200,
    )
    with pytest.raises(ValueError, match="already exists"):
        service.create_test_case(data2)


def test_get_test_case(db_session):
    service = TestCaseService(db_session)
    data = TestCaseCreate(
        project_name="get-test",
        metrics=["metric1"],
        eval_interval_seconds=3600,
    )
    created = service.create_test_case(data)

    found = service.get_test_case(created.id)
    assert found is not None
    assert found.id == created.id
    assert found.project_name == "get-test"


def test_get_test_case_not_found(db_session):
    service = TestCaseService(db_session)
    found = service.get_test_case("nonexistent-id")
    assert found is None


def test_list_test_cases(db_session):
    service = TestCaseService(db_session)

    # Create multiple test cases
    data1 = TestCaseCreate(
        project_name="project-1",
        metrics=["m1"],
        eval_interval_seconds=3600,
    )
    data2 = TestCaseCreate(
        project_name="project-2",
        metrics=["m2"],
        eval_interval_seconds=7200,
    )
    service.create_test_case(data1)
    service.create_test_case(data2)

    # List all test cases
    all_cases, total = service.list_test_cases()
    assert total >= 2
    project_names = [tc.project_name for tc in all_cases]
    assert "project-1" in project_names
    assert "project-2" in project_names


def test_list_test_cases_filter_by_active(db_session):
    service = TestCaseService(db_session)

    # Create active test case
    data1 = TestCaseCreate(
        project_name="active-project",
        metrics=["m1"],
        eval_interval_seconds=3600,
    )
    tc1 = service.create_test_case(data1)

    # Create and deactivate another test case
    data2 = TestCaseCreate(
        project_name="inactive-project",
        metrics=["m2"],
        eval_interval_seconds=7200,
    )
    tc2 = service.create_test_case(data2)
    update_data = TestCaseUpdate(is_active=False)
    service.update_test_case(tc2.id, update_data)

    # List only active test cases
    active_cases, active_total = service.list_test_cases(is_active=True)
    assert active_total == 1  # Only one active test case
    active_names = [tc.project_name for tc in active_cases]
    assert "active-project" in active_names
    assert "inactive-project" not in active_names

    # List only inactive test cases
    inactive_cases, inactive_total = service.list_test_cases(is_active=False)
    assert inactive_total == 1  # Only one inactive test case
    inactive_names = [tc.project_name for tc in inactive_cases]
    assert "inactive-project" in inactive_names
    assert "active-project" not in inactive_names


def test_list_test_cases_pagination(db_session):
    service = TestCaseService(db_session)

    # Create multiple test cases
    for i in range(5):
        data = TestCaseCreate(
            project_name=f"project-{i}",
            metrics=["m1"],
            eval_interval_seconds=3600,
        )
        service.create_test_case(data)

    # Test pagination
    page1, total1 = service.list_test_cases(page=1, page_size=2)
    assert len(page1) == 2
    assert total1 == 5  # Total count should be 5

    page2, total2 = service.list_test_cases(page=2, page_size=2)
    assert len(page2) == 2
    assert total2 == 5  # Total count should still be 5

    # Ensure different results
    page1_ids = {tc.id for tc in page1}
    page2_ids = {tc.id for tc in page2}
    assert page1_ids != page2_ids


def test_update_test_case(db_session):
    service = TestCaseService(db_session)

    # Create test case
    data = TestCaseCreate(
        project_name="update-test",
        metrics=["metric1"],
        eval_interval_seconds=3600,
    )
    tc = service.create_test_case(data)

    # Update test case
    update_data = TestCaseUpdate(
        metrics=["metric1", "metric2"],
        eval_interval_seconds=7200,
    )
    updated = service.update_test_case(tc.id, update_data)

    assert updated.id == tc.id
    assert updated.project_name == "update-test"
    assert updated.metrics == ["metric1", "metric2"]
    assert updated.eval_interval_seconds == 7200


def test_update_test_case_project_name(db_session):
    service = TestCaseService(db_session)

    # Create test case
    data = TestCaseCreate(
        project_name="old-name",
        metrics=["m1"],
        eval_interval_seconds=3600,
    )
    tc = service.create_test_case(data)

    # Update project name
    update_data = TestCaseUpdate(project_name="new-name")
    updated = service.update_test_case(tc.id, update_data)

    assert updated.project_name == "new-name"


def test_update_test_case_not_found(db_session):
    service = TestCaseService(db_session)
    update_data = TestCaseUpdate(metrics=["m1"])

    with pytest.raises(ValueError, match="not found"):
        service.update_test_case("nonexistent-id", update_data)


def test_update_test_case_project_name_conflict(db_session):
    service = TestCaseService(db_session)

    # Create two test cases
    data1 = TestCaseCreate(
        project_name="existing-name",
        metrics=["m1"],
        eval_interval_seconds=3600,
    )
    service.create_test_case(data1)

    data2 = TestCaseCreate(
        project_name="other-name",
        metrics=["m2"],
        eval_interval_seconds=7200,
    )
    tc2 = service.create_test_case(data2)

    # Try to update tc2 to use existing name
    update_data = TestCaseUpdate(project_name="existing-name")
    with pytest.raises(ValueError, match="already exists"):
        service.update_test_case(tc2.id, update_data)


def test_update_test_case_deactivate(db_session):
    service = TestCaseService(db_session)

    # Create active test case
    data = TestCaseCreate(
        project_name="deactivate-test",
        metrics=["m1"],
        eval_interval_seconds=3600,
    )
    tc = service.create_test_case(data)
    assert tc.is_active is True

    # Deactivate
    update_data = TestCaseUpdate(is_active=False)
    updated = service.update_test_case(tc.id, update_data)

    assert updated.is_active is False
