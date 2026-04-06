# Scheduler Service Refactoring Design

**Date:** 2026-04-05  
**Status:** Approved  
**Author:** Architecture Review

## Executive Summary

This document outlines a comprehensive refactoring of the scheduler_service codebase to implement a classic layered architecture with clear separation of concerns. The refactoring addresses current issues with coupling, mixed responsibilities, and lack of service layer abstraction.

## Current Problems

1. **Tight Coupling**: API routes directly instantiate repositories and contain business logic
2. **Mixed Responsibilities**: Database repositories (test_cases.py, eval_tasks.py, etc.) are mixed with table definitions in the db/ folder
3. **No Service Layer**: Business logic is scattered between API routes, evaluator, and repositories with no clear orchestration layer
4. **Confusing Naming**: `models.py` contains Pydantic schemas (DTOs), not database models

## Goals

1. Implement clear layer boundaries with single responsibilities
2. Improve testability by enabling easy mocking of dependencies
3. Enable code reusability across API, scheduler, and future CLI interfaces
4. Follow industry-standard architecture patterns
5. Maintain backward compatibility during migration

## Architecture Overview

### Layered Architecture Pattern

We will implement a classic 4-layer architecture:

```
┌─────────────────────────────────────────┐
│         API Layer (HTTP)                │  ← Request/Response handling
├─────────────────────────────────────────┤
│         Core Layer (Services)           │  ← Business logic orchestration
├─────────────────────────────────────────┤
│    Repository Layer (Data Access)       │  ← CRUD operations
├─────────────────────────────────────────┤
│      Models Layer (Database)            │  ← SQLAlchemy ORM
└─────────────────────────────────────────┘
```

### Directory Structure

```
scheduler_service/
├── api/                    # HTTP layer - FastAPI routes
│   ├── __init__.py
│   ├── dependencies.py     # Dependency injection helpers
│   ├── test_cases.py       # Test case CRUD endpoints
│   ├── triggers.py         # Manual evaluation trigger endpoint
│   ├── tasks.py            # Task status query endpoint
│   └── mock_eval.py        # Mock evaluation service (testing only)
│
├── core/                   # Business logic layer
│   ├── __init__.py
│   ├── test_case_service.py    # Test case business logic
│   └── evaluation_service.py   # Evaluation orchestration
│
├── repositories/           # Data access layer
│   ├── __init__.py
│   ├── base.py             # Base repository pattern
│   ├── test_case_repo.py   # Test case data access
│   ├── source_data_repo.py # Source data access
│   ├── eval_task_repo.py   # Task data access
│   └── eval_result_repo.py # Result data access
│
├── models/                 # Database models
│   ├── __init__.py
│   └── tables.py           # SQLAlchemy ORM models
│
├── schemas/                # API contracts (DTOs)
│   ├── __init__.py
│   ├── test_case.py        # Test case request/response schemas
│   ├── evaluation.py       # Evaluation request/response schemas
│   └── common.py           # Shared schemas (pagination, errors)
│
├── clients/                # External service clients
│   ├── __init__.py
│   └── eval_client.py      # External evaluation service HTTP client
│
├── database/               # Database infrastructure
│   ├── __init__.py
│   └── connection.py       # Connection management, session factory
│
├── scheduler/              # Background job scheduling
│   ├── __init__.py
│   ├── cron.py             # Cron job setup
│   └── evaluator.py        # Evaluation executor (batch processing)
│
├── utils/                  # Shared utilities
│   ├── __init__.py
│   └── logging.py          # Logging configuration
│
├── config.py               # Application configuration
├── main.py                 # Application entry point
└── tests/                  # Test suite
```

## Layer Responsibilities

### API Layer (api/)

**Purpose:** Handle HTTP concerns only

**Responsibilities:**
- Receive and validate HTTP requests (Pydantic validation)
- Call appropriate service methods
- Map service results to HTTP responses
- Handle HTTP status codes
- Format error responses

**Should NOT:**
- Contain business logic
- Directly access repositories
- Perform database queries
- Make external HTTP calls

**Example:**
```python
@router.post("/api/v1/test-cases", status_code=201)
def create_test_case(body: TestCaseCreate, request: Request):
    service = get_test_case_service(request)
    try:
        result = service.create_test_case(body)
        return TestCaseCreatedResponse.model_validate(result)
    except DuplicateProjectError as e:
        raise HTTPException(status_code=409, detail=e.to_dict())
```

### Core Layer (core/)

**Purpose:** Business logic orchestration

**Responsibilities:**
- Implement business rules and validation
- Orchestrate multiple repository calls
- Manage transactions
- Transform data between layers
- Coordinate external service calls via clients
- Handle domain-specific errors

