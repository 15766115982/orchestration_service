"""Tests for batch operations in EvalTaskRepo to prevent N+1 queries."""

from __future__ import annotations

import pytest
from datetime import datetime, timezone

from app.repositories.eval_task_repo import EvalTaskRepo
from app.repositories.source_data_repo import SourceDataRepo
from app.repositories.test_case_repo import TestCaseRepo


class TestEvalTaskRepoBatch:
    """Tests for batch operations in EvalTaskRepo."""

    def test_get_completion_status_batch_empty_list(self, db_session):
        """Test batch completion check with empty list."""
        repo = EvalTaskRepo(db_session)
        result = repo.get_completion_status_batch([])
        assert result == {}

    def test_get_completion_status_batch_single_guid(self, db_session):
        """Test batch completion check with single guid."""
        # Setup test data
        tc_repo = TestCaseRepo(db_session)
        sd_repo = SourceDataRepo(db_session)
        eval_repo = EvalTaskRepo(db_session)

        tc = tc_repo.create("test-project", ["metric1"], 3600)
        sd = sd_repo.create(tc.id, "input", "output")
        task = eval_repo.create(sd.guid, tc.id, "metric1")

        # Initially not completed
        status = eval_repo.get_completion_status_batch([sd.guid])
        assert status[sd.guid] is False

        # Mark as completed
        eval_repo.update_status(task.task_id, "completed")

        # Now should be completed
        status = eval_repo.get_completion_status_batch([sd.guid])
        assert status[sd.guid] is True

    def test_get_completion_status_batch_multiple_guids(self, db_session):
        """Test batch completion check with multiple guids (N+1 prevention)."""
        tc_repo = TestCaseRepo(db_session)
        sd_repo = SourceDataRepo(db_session)
        eval_repo = EvalTaskRepo(db_session)

        tc = tc_repo.create("test-project", ["m1", "m2"], 3600)

        # Create multiple source data entries
        sources = []
        for i in range(5):
            sd = sd_repo.create(tc.id, f"input{i}", f"output{i}")
            sources.append(sd)

        # Create eval tasks for each source
        for sd in sources:
            eval_repo.create(sd.guid, tc.id, "m1")
            eval_repo.create(sd.guid, tc.id, "m2")

        # Check all in a single batch query (no N+1)
        guids = [sd.guid for sd in sources]
        status = eval_repo.get_completion_status_batch(guids)

        # All should be False (not completed)
        assert all(not completed for completed in status.values())
        assert len(status) == 5

        # Complete tasks for first two sources
        for sd in sources[:2]:
            for task in eval_repo.get_tasks_for_source(sd.guid):
                eval_repo.update_status(task.task_id, "completed")

        # Check again in single batch query
        status = eval_repo.get_completion_status_batch(guids)

        # First two should be completed, others not
        assert status[sources[0].guid] is True
        assert status[sources[1].guid] is True
        assert status[sources[2].guid] is False
        assert status[sources[3].guid] is False
        assert status[sources[4].guid] is False

    def test_get_completion_status_batch_partial_tasks(self, db_session):
        """Test batch completion when some sources have no tasks."""
        tc_repo = TestCaseRepo(db_session)
        sd_repo = SourceDataRepo(db_session)
        eval_repo = EvalTaskRepo(db_session)

        tc = tc_repo.create("test-project", ["m1"], 3600)

        # Create sources but only create tasks for some
        sd1 = sd_repo.create(tc.id, "input1", "output1")
        sd2 = sd_repo.create(tc.id, "input2", "output2")

        # Only create tasks for sd1
        eval_repo.create(sd1.guid, tc.id, "m1")

        # Check status - sd2 should return False (no tasks)
        status = eval_repo.get_completion_status_batch([sd1.guid, sd2.guid])
        assert sd1.guid in status
        assert sd2.guid in status
        assert status[sd1.guid] is False  # Has tasks but not completed
        assert status[sd2.guid] is False  # No tasks


class TestSourceDataRepoBatch:
    """Tests for batch operations in SourceDataRepo."""

    def test_mark_evaluated_batch_empty_list(self, db_session):
        """Test batch mark evaluated with empty list."""
        repo = SourceDataRepo(db_session)
        count = repo.mark_evaluated_batch([])
        assert count == 0

    def test_mark_evaluated_batch_multiple(self, db_session):
        """Test batch mark evaluated updates multiple rows (N+1 prevention)."""
        tc_repo = TestCaseRepo(db_session)
        sd_repo = SourceDataRepo(db_session)

        tc = tc_repo.create("test-project", ["m1"], 3600)

        # Create multiple sources
        sources = []
        for i in range(5):
            sd = sd_repo.create(tc.id, f"input{i}", f"output{i}")
            sources.append(sd)

        # Verify all are not evaluated
        for sd in sources:
            assert not sd.is_evaluated

        # Batch update in single query
        guids = [sd.guid for sd in sources]
        count = sd_repo.mark_evaluated_batch(guids)

        # Should update all 5 rows
        assert count == 5

        # Verify all are now evaluated
        for sd in sources:
            db_session.refresh(sd)
            assert sd.is_evaluated is True

    def test_mark_evaluated_batch_partial(self, db_session):
        """Test batch mark evaluated with partial updates."""
        tc_repo = TestCaseRepo(db_session)
        sd_repo = SourceDataRepo(db_session)

        tc = tc_repo.create("test-project", ["m1"], 3600)

        # Create sources
        sd1 = sd_repo.create(tc.id, "input1", "output1")
        sd2 = sd_repo.create(tc.id, "input2", "output2")

        # Mark only first as evaluated individually
        sd_repo.mark_evaluated(sd1.guid)

        # Batch update both - SQL UPDATE affects both rows
        # (even though sd1 already has is_evaluated=True)
        count = sd_repo.mark_evaluated_batch([sd1.guid, sd2.guid])
        # Both rows are affected by UPDATE (matching guids)
        assert count == 2

        # Verify sd2 is now evaluated
        db_session.refresh(sd2)
        assert sd2.is_evaluated is True

    def test_mark_evaluated_batch_nonexistent_guids(self, db_session):
        """Test batch mark evaluated with non-existent GUIDs."""
        sd_repo = SourceDataRepo(db_session)

        # Try to update non-existent GUIDs
        count = sd_repo.mark_evaluated_batch(["nonexistent1", "nonexistent2"])
        assert count == 0
