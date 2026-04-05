import pytest

from scheduler_service.core.evaluation_service import EvaluationService
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo


def test_trigger_evaluation(db_session):
    """Test triggering evaluation creates tasks for all unevaluated source data."""
    # Setup: Create test case
    tc_repo = TestCaseRepo(db_session)
    tc = tc_repo.create(
        project_name="eval-test",
        metrics=["metric1", "metric2"],
        eval_interval_seconds=3600,
    )

    # Setup: Create unevaluated source data
    sd_repo = SourceDataRepo(db_session)
    sd1 = sd_repo.create(
        test_case_id=tc.id,
        user_input="input1",
        output="output1",
    )
    sd2 = sd_repo.create(
        test_case_id=tc.id,
        user_input="input2",
        output="output2",
    )

    # Execute: Trigger evaluation
    service = EvaluationService(db_session)
    task_count = service.trigger_evaluation(tc.id)

    # Verify: Should create 2 source data * 2 metrics = 4 tasks
    assert task_count == 4

    # Verify: Tasks were actually created
    task_repo = EvalTaskRepo(db_session)
    tasks_sd1 = task_repo.get_tasks_for_source(sd1.guid)
    assert len(tasks_sd1) == 2
    metrics_sd1 = {t.metric for t in tasks_sd1}
    assert metrics_sd1 == {"metric1", "metric2"}

    tasks_sd2 = task_repo.get_tasks_for_source(sd2.guid)
    assert len(tasks_sd2) == 2
    metrics_sd2 = {t.metric for t in tasks_sd2}
    assert metrics_sd2 == {"metric1", "metric2"}


def test_trigger_evaluation_not_found(db_session):
    """Test triggering evaluation for non-existent test case raises error."""
    service = EvaluationService(db_session)

    with pytest.raises(ValueError, match="not found"):
        service.trigger_evaluation("nonexistent-id")


def test_trigger_evaluation_no_unevaluated_data(db_session):
    """Test triggering evaluation with no unevaluated data returns 0."""
    # Setup: Create test case
    tc_repo = TestCaseRepo(db_session)
    tc = tc_repo.create(
        project_name="no-data-test",
        metrics=["metric1"],
        eval_interval_seconds=3600,
    )

    # Execute: Trigger evaluation with no source data
    service = EvaluationService(db_session)
    task_count = service.trigger_evaluation(tc.id)

    # Verify: No tasks created
    assert task_count == 0


def test_trigger_evaluation_skips_already_evaluated(db_session):
    """Test triggering evaluation skips already evaluated source data."""
    # Setup: Create test case
    tc_repo = TestCaseRepo(db_session)
    tc = tc_repo.create(
        project_name="skip-evaluated-test",
        metrics=["metric1"],
        eval_interval_seconds=3600,
    )

    # Setup: Create source data and mark one as evaluated
    sd_repo = SourceDataRepo(db_session)
    sd1 = sd_repo.create(
        test_case_id=tc.id,
        user_input="input1",
        output="output1",
    )
    sd2 = sd_repo.create(
        test_case_id=tc.id,
        user_input="input2",
        output="output2",
    )
    sd_repo.mark_evaluated(sd1.guid)

    # Execute: Trigger evaluation
    service = EvaluationService(db_session)
    task_count = service.trigger_evaluation(tc.id)

    # Verify: Only 1 task created (for sd2 only)
    assert task_count == 1

    # Verify: Task is for sd2
    task_repo = EvalTaskRepo(db_session)
    tasks_sd2 = task_repo.get_tasks_for_source(sd2.guid)
    assert len(tasks_sd2) == 1


def test_get_task_status(db_session):
    """Test getting task status returns correct task."""
    # Setup: Create test case and source data
    tc_repo = TestCaseRepo(db_session)
    tc = tc_repo.create(
        project_name="status-test",
        metrics=["metric1"],
        eval_interval_seconds=3600,
    )
    sd_repo = SourceDataRepo(db_session)
    sd = sd_repo.create(
        test_case_id=tc.id,
        user_input="input",
        output="output",
    )

    # Setup: Create eval task
    task_repo = EvalTaskRepo(db_session)
    task = task_repo.create(
        source_guid=sd.guid,
        test_case_id=tc.id,
        metric="metric1",
    )

    # Execute: Get task status
    service = EvaluationService(db_session)
    found_task = service.get_task_status(task.task_id)

    # Verify: Task found with correct details
    assert found_task is not None
    assert found_task.task_id == task.task_id
    assert found_task.source_guid == sd.guid
    assert found_task.test_case_id == tc.id
    assert found_task.metric == "metric1"
    assert found_task.status == "pending"


def test_get_task_status_not_found(db_session):
    """Test getting task status for non-existent task returns None."""
    service = EvaluationService(db_session)
    found_task = service.get_task_status("nonexistent-task-id")
    assert found_task is None