**Should NOT:**
- Handle HTTP requests/responses
- Perform direct database queries (use repositories)
- Know about HTTP status codes

**Services:**

#### TestCaseService
- `create_test_case(data)` - Validate and create test case
- `get_test_case(id)` - Retrieve single test case
- `list_test_cases(filters, pagination)` - List with filters
- `update_test_case(id, data)` - Update test case
- `delete_test_case(id)` - Delete test case

#### EvaluationService
- `trigger_evaluation(test_case_id)` - Manually trigger evaluation
- `execute_evaluation(test_case)` - Run evaluation workflow
- `get_task_status(task_id)` - Query task status
- `process_evaluation_batch(test_case)` - Batch processing logic

**Example:**
```python
class TestCaseService:
    def __init__(self, repo: TestCaseRepository):
        self.repo = repo
    
    def create_test_case(self, data: TestCaseCreate) -> TestCase:
        # Business logic: check for duplicates
        existing = self.repo.get_by_project_name(data.project_name)
        if existing:
            raise DuplicateProjectError(f"Project {data.project_name} already exists")
        
        # Business logic: validate metrics
        self._validate_metrics(data.metrics)
        
        # Delegate to repository
        return self.repo.create(data)
```

### Repository Layer (repositories/)

**Purpose:** Pure data access (CRUD operations)

**Responsibilities:**
- Construct database queries
- Perform CRUD operations
- Return ORM model instances
- Handle database-specific errors

**Should NOT:**
- Contain business logic
- Manage transactions (handled by service layer)
- Return Pydantic schemas (return ORM models)
- Make external HTTP calls

**Base Repository Pattern:**
```python
class BaseRepository:
    def __init__(self, session: Session):
        self.session = session
    
    def get_by_id(self, model_class, id: str):
        return self.session.query(model_class).filter_by(id=id).first()
```

**Repositories:**
- `TestCaseRepository` - Test case CRUD
- `SourceDataRepository` - Source data CRUD
- `EvalTaskRepository` - Task CRUD
- `EvalResultRepository` - Result CRUD

### Models Layer (models/)

**Purpose:** Database table definitions

**Responsibilities:**
- Define SQLAlchemy ORM models
- Define table schemas, columns, indexes
- Define relationships between tables

**Should NOT:**
- Contain business logic
- Perform queries

### Schemas Layer (schemas/)

**Purpose:** API contracts (Data Transfer Objects)

**Responsibilities:**
- Define request/response structures
- Define validation rules
- Handle serialization/deserialization

**Should NOT:**
- Contain business logic
- Perform database operations

**Schema Files:**
- `test_case.py` - TestCaseCreate, TestCaseUpdate, TestCaseResponse, etc.
- `evaluation.py` - TriggerEvaluationRequest, TaskStatusResponse, etc.
- `common.py` - PaginatedResponse, ErrorResponse, etc.

## Request Flow Example

**Scenario:** User creates a new test case via `POST /api/v1/test-cases`

1. **API Layer** (`api/test_cases.py`)
   - Receives HTTP request
   - Pydantic validates request body → `TestCaseCreate`
   - Gets service from dependency injection
   - Calls `service.create_test_case(body)`
   - Converts result to `TestCaseCreatedResponse`
   - Returns HTTP 201 response

2. **Core Layer** (`core/test_case_service.py`)
   - Receives `TestCaseCreate` data
   - Checks for duplicate project name via `repo.get_by_project_name()`
   - Validates metrics are in allowed list
   - Calls `repo.create(data)`
   - Returns `TestCase` ORM model

3. **Repository Layer** (`repositories/test_case_repo.py`)
   - Receives `TestCaseCreate` data
   - Creates `TestCase` ORM instance
   - Adds to session and commits
   - Returns `TestCase` ORM model

4. **Models Layer** (`models/tables.py`)
   - SQLAlchemy ORM handles INSERT query
   - Returns persisted `TestCase` instance

## Migration Strategy

### Phase 1: Create Structure (No Code Changes)
- Create new directories: `core/`, `repositories/`, `models/`, `schemas/`, `clients/`, `database/`, `utils/`
- Keep existing code intact

### Phase 2: Move & Split Models
- Move `db/tables.py` → `models/tables.py`
- Split `models.py` → `schemas/` (separate files by domain)
- Update all imports
- Run tests

