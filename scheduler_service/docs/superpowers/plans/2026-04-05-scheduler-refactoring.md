# Scheduler Service Refactoring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Refactor scheduler_service to implement a classic layered architecture with clear separation of concerns (API, Core, Repository, Models layers).

**Architecture:** Classic 4-layer architecture - API layer handles HTTP, Core layer contains business logic, Repository layer manages data access, Models layer defines database schema. Each layer has single responsibility and clear boundaries.

**Tech Stack:** Python 3.11+, FastAPI, SQLAlchemy, Pydantic, pytest

---

## File Structure Overview

**New directories to create:**
- `scheduler_service/core/` - Business logic services
- `scheduler_service/repositories/` - Data access layer
- `scheduler_service/models/` - SQLAlchemy ORM models
- `scheduler_service/schemas/` - Pydantic DTOs
- `scheduler_service/clients/` - External service clients
- `scheduler_service/database/` - DB connection management
- `scheduler_service/utils/` - Shared utilities

**Files to move:**
- `db/tables.py` → `models/tables.py`
- `models.py` → `schemas/` (split into test_case.py, evaluation.py, common.py)
- `db/test_cases.py` → `repositories/test_case_repo.py`
- `db/source_data.py` → `repositories/source_data_repo.py`
- `db/eval_tasks.py` → `repositories/eval_task_repo.py`
- `db/eval_results.py` → `repositories/eval_result_repo.py`
- `db/connection.py` → `database/connection.py`
- `http_client/` → `clients/`

**Files to create:**
- `repositories/base.py` - Base repository pattern
- `core/test_case_service.py` - Test case business logic
- `core/evaluation_service.py` - Evaluation orchestration
- `api/dependencies.py` - DI helpers
- `api/triggers.py` - Trigger endpoint
- `api/tasks.py` - Task status endpoint
- `utils/logging.py` - Logging utilities

---

## Task 1: Create Directory Structure

**Files:**
- Create: `scheduler_service/core/__init__.py`
- Create: `scheduler_service/repositories/__init__.py`
- Create: `scheduler_service/models/__init__.py`
- Create: `scheduler_service/schemas/__init__.py`
- Create: `scheduler_service/clients/__init__.py`
- Create: `scheduler_service/database/__init__.py`
- Create: `scheduler_service/utils/__init__.py`

- [ ] **Step 1: Create core directory**

```bash
mkdir -p scheduler_service/core
touch scheduler_service/core/__init__.py
```

- [ ] **Step 2: Create repositories directory**

```bash
mkdir -p scheduler_service/repositories
touch scheduler_service/repositories/__init__.py
```

- [ ] **Step 3: Create models directory**

```bash
mkdir -p scheduler_service/models
touch scheduler_service/models/__init__.py
```

- [ ] **Step 4: Create schemas directory**

```bash
mkdir -p scheduler_service/schemas
touch scheduler_service/schemas/__init__.py
```

- [ ] **Step 5: Create clients directory**

```bash
mkdir -p scheduler_service/clients
touch scheduler_service/clients/__init__.py
```

- [ ] **Step 6: Create database directory**

```bash
mkdir -p scheduler_service/database
touch scheduler_service/database/__init__.py
```

- [ ] **Step 7: Create utils directory**

```bash
mkdir -p scheduler_service/utils
touch scheduler_service/utils/__init__.py
```

- [ ] **Step 8: Verify structure**

```bash
ls -la scheduler_service/ | grep -E "core|repositories|models|schemas|clients|database|utils"
```

Expected: All 7 directories exist

- [ ] **Step 9: Commit**

```bash
git add scheduler_service/core/ scheduler_service/repositories/ scheduler_service/models/ scheduler_service/schemas/ scheduler_service/clients/ scheduler_service/database/ scheduler_service/utils/
git commit -m "refactor: create layered architecture directory structure"
```

---

## Task 2: Move Database Models

**Files:**
- Move: `scheduler_service/db/tables.py` → `scheduler_service/models/tables.py`
- Modify: `scheduler_service/models/__init__.py`

- [ ] **Step 1: Copy tables.py to models/**

```bash
cp scheduler_service/db/tables.py scheduler_service/models/tables.py
```

- [ ] **Step 2: Update models/__init__.py exports**

```python
# scheduler_service/models/__init__.py
from scheduler_service.models.tables import Base, TestCase, SourceData, EvalTask, EvalResult

__all__ = ["Base", "TestCase", "SourceData", "EvalTask", "EvalResult"]
```

- [ ] **Step 3: Find all imports of db.tables**

```bash
cd scheduler_service && grep -r "from scheduler_service.db.tables import" --include="*.py"
```

- [ ] **Step 4: Update imports in db/test_cases.py**

Replace:
```python
from scheduler_service.db.tables import TestCase
```

With:
```python
from scheduler_service.models.tables import TestCase
```

- [ ] **Step 5: Update imports in db/source_data.py**

Replace:
```python
from scheduler_service.db.tables import SourceData
```

With:
```python
from scheduler_service.models.tables import SourceData
```

- [ ] **Step 6: Update imports in db/eval_tasks.py**

Replace:
```python
from scheduler_service.db.tables import EvalTask
```

With:
```python
from scheduler_service.models.tables import EvalTask
```

- [ ] **Step 7: Update imports in db/eval_results.py**

Replace:
```python
from scheduler_service.db.tables import EvalResult
```

With:
```python
from scheduler_service.models.tables import EvalResult
```

- [ ] **Step 8: Update imports in scheduler/evaluator.py**

Replace:
```python
from scheduler_service.db.tables import TestCase
```

With:
```python
from scheduler_service.models.tables import TestCase
```

- [ ] **Step 9: Update imports in db/connection.py**

Replace:
```python
from scheduler_service.db.tables import Base
```

With:
```python
from scheduler_service.models.tables import Base
```

- [ ] **Step 10: Run tests**

```bash
cd scheduler_service && python -m pytest tests/ -v
```

Expected: All tests pass

- [ ] **Step 11: Delete old db/tables.py**

```bash
rm scheduler_service/db/tables.py
```

- [ ] **Step 12: Commit**

```bash
git add scheduler_service/models/ scheduler_service/db/ scheduler_service/scheduler/
git commit -m "refactor: move database models from db/ to models/"
```

---

## Task 3: Split Pydantic Schemas - Test Case Schemas

**Files:**
- Create: `scheduler_service/schemas/test_case.py`
- Modify: `scheduler_service/schemas/__init__.py`

- [ ] **Step 1: Create test_case.py with schemas**

```python
# scheduler_service/schemas/test_case.py
from datetime import datetime
from pydantic import BaseModel


class TestCaseCreate(BaseModel):
    project_name: str
    metrics: list[str]
    eval_interval_seconds: int = 86400
    data_source_config: dict | None = None


class TestCaseUpdate(BaseModel):
    project_name: str | None = None
    metrics: list[str] | None = None
    eval_interval_seconds: int | None = None
    data_source_config: dict | None = None
    is_active: bool | None = None


class TestCaseResponse(BaseModel):
    id: str
    project_name: str
    metrics: list[str]
    eval_interval_seconds: int
    last_eval_time: datetime | None = None
    data_source_config: dict | None = None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TestCaseCreatedResponse(BaseModel):
    id: str
    project_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class DuplicateProjectError(BaseModel):
    error: str = "duplicate_project"
    message: str
    existing_id: str
```

- [ ] **Step 2: Update schemas/__init__.py**

```python
# scheduler_service/schemas/__init__.py
from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)

__all__ = [
    "TestCaseCreate",
    "TestCaseUpdate",
    "TestCaseResponse",
    "TestCaseCreatedResponse",
    "DuplicateProjectError",
]
```

- [ ] **Step 3: Update imports in api/test_cases.py**

Replace:
```python
from scheduler_service.models import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
    PaginatedResponse,
)
```

With:
```python
from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)
from scheduler_service.schemas.common import PaginatedResponse
```

- [ ] **Step 4: Run tests**

```bash
cd scheduler_service && python -m pytest tests/test_api_test_cases.py -v
```

Expected: Tests pass

- [ ] **Step 5: Commit**

```bash
git add scheduler_service/schemas/
git commit -m "refactor: extract test case schemas to schemas/test_case.py"
```

---

## Task 4: Split Pydantic Schemas - Evaluation Schemas

**Files:**
- Create: `scheduler_service/schemas/evaluation.py`
- Modify: `scheduler_service/schemas/__init__.py`

- [ ] **Step 1: Create evaluation.py with schemas**

```python
# scheduler_service/schemas/evaluation.py
from datetime import datetime
from pydantic import BaseModel, Field


class TriggerEvaluationRequest(BaseModel):
    test_case_id: str


class TriggerEvaluationResponse(BaseModel):
    message: str
    test_case_id: str
    items_queued: int


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    metric: str
    source_guid: str
    retry_count: int
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class EvalTestCasePayload(BaseModel):
    guid: str
    user_input: str
    output: str
    trace: dict | None = None
    context: dict | None = None
    metadata: dict | None = None


class EvalRequest(BaseModel):
    task_id: str
    metric: str
    test_case: EvalTestCasePayload
    model_config_payload: dict | None = Field(None, alias="model_config")


class EvalResponse(BaseModel):
    task_id: str
    metric: str
    score: float
    reason: str | None = None
    details: dict | None = None
    model_used: str | None = None
    eval_duration_ms: int | None = None
```

- [ ] **Step 2: Update schemas/__init__.py**

```python
# scheduler_service/schemas/__init__.py
from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)
from scheduler_service.schemas.evaluation import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
    TaskStatusResponse,
    EvalTestCasePayload,
    EvalRequest,
    EvalResponse,
)

__all__ = [
    "TestCaseCreate",
    "TestCaseUpdate",
    "TestCaseResponse",
    "TestCaseCreatedResponse",
    "DuplicateProjectError",
    "TriggerEvaluationRequest",
    "TriggerEvaluationResponse",
    "TaskStatusResponse",
    "EvalTestCasePayload",
    "EvalRequest",
    "EvalResponse",
]
```

- [ ] **Step 3: Update imports in api/evaluation.py**

Replace:
```python
from scheduler_service.models import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
    TaskStatusResponse,
)
```

With:
```python
from scheduler_service.schemas.evaluation import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
    TaskStatusResponse,
)
```

- [ ] **Step 4: Update imports in scheduler/evaluator.py**

Replace:
```python
from scheduler_service.models import EvalRequest, EvalTestCasePayload
```

With:
```python
from scheduler_service.schemas.evaluation import EvalRequest, EvalTestCasePayload
```

- [ ] **Step 5: Update imports in http_client/eval_client.py**

Replace:
```python
from scheduler_service.models import EvalRequest, EvalResponse
```

With:
```python
from scheduler_service.schemas.evaluation import EvalRequest, EvalResponse
```

- [ ] **Step 6: Run tests**

```bash
cd scheduler_service && python -m pytest tests/test_api_evaluation.py tests/test_evaluator.py tests/test_eval_client.py -v
```

Expected: Tests pass

- [ ] **Step 7: Commit**

```bash
git add scheduler_service/schemas/ scheduler_service/api/ scheduler_service/scheduler/ scheduler_service/http_client/
git commit -m "refactor: extract evaluation schemas to schemas/evaluation.py"
```

---

## Task 5: Split Pydantic Schemas - Common Schemas

**Files:**
- Create: `scheduler_service/schemas/common.py`
- Modify: `scheduler_service/schemas/__init__.py`

- [ ] **Step 1: Create common.py with PaginatedResponse**

```python
# scheduler_service/schemas/common.py
from pydantic import BaseModel
from scheduler_service.schemas.test_case import TestCaseResponse


class PaginatedResponse(BaseModel):
    items: list[TestCaseResponse]
    page: int
    page_size: int
    total: int
```

- [ ] **Step 2: Update schemas/__init__.py**

```python
# scheduler_service/schemas/__init__.py
from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)
from scheduler_service.schemas.evaluation import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
    TaskStatusResponse,
    EvalTestCasePayload,
    EvalRequest,
    EvalResponse,
)
from scheduler_service.schemas.common import PaginatedResponse

__all__ = [
    "TestCaseCreate",
    "TestCaseUpdate",
    "TestCaseResponse",
    "TestCaseCreatedResponse",
    "DuplicateProjectError",
    "TriggerEvaluationRequest",
    "TriggerEvaluationResponse",
    "TaskStatusResponse",
    "EvalTestCasePayload",
    "EvalRequest",
    "EvalResponse",
    "PaginatedResponse",
]
```

- [ ] **Step 3: Update imports in api/test_cases.py**

Already updated in Task 3 Step 3

- [ ] **Step 4: Run tests**

```bash
cd scheduler_service && python -m pytest tests/ -v
```

Expected: All tests pass

- [ ] **Step 5: Delete old models.py**

```bash
rm scheduler_service/models.py
```

- [ ] **Step 6: Commit**

```bash
git add scheduler_service/schemas/ scheduler_service/
git commit -m "refactor: extract common schemas and remove old models.py"
```

---

## Task 6: Move Repositories to repositories/

**Files:**
- Move: `db/test_cases.py` → `repositories/test_case_repo.py`
- Move: `db/source_data.py` → `repositories/source_data_repo.py`
- Move: `db/eval_tasks.py` → `repositories/eval_task_repo.py`
- Move: `db/eval_results.py` → `repositories/eval_result_repo.py`
- Modify: `repositories/__init__.py`

- [ ] **Step 1: Copy test_cases.py to repositories/**

```bash
cp db/test_cases.py repositories/test_case_repo.py
```

- [ ] **Step 2: Update import in test_case_repo.py**

Replace:
```python
from scheduler_service.db.tables import TestCase
```

With:
```python
from scheduler_service.models.tables import TestCase
```

- [ ] **Step 3: Copy source_data.py to repositories/**

```bash
cp db/source_data.py repositories/source_data_repo.py
```

- [ ] **Step 4: Update import in source_data_repo.py**

Replace:
```python
from scheduler_service.db.tables import SourceData
```

With:
```python
from scheduler_service.models.tables import SourceData
```

- [ ] **Step 5: Copy eval_tasks.py to repositories/**

```bash
cp db/eval_tasks.py repositories/eval_task_repo.py
```

- [ ] **Step 6: Update import in eval_task_repo.py**

Replace:
```python
from scheduler_service.db.tables import EvalTask
```

With:
```python
from scheduler_service.models.tables import EvalTask
```

- [ ] **Step 7: Copy eval_results.py to repositories/**

```bash
cp db/eval_results.py repositories/eval_result_repo.py
```

- [ ] **Step 8: Update import in eval_result_repo.py**

Replace:
```python
from scheduler_service.db.tables import EvalResult
```

With:
```python
from scheduler_service.models.tables import EvalResult
```

- [ ] **Step 9: Update repositories/__init__.py**

```python
# repositories/__init__.py
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.repositories.eval_result_repo import EvalResultRepo

__all__ = ["TestCaseRepo", "SourceDataRepo", "EvalTaskRepo", "EvalResultRepo"]
```

- [ ] **Step 10: Update imports in api/test_cases.py**

Replace:
```python
from scheduler_service.db.test_cases import TestCaseRepo
```

With:
```python
from scheduler_service.repositories.test_case_repo import TestCaseRepo
```

- [ ] **Step 11: Update imports in api/evaluation.py**

Replace:
```python
from scheduler_service.db.test_cases import TestCaseRepo
from scheduler_service.db.source_data import SourceDataRepo
from scheduler_service.db.eval_tasks import EvalTaskRepo
```

With:
```python
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
```

- [ ] **Step 12: Update imports in scheduler/evaluator.py**

Replace:
```python
from scheduler_service.db.test_cases import TestCaseRepo
from scheduler_service.db.source_data import SourceDataRepo
from scheduler_service.db.eval_tasks import EvalTaskRepo
from scheduler_service.db.eval_results import EvalResultRepo
```

With:
```python
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.repositories.eval_result_repo import EvalResultRepo
```

- [ ] **Step 13: Run tests**

```bash
python -m pytest tests/ -v
```

Expected: All tests pass

- [ ] **Step 14: Delete old db/*.py files**

```bash
rm db/test_cases.py db/source_data.py db/eval_tasks.py db/eval_results.py
```

- [ ] **Step 15: Commit**

```bash
git add repositories/ api/ scheduler/ db/
git commit -m "refactor: move repository classes from db/ to repositories/"
```

---

## Task 7: Move Database Connection

**Files:**
- Move: `db/connection.py` → `database/connection.py`
- Modify: `database/__init__.py`

- [ ] **Step 1: Copy connection.py to database/**

```bash
cp db/connection.py database/connection.py
```

- [ ] **Step 2: Update import in database/connection.py**

Replace:
```python
from scheduler_service.db.tables import Base
```

With:
```python
from scheduler_service.models.tables import Base
```

- [ ] **Step 3: Update database/__init__.py**

```python
# database/__init__.py
from scheduler_service.database.connection import Database

__all__ = ["Database"]
```

- [ ] **Step 4: Update import in main.py**

Replace:
```python
from scheduler_service.db.connection import Database
```

With:
```python
from scheduler_service.database.connection import Database
```

- [ ] **Step 5: Update import in scheduler/cron.py**

Replace:
```python
from scheduler_service.db.connection import Database
```

With:
```python
from scheduler_service.database.connection import Database
```

- [ ] **Step 6: Run tests**

```bash
python -m pytest tests/ -v
```

Expected: All tests pass

- [ ] **Step 7: Delete old db/connection.py and db/ directory**

```bash
rm db/connection.py
rm db/__init__.py
rmdir db/
```

- [ ] **Step 8: Commit**

```bash
git add database/ main.py scheduler/ db/
git commit -m "refactor: move database connection from db/ to database/"
```

---

## Task 8: Rename http_client to clients

**Files:**
- Move: `http_client/` → `clients/`
- Modify: `clients/__init__.py`

- [ ] **Step 1: Copy http_client to clients**

```bash
cp -r http_client/* clients/
```

- [ ] **Step 2: Update clients/__init__.py**

```python
# clients/__init__.py
from scheduler_service.clients.eval_client import EvalClient

__all__ = ["EvalClient"]
```

- [ ] **Step 3: Update import in scheduler/evaluator.py**

Replace:
```python
from scheduler_service.http_client.eval_client import EvalClient
```

With:
```python
from scheduler_service.clients.eval_client import EvalClient
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/ -v
```

Expected: All tests pass

- [ ] **Step 5: Delete old http_client directory**

```bash
rm -rf http_client/
```

- [ ] **Step 6: Commit**

```bash
git add clients/ scheduler/ http_client/
git commit -m "refactor: rename http_client/ to clients/"
```

---

## Task 9: Create Base Repository Pattern

**Files:**
- Create: `repositories/base.py`

- [ ] **Step 1: Create base.py with BaseRepository**

```python
# repositories/base.py
from sqlalchemy.orm import Session


class BaseRepository:
    """Base repository with common database operations."""
    
    def __init__(self, session: Session):
        self.session = session
    
    def commit(self):
        """Commit the current transaction."""
        self.session.commit()
    
    def rollback(self):
        """Rollback the current transaction."""
        self.session.rollback()
    
    def refresh(self, instance):
        """Refresh an instance from the database."""
        self.session.refresh(instance)
```

- [ ] **Step 2: Update TestCaseRepo to inherit from BaseRepository**

In `repositories/test_case_repo.py`, replace:
```python
class TestCaseRepo:
    def __init__(self, session: Session):
        self.session = session
```

With:
```python
from scheduler_service.repositories.base import BaseRepository


class TestCaseRepo(BaseRepository):
    pass
```

- [ ] **Step 3: Update SourceDataRepo to inherit from BaseRepository**

In `repositories/source_data_repo.py`, replace:
```python
class SourceDataRepo:
    def __init__(self, session: Session):
        self.session = session
```

With:
```python
from scheduler_service.repositories.base import BaseRepository


class SourceDataRepo(BaseRepository):
    pass
```

- [ ] **Step 4: Update EvalTaskRepo to inherit from BaseRepository**

In `repositories/eval_task_repo.py`, replace:
```python
class EvalTaskRepo:
    def __init__(self, session: Session):
        self.session = session
```

With:
```python
from scheduler_service.repositories.base import BaseRepository


class EvalTaskRepo(BaseRepository):
    pass
```

- [ ] **Step 5: Update EvalResultRepo to inherit from BaseRepository**

In `repositories/eval_result_repo.py`, replace:
```python
class EvalResultRepo:
    def __init__(self, session: Session):
        self.session = session
```

With:
```python
from scheduler_service.repositories.base import BaseRepository


class EvalResultRepo(BaseRepository):
    pass
```

- [ ] **Step 6: Run tests**

```bash
python -m pytest tests/ -v
```

Expected: All tests pass

- [ ] **Step 7: Commit**

```bash
git add repositories/
git commit -m "refactor: add base repository pattern"
```

---

# Scheduler Service Refactoring - Part 2 (Tasks 10-19)

## Task 10: Create Test Case Service

**Files:**
- Create: `core/test_case_service.py`
- Modify: `core/__init__.py`

- [ ] **Step 1: Create test_case_service.py**

```python
# core/test_case_service.py
from sqlalchemy.orm import Session

from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.schemas.test_case import TestCaseCreate, TestCaseUpdate
from scheduler_service.models.tables import TestCase


class TestCaseService:
    """Business logic for test case management."""
    
    def __init__(self, session: Session):
        self.repo = TestCaseRepo(session)
    
    def create_test_case(self, data: TestCaseCreate) -> TestCase:
        """Create a new test case."""
        return self.repo.create(
            project_name=data.project_name,
            metrics=data.metrics,
            eval_interval_seconds=data.eval_interval_seconds,
            data_source_config=data.data_source_config,
        )
    
    def get_test_case(self, test_case_id: str) -> TestCase | None:
        """Get a test case by ID."""
        return self.repo.get_by_id(test_case_id)
    
    def list_test_cases(
        self,
        is_active: bool | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> list[TestCase]:
        """List test cases with pagination."""
        return self.repo.list_test_cases(
            is_active=is_active,
            page=page,
            page_size=page_size,
        )
    
    def update_test_case(
        self,
        test_case_id: str,
        data: TestCaseUpdate,
    ) -> TestCase:
        """Update a test case."""
        return self.repo.update(
            test_case_id=test_case_id,
            project_name=data.project_name,
            metrics=data.metrics,
            eval_interval_seconds=data.eval_interval_seconds,
            data_source_config=data.data_source_config,
            is_active=data.is_active,
        )
```

- [ ] **Step 2: Update core/__init__.py**

```python
# core/__init__.py
from scheduler_service.core.test_case_service import TestCaseService

__all__ = ["TestCaseService"]
```

- [ ] **Step 3: Create test file**

```python
# tests/test_test_case_service.py
import pytest
from scheduler_service.core.test_case_service import TestCaseService
from scheduler_service.schemas.test_case import TestCaseCreate, TestCaseUpdate


def test_create_test_case(db_session):
    service = TestCaseService(db_session)
    data = TestCaseCreate(
        project_name="test-project",
        metrics=["accuracy"],
        eval_interval_seconds=3600,
    )
    tc = service.create_test_case(data)
    assert tc.project_name == "test-project"
    assert tc.metrics == ["accuracy"]


def test_get_test_case(db_session, sample_test_case):
    service = TestCaseService(db_session)
    tc = service.get_test_case(sample_test_case.id)
    assert tc is not None
    assert tc.id == sample_test_case.id


def test_list_test_cases(db_session, sample_test_case):
    service = TestCaseService(db_session)
    items = service.list_test_cases()
    assert len(items) >= 1


def test_update_test_case(db_session, sample_test_case):
    service = TestCaseService(db_session)
    data = TestCaseUpdate(is_active=False)
    tc = service.update_test_case(sample_test_case.id, data)
    assert tc.is_active is False
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_test_case_service.py -v
```

Expected: All tests pass

- [ ] **Step 5: Commit**

```bash
git add core/ tests/
git commit -m "feat: add test case service layer"
```

---

## Task 11: Create Evaluation Service

**Files:**
- Create: `core/evaluation_service.py`
- Modify: `core/__init__.py`

- [ ] **Step 1: Create evaluation_service.py**

```python
# core/evaluation_service.py
from sqlalchemy.orm import Session

from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.models.tables import TestCase, EvalTask


class EvaluationService:
    """Business logic for evaluation orchestration."""
    
    def __init__(self, session: Session):
        self.test_case_repo = TestCaseRepo(session)
        self.source_data_repo = SourceDataRepo(session)
        self.eval_task_repo = EvalTaskRepo(session)
    
    def trigger_evaluation(self, test_case_id: str) -> int:
        """Trigger evaluation for a test case.
        
        Returns:
            Number of tasks queued
        """
        tc = self.test_case_repo.get_by_id(test_case_id)
        if tc is None:
            raise ValueError(f"Test case {test_case_id} not found")
        
        if not tc.is_active:
            raise ValueError(f"Test case {test_case_id} is not active")
        
        # Get source data
        source_items = self.source_data_repo.get_by_test_case(test_case_id)
        if not source_items:
            raise ValueError(f"No source data for test case {test_case_id}")
        
        # Create tasks
        tasks_created = 0
        for source in source_items:
            for metric in tc.metrics:
                self.eval_task_repo.create(
                    test_case_id=test_case_id,
                    metric=metric,
                    source_guid=source.guid,
                )
                tasks_created += 1
        
        return tasks_created
    
    def get_task_status(self, task_id: str) -> EvalTask | None:
        """Get status of an evaluation task."""
        return self.eval_task_repo.get_by_id(task_id)
```

- [ ] **Step 2: Update core/__init__.py**

```python
# core/__init__.py
from scheduler_service.core.test_case_service import TestCaseService
from scheduler_service.core.evaluation_service import EvaluationService

__all__ = ["TestCaseService", "EvaluationService"]
```

- [ ] **Step 3: Create test file**

```python
# tests/test_evaluation_service.py
import pytest
from scheduler_service.core.evaluation_service import EvaluationService


def test_trigger_evaluation(db_session, sample_test_case, sample_source_data):
    service = EvaluationService(db_session)
    count = service.trigger_evaluation(sample_test_case.id)
    assert count > 0


def test_trigger_evaluation_not_found(db_session):
    service = EvaluationService(db_session)
    with pytest.raises(ValueError, match="not found"):
        service.trigger_evaluation("nonexistent")


def test_get_task_status(db_session, sample_eval_task):
    service = EvaluationService(db_session)
    task = service.get_task_status(sample_eval_task.id)
    assert task is not None
    assert task.id == sample_eval_task.id
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_evaluation_service.py -v
```

Expected: All tests pass

- [ ] **Step 5: Commit**

```bash
git add core/ tests/
git commit -m "feat: add evaluation service layer"
```

---

## Task 12: Create API Dependencies

**Files:**
- Create: `api/dependencies.py`

- [ ] **Step 1: Create dependencies.py**

```python
# api/dependencies.py
from fastapi import Request
from sqlalchemy.orm import Session

from scheduler_service.core.test_case_service import TestCaseService
from scheduler_service.core.evaluation_service import EvaluationService


def get_session(request: Request) -> Session:
    """Get database session from app state."""
    return request.app.state.db.get_session()


def get_test_case_service(request: Request) -> TestCaseService:
    """Get test case service with database session."""
    session = get_session(request)
    return TestCaseService(session)


def get_evaluation_service(request: Request) -> EvaluationService:
    """Get evaluation service with database session."""
    session = get_session(request)
    return EvaluationService(session)
```

- [ ] **Step 2: Commit**

```bash
git add api/dependencies.py
git commit -m "feat: add API dependency injection helpers"
```

---

## Task 13: Refactor API test_cases to Use Service

**Files:**
- Modify: `api/test_cases.py`

- [ ] **Step 1: Update test_cases.py to use service**

Replace entire file:
```python
# api/test_cases.py
import re

from fastapi import APIRouter, HTTPException, Query, Depends

from scheduler_service.core.test_case_service import TestCaseService
from scheduler_service.api.dependencies import get_session, get_test_case_service
from scheduler_service.schemas.test_case import (
    TestCaseCreate,
    TestCaseUpdate,
    TestCaseResponse,
    TestCaseCreatedResponse,
    DuplicateProjectError,
)
from scheduler_service.schemas.common import PaginatedResponse

router = APIRouter(prefix="/api/v1/test-cases", tags=["test-cases"])


@router.post("", status_code=201, response_model=TestCaseCreatedResponse)
def create_test_case(body: TestCaseCreate, service: TestCaseService = Depends(get_test_case_service)):
    with get_session(service.repo.session) as session:
        try:
            tc = service.create_test_case(body)
            return TestCaseCreatedResponse.model_validate(tc)
        except ValueError as e:
            msg = str(e)
            match = re.search(r"id=([^\)]+)", msg)
            existing_id = match.group(1) if match else "unknown"
            raise HTTPException(
                status_code=409,
                detail=DuplicateProjectError(
                    message=msg, existing_id=existing_id
                ).model_dump(),
            )


@router.get("/{test_case_id}", response_model=TestCaseResponse)
def get_test_case(test_case_id: str, service: TestCaseService = Depends(get_test_case_service)):
    tc = service.get_test_case(test_case_id)
    if tc is None:
        raise HTTPException(status_code=404, detail="Test case not found")
    return TestCaseResponse.model_validate(tc)


@router.get("", response_model=PaginatedResponse)
def list_test_cases(
    is_active: bool | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    service: TestCaseService = Depends(get_test_case_service),
):
    items = service.list_test_cases(
        is_active=is_active, page=page, page_size=page_size
    )
    return PaginatedResponse(
        items=[TestCaseResponse.model_validate(tc) for tc in items],
        page=page,
        page_size=page_size,
        total=len(items),
    )


@router.put("/{test_case_id}", response_model=TestCaseResponse)
def update_test_case(
    test_case_id: str,
    body: TestCaseUpdate,
    service: TestCaseService = Depends(get_test_case_service),
):
    try:
        tc = service.update_test_case(test_case_id, body)
        return TestCaseResponse.model_validate(tc)
    except ValueError as e:
        msg = str(e)
        if "not found" in msg:
            raise HTTPException(status_code=404, detail=msg)
        match = re.search(r"id=([^\)]+)", msg)
        existing_id = match.group(1) if match else "unknown"
        raise HTTPException(
            status_code=409,
            detail=DuplicateProjectError(
                message=msg, existing_id=existing_id
            ).model_dump(),
        )
```

- [ ] **Step 2: Run tests**

```bash
python -m pytest tests/test_api_test_cases.py -v
```

Expected: All tests pass

- [ ] **Step 3: Commit**

```bash
git add api/test_cases.py
git commit -m "refactor: update test_cases API to use service layer"
```

---

## Task 14: Split and Refactor API Evaluation Endpoints

**Files:**
- Create: `api/triggers.py`
- Create: `api/tasks.py`
- Modify: `api/evaluation.py` (delete)
- Modify: `main.py`

- [ ] **Step 1: Create triggers.py**

```python
# api/triggers.py
from fastapi import APIRouter, HTTPException, Depends

from scheduler_service.core.evaluation_service import EvaluationService
from scheduler_service.api.dependencies import get_evaluation_service
from scheduler_service.schemas.evaluation import (
    TriggerEvaluationRequest,
    TriggerEvaluationResponse,
)

router = APIRouter(prefix="/api/v1/triggers", tags=["triggers"])


@router.post("/evaluate", response_model=TriggerEvaluationResponse)
def trigger_evaluation(
    body: TriggerEvaluationRequest,
    service: EvaluationService = Depends(get_evaluation_service),
):
    """Trigger evaluation for a test case."""
    try:
        count = service.trigger_evaluation(body.test_case_id)
        return TriggerEvaluationResponse(
            message="Evaluation triggered",
            test_case_id=body.test_case_id,
            items_queued=count,
        )
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
```

- [ ] **Step 2: Create tasks.py**

```python
# api/tasks.py
from fastapi import APIRouter, HTTPException, Depends

from scheduler_service.core.evaluation_service import EvaluationService
from scheduler_service.api.dependencies import get_evaluation_service
from scheduler_service.schemas.evaluation import TaskStatusResponse

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.get("/{task_id}", response_model=TaskStatusResponse)
def get_task_status(
    task_id: str,
    service: EvaluationService = Depends(get_evaluation_service),
):
    """Get status of an evaluation task."""
    task = service.get_task_status(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return TaskStatusResponse.model_validate(task)
```

- [ ] **Step 3: Update main.py to include new routers**

Replace:
```python
from scheduler_service.api.evaluation import router as evaluation_router
app.include_router(evaluation_router)
```

With:
```python
from scheduler_service.api.triggers import router as triggers_router
from scheduler_service.api.tasks import router as tasks_router
app.include_router(triggers_router)
app.include_router(tasks_router)
```

- [ ] **Step 4: Run tests**

```bash
python -m pytest tests/test_api_evaluation.py -v
```

Expected: Tests pass (may need to update test file)

- [ ] **Step 5: Delete old evaluation.py**

```bash
rm api/evaluation.py
```

- [ ] **Step 6: Commit**

```bash
git add api/ main.py
git commit -m "refactor: split evaluation API into triggers and tasks endpoints"
```

---

## Task 15: Update Scheduler to Use Services

**Files:**
- Modify: `scheduler/evaluator.py`

- [ ] **Step 1: Update evaluator.py imports**

Replace:
```python
from scheduler_service.repositories.test_case_repo import TestCaseRepo
from scheduler_service.repositories.source_data_repo import SourceDataRepo
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.repositories.eval_result_repo import EvalResultRepo
```

With:
```python
from scheduler_service.core.evaluation_service import EvaluationService
from scheduler_service.repositories.eval_task_repo import EvalTaskRepo
from scheduler_service.repositories.eval_result_repo import EvalResultRepo
```

- [ ] **Step 2: Update evaluator to use service**

In `run_evaluation` function, replace direct repo usage with service calls where appropriate.

- [ ] **Step 3: Run tests**

```bash
python -m pytest tests/test_evaluator.py -v
```

Expected: All tests pass

- [ ] **Step 4: Commit**

```bash
git add scheduler/evaluator.py
git commit -m "refactor: update scheduler to use service layer"
```

---

## Task 16: Extract Logging Utilities

**Files:**
- Create: `utils/logging.py`
- Modify: `utils/__init__.py`

- [ ] **Step 1: Create logging.py**

```python
# utils/logging.py
import logging
from typing import Any


def get_logger(name: str) -> logging.Logger:
    """Get a configured logger instance."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


def log_error(logger: logging.Logger, message: str, error: Exception, **context: Any):
    """Log an error with context."""
    logger.error(f"{message}: {error}", extra=context, exc_info=True)


def log_info(logger: logging.Logger, message: str, **context: Any):
    """Log info with context."""
    logger.info(message, extra=context)
```

- [ ] **Step 2: Update utils/__init__.py**

```python
# utils/__init__.py
from scheduler_service.utils.logging import get_logger, log_error, log_info

__all__ = ["get_logger", "log_error", "log_info"]
```

- [ ] **Step 3: Update scheduler/evaluator.py to use logging utils**

Add at top:
```python
from scheduler_service.utils.logging import get_logger, log_error, log_info

logger = get_logger(__name__)
```

Replace print statements with logger calls.

- [ ] **Step 4: Commit**

```bash
git add utils/ scheduler/
git commit -m "feat: add logging utilities"
```

---

## Task 17: Update All Tests

**Files:**
- Modify: All test files in `tests/`

- [ ] **Step 1: Update test imports**

Find and replace old imports with new ones across all test files:
- `scheduler_service.db.test_cases` → `scheduler_service.repositories.test_case_repo`
- `scheduler_service.db.tables` → `scheduler_service.models.tables`
- `scheduler_service.models` → `scheduler_service.schemas.*`

```bash
cd tests && grep -r "from scheduler_service.db" --include="*.py" | cut -d: -f1 | sort -u
```

- [ ] **Step 2: Update each test file individually**

For each file found, update imports to use new structure.

- [ ] **Step 3: Run full test suite**

```bash
python -m pytest tests/ -v --tb=short
```

Expected: All tests pass

- [ ] **Step 4: Commit**

```bash
git add tests/
git commit -m "test: update all tests to use new architecture"
```

---

## Task 18: Create Architecture Documentation

**Files:**
- Create: `docs/architecture.md`

- [ ] **Step 1: Create architecture.md**

```markdown
# Scheduler Service Architecture

## Overview

The scheduler service follows a classic 4-layer architecture with clear separation of concerns.

## Layers

### 1. API Layer (`api/`)
- **Responsibility:** HTTP request/response handling
- **Files:** `test_cases.py`, `triggers.py`, `tasks.py`, `dependencies.py`
- **Dependencies:** Core layer (services)
- **No direct access to:** Repositories, Database

### 2. Core Layer (`core/`)
- **Responsibility:** Business logic and orchestration
- **Files:** `test_case_service.py`, `evaluation_service.py`
- **Dependencies:** Repository layer
- **No direct access to:** API layer, Database connection

### 3. Repository Layer (`repositories/`)
- **Responsibility:** Data access and persistence
- **Files:** `base.py`, `test_case_repo.py`, `source_data_repo.py`, `eval_task_repo.py`, `eval_result_repo.py`
- **Dependencies:** Models layer
- **No direct access to:** Core layer, API layer

### 4. Models Layer (`models/`)
- **Responsibility:** Database schema definitions
- **Files:** `tables.py`
- **Dependencies:** SQLAlchemy
- **No dependencies on:** Any other layer

## Supporting Modules

### Schemas (`schemas/`)
- Pydantic models for API request/response validation
- Files: `test_case.py`, `evaluation.py`, `common.py`

### Clients (`clients/`)
- External service clients (HTTP, gRPC, etc.)
- Files: `eval_client.py`

### Database (`database/`)
- Database connection management
- Files: `connection.py`

### Utils (`utils/`)
- Shared utilities (logging, helpers)
- Files: `logging.py`

### Scheduler (`scheduler/`)
- Background job scheduling and execution
- Files: `cron.py`, `evaluator.py`

## Dependency Flow

```
API Layer
    ↓ (uses)
Core Layer
    ↓ (uses)
Repository Layer
    ↓ (uses)
Models Layer
```

## Key Principles

1. **Single Responsibility:** Each layer has one clear purpose
2. **Dependency Inversion:** Higher layers depend on abstractions, not implementations
3. **Separation of Concerns:** Business logic separated from data access and HTTP handling
4. **Testability:** Each layer can be tested independently with mocks
5. **Maintainability:** Changes in one layer don't cascade to others

## Testing Strategy

- **Unit Tests:** Test each layer independently with mocked dependencies
- **Integration Tests:** Test layer interactions with real database
- **API Tests:** Test HTTP endpoints end-to-end

## Migration Notes

This architecture was refactored from a flat structure to improve:
- Code organization and discoverability
- Testability and maintainability
- Separation of concerns
- Scalability for future features
```

- [ ] **Step 2: Commit**

```bash
git add docs/architecture.md
git commit -m "docs: add architecture documentation"
```

---

## Task 19: Final Verification and Commit

**Files:**
- All files

- [ ] **Step 1: Run full test suite**

```bash
python -m pytest tests/ -v --cov=. --cov-report=term-missing
```

Expected: All tests pass with good coverage

- [ ] **Step 2: Check for unused imports**

```bash
find . -name "*.py" -not -path "./.venv/*" -not -path "./tests/*" | xargs python -m pyflakes
```

Expected: No errors

- [ ] **Step 3: Verify directory structure**

```bash
tree -L 2 -I '__pycache__|*.pyc|.venv|.git'
```

Expected structure:
```
.
├── api/
│   ├── dependencies.py
│   ├── tasks.py
│   ├── test_cases.py
│   └── triggers.py
├── clients/
│   └── eval_client.py
├── core/
│   ├── evaluation_service.py
│   └── test_case_service.py
├── database/
│   └── connection.py
├── docs/
│   └── architecture.md
├── models/
│   └── tables.py
├── repositories/
│   ├── base.py
│   ├── eval_result_repo.py
│   ├── eval_task_repo.py
│   ├── source_data_repo.py
│   └── test_case_repo.py
├── scheduler/
│   ├── cron.py
│   └── evaluator.py
├── schemas/
│   ├── common.py
│   ├── evaluation.py
│   └── test_case.py
├── tests/
├── utils/
│   └── logging.py
├── config.py
├── main.py
└── requirements.txt
```

- [ ] **Step 4: Run the application**

```bash
python main.py
```

Expected: Server starts without errors

- [ ] **Step 5: Test API endpoints**

```bash
curl http://localhost:8000/api/v1/test-cases
```

Expected: 200 response

- [ ] **Step 6: Create final commit**

```bash
git status
git add -A
git commit -m "refactor: complete layered architecture migration

- Implemented 4-layer architecture (API, Core, Repository, Models)
- Separated Pydantic schemas from SQLAlchemy models
- Added service layer for business logic
- Created base repository pattern
- Extracted logging utilities
- Updated all tests
- Added architecture documentation"
```

- [ ] **Step 7: Create summary**

Document completed:
- ✅ Directory structure created
- ✅ Models moved and organized
- ✅ Schemas split by domain
- ✅ Repositories moved and refactored
- ✅ Database connection relocated
- ✅ Service layer implemented
- ✅ API refactored to use services
- ✅ Scheduler updated
- ✅ Utilities extracted
- ✅ Tests updated
- ✅ Documentation created
- ✅ All tests passing

---

**End of Implementation Plan**