### Phase 3: Move Repositories
- Move `db/test_cases.py` → `repositories/test_case_repo.py`
- Move `db/source_data.py` → `repositories/source_data_repo.py`
- Move `db/eval_tasks.py` → `repositories/eval_task_repo.py`
- Move `db/eval_results.py` → `repositories/eval_result_repo.py`
- Create `repositories/base.py` with common patterns
- Update imports, run tests

### Phase 4: Move Database Connection
- Move `db/connection.py` → `database/connection.py`
- Update imports
- Delete empty `db/` folder

### Phase 5: Rename http_client → clients
- Rename `http_client/` → `clients/`
- Update all imports
- Run tests

### Phase 6: Create Service Layer
- Create `core/test_case_service.py`
- Extract business logic from `api/test_cases.py` into service
- Create `core/evaluation_service.py`
- Extract logic from `api/evaluation.py` into service
- Services use repositories, not direct DB access

### Phase 7: Refactor API Routes
- Update `api/test_cases.py` to call services instead of repos
- Update `api/evaluation.py` to call services
- Create `api/dependencies.py` for DI helpers
- Split `api/evaluation.py` → `api/triggers.py` + `api/tasks.py`
- API routes become thin - just HTTP handling

### Phase 8: Update Scheduler
- Update `scheduler/cron.py` to use `evaluation_service`
- Update `scheduler/evaluator.py` to use repositories
- Remove direct DB access from scheduler

### Phase 9: Extract Utilities
- Move logging setup from `main.py` → `utils/logging.py`
- Add any shared utilities to `utils/`

### Phase 10: Update Tests & Documentation
- Update all test imports
- Add tests for new service layer
- Create documentation in `docs/`
- Run full test suite
- Verify end-to-end functionality

## Migration Safety Rules

1. **Run tests after each phase** - Don't proceed if tests fail
2. **Commit after each phase** - Enable easy rollback
3. **Update imports immediately** - Don't accumulate broken imports
4. **Keep old code until new code works** - Parallel implementation if needed
5. **One layer at a time** - Don't refactor multiple layers simultaneously

## Testing Strategy

### Unit Testing by Layer

**API Layer Tests:**
- Mock service layer
- Test HTTP request/response handling
- Test validation errors
- Test status code mapping

**Service Layer Tests:**
- Mock repository layer
- Test business logic
- Test error handling
- Test transaction management

**Repository Layer Tests:**
- Use test database or in-memory SQLite
- Test CRUD operations
- Test query correctness
- Test error handling

**Integration Tests:**
- Test full request flow through all layers
- Use test database
- Verify end-to-end functionality

## Documentation to Create

1. **docs/architecture.md** - Overall architecture explanation with diagrams
2. **docs/layers.md** - Detailed layer responsibilities and examples
3. **docs/development-guide.md** - How to add new features following the architecture
4. **docs/testing-guide.md** - How to test each layer with examples
5. **docs/migration-log.md** - Record of changes made during refactoring

## Benefits

1. **Testability**: Each layer can be tested independently with mocks
2. **Maintainability**: Clear boundaries make changes predictable and localized
3. **Reusability**: Core services can be called from API, scheduler, CLI, or tests
4. **Scalability**: Easy to add new features without touching existing layers
5. **Industry Standard**: Familiar pattern for any developer joining the project
6. **Reduced Coupling**: Changes in one layer don't cascade to others
7. **Clear Ownership**: Each layer has a single, well-defined responsibility

## Risks & Mitigations

**Risk:** Breaking existing functionality during migration  
**Mitigation:** Incremental migration with tests after each phase, commit after each phase

**Risk:** Import errors accumulating  
**Mitigation:** Update imports immediately after moving files

**Risk:** Confusion about layer boundaries  
**Mitigation:** Clear documentation, code reviews, examples in docs/

**Risk:** Over-engineering for simple operations  
**Mitigation:** Keep service methods simple, don't add unnecessary abstraction

## Success Criteria

1. All tests pass after migration
2. No business logic in API routes
3. No direct database access outside repositories
4. Service layer can be used from multiple entry points (API, scheduler, CLI)
5. Each layer has clear, single responsibility
6. Documentation is complete and accurate
7. Code coverage maintained or improved

## Timeline Estimate

- Phase 1-5 (Structure & Moves): 2-3 hours
- Phase 6-7 (Service Layer & API Refactor): 4-5 hours
- Phase 8-9 (Scheduler & Utils): 1-2 hours
- Phase 10 (Tests & Docs): 2-3 hours

**Total:** 9-13 hours of focused development time

## Conclusion

This refactoring will transform the scheduler_service from a tightly-coupled codebase with mixed responsibilities into a well-structured, maintainable application following industry best practices. The layered architecture provides clear boundaries, improves testability, and sets the foundation for future growth.
