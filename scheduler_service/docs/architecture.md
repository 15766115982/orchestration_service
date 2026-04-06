# Scheduler Service Architecture

## Overview

The Scheduler Service follows a clean, layered architecture pattern with clear separation of concerns. This document describes the four-layer architecture and how components interact.

## Architecture Layers

### 1. API Layer (`app/api/`)

The API layer handles HTTP requests and responses. It defines FastAPI routers and endpoints.

**Responsibilities:**
- Request validation and parsing (Pydantic models)
- Response formatting
- HTTP error handling
- Dependency injection setup

**Key Files:**
- `test_cases.py` - Test case CRUD endpoints
- `triggers.py` - Manual evaluation trigger endpoint
- `tasks.py` - Task status query endpoint
- `mock_eval.py` - Mock evaluation endpoints for development/testing
- `health.py` - Health check endpoint
- `dependencies.py` - FastAPI dependency injection functions

**Design Principles:**
- Endpoints are thin - they delegate business logic to the service layer
- Use FastAPI's `Depends()` for dependency injection
- Convert service exceptions to appropriate HTTP status codes
- Return Pydantic response models

### 2. Core/Service Layer (`app/core/`)

The service layer contains business logic and orchestrates operations across repositories.

**Responsibilities:**
- Business logic implementation
- Transaction management
- Cross-repository coordination
- Domain validation

**Key Files:**
- `test_case_service.py` - Test case business logic
- `evaluation_service.py` - Evaluation orchestration logic

**Design Principles:**
- Services receive a database session and create their own repository instances
- Services raise domain exceptions (DuplicateProjectError, NotFoundError) that the API layer converts to HTTP errors
- Services are stateless and can be instantiated per request

### 3. Repository Layer (`app/repositories/`)

The repository layer provides data access abstractions over the database.

**Responsibilities:**
- Database queries and mutations
- Data mapping between ORM models and domain objects
- Query optimization

**Key Files:**
- `base.py` - Base repository with common CRUD operations
- `test_case_repo.py` - Test case data access
- `source_data_repo.py` - Source data access
- `eval_task_repo.py` - Evaluation task access
- `eval_result_repo.py` - Evaluation result access

**Design Principles:**
- Repositories work with SQLAlchemy ORM models
- Each repository focuses on a single table/entity
- Repositories inherit from `BaseRepository[T]` for common operations
- Repositories are instantiated with a session and don't manage transactions

### 4. Models/Data Layer (`app/models/`)

The data layer defines database schemas and ORM models.

**Responsibilities:**
- Database table definitions
- Column types and constraints
- Relationships between tables

**Key Files:**
- `tables.py` - SQLAlchemy ORM models (TestCase, SourceData, EvalTask, EvalResult)
- `enums.py` - Enumeration definitions

**Design Principles:**
- Models are pure data structures with minimal logic
- Use SQLAlchemy 2.0 declarative base with `Mapped` and `mapped_column`
- Define relationships but avoid circular dependencies

## Supporting Components

### Schemas (`app/schemas/`)

Pydantic models for request/response validation and serialization.

**Key Files:**
- `test_case.py` - Test case schemas (TestCaseCreate, TestCaseUpdate, TestCaseResponse)
- `evaluation.py` - Evaluation request/response schemas
- `common.py` - Shared schemas (PaginatedResponse, ErrorResponse)

### Clients (`app/clients/`)

External service clients for making HTTP requests.

**Key Files:**
- `eval_client.py` - Client for evaluation service API with retry logic

### Scheduler (`app/scheduler/`)

Background job scheduling and execution.

**Key Files:**
- `cron.py` - APScheduler setup and periodic jobs
- `evaluator.py` - Evaluation execution engine with batch processing

### Database (`app/database/`)

Database connection and session management.

**Key Files:**
- `connection.py` - Database class with session management and `session_scope()`

### Utils (`app/utils/`)

Shared utility functions.

**Key Files:**
- `config.py` - Configuration loading (environment variables + YAML)
- `logging.py` - Logging helper functions

### Exceptions (`app/exceptions.py`)

Custom exception classes.

**Key Classes:**
- `DuplicateProjectError` - Raised when project name already exists
- `NotFoundError` - Raised when resource is not found

## Data Flow

### Example: Creating a Test Case

```
1. Client → POST /api/v1/test-cases
2. API Layer (test_cases.py) → validates request with Pydantic
3. API Layer → calls TestCaseService.create_test_case()
4. Service Layer → calls TestCaseRepo.create()
5. Repository Layer → creates ORM model and commits to DB
6. Repository Layer → returns TestCase model
7. Service Layer → returns TestCase model
8. API Layer → converts to TestCaseCreatedResponse and returns JSON
```

### Example: Triggering Evaluation

```
1. Client → POST /api/v1/trigger-evaluation
2. API Layer (triggers.py) → validates request
3. API Layer → creates Evaluator with session and eval_client
4. Evaluator → queries SourceDataRepo for unevaluated items
5. Evaluator → creates tasks via EvalTaskRepo
6. Evaluator → executes evaluations concurrently via EvalClient
7. Evaluator → stores results via EvalResultRepo
8. API Layer → returns success response with task count
```

### Example: Scheduled Evaluation Scan

```
1. APScheduler → triggers scan_and_evaluate()
2. Cron → queries TestCaseRepo.get_due_for_evaluation()
3. For each due test case:
   a. Evaluator → processes batch of source data
   b. Evaluator → creates eval tasks
   c. EvalClient → calls evaluation service
   d. Evaluator → stores results
4. Cron → updates last_eval_time for completed cases
```

## Design Decisions

### Why Four Layers?

- **Separation of Concerns**: Each layer has a single, well-defined responsibility
- **Testability**: Layers can be tested independently with mocks
- **Maintainability**: Changes to one layer don't cascade to others
- **Flexibility**: Easy to swap implementations (e.g., different databases)

### Why Services AND Repositories?

- **Services** handle business logic and orchestration across multiple repositories
- **Repositories** handle data access for a single entity
- This separation keeps repositories simple and focused while allowing complex business logic in services

### Dependency Injection

FastAPI's `Depends()` is used to inject services into API endpoints. This:
- Makes testing easier (can inject mocks)
- Ensures proper session management
- Keeps endpoint code clean

### Session Management

- Sessions are created at the API layer via `get_session()` dependency
- Services and repositories receive sessions but don't create or close them
- `session_scope()` context manager ensures proper cleanup
- This ensures proper transaction boundaries and resource cleanup

### Configuration Management

Configuration is loaded from:
1. Environment variables (via Pydantic Settings)
2. Optional YAML config file (for backward compatibility)

Environment variables take precedence. See `app/utils/config.py` for details.

## Testing Strategy

Each layer has its own test suite:

- **API Layer**: Integration tests using FastAPI TestClient (`test_api_*.py`)
- **Service Layer**: Unit tests with mocked repositories (`test_*_service.py`)
- **Repository Layer**: Integration tests with test database (`test_db_*.py`)
- **Scheduler**: Unit tests with mocked dependencies (`test_scheduler_*.py`)

### Test Files

```
tests/
├── conftest.py                   # Pytest fixtures
├── test_api_test_cases.py        # API layer tests
├── test_api_evaluation.py        # Evaluation API tests
├── test_db_test_cases.py         # Repository layer tests
├── test_db_eval_tasks.py         # Task repository tests
├── test_db_eval_results.py       # Result repository tests
├── test_db_source_data.py        # Source data repository tests
├── test_db_tables.py             # Model tests
├── test_test_case_service.py     # Service layer tests
├── test_evaluation_service.py    # Evaluation service tests
├── test_eval_client.py           # HTTP client tests
├── test_evaluator.py             # Evaluator tests
├── test_scheduler_cron.py        # Scheduler tests
├── test_config_security.py       # Configuration security tests
└── test_health.py                # Health check tests
```

## Project Structure

```
.
├── app/                          # Main application directory
│   ├── __init__.py
│   ├── api/                      # API Layer
│   │   ├── __init__.py
│   │   ├── test_cases.py         # Test case endpoints
│   │   ├── triggers.py           # Evaluation trigger endpoints
│   │   ├── tasks.py              # Task status endpoints
│   │   ├── mock_eval.py          # Mock evaluation endpoints
│   │   ├── health.py             # Health check endpoint
│   │   └── dependencies.py       # DI helpers
│   ├── core/                     # Service Layer
│   │   ├── __init__.py
│   │   ├── test_case_service.py
│   │   └── evaluation_service.py
│   ├── repositories/             # Repository Layer
│   │   ├── __init__.py
│   │   ├── base.py               # Base repository
│   │   ├── test_case_repo.py
│   │   ├── source_data_repo.py
│   │   ├── eval_task_repo.py
│   │   └── eval_result_repo.py
│   ├── models/                   # Data Layer
│   │   ├── __init__.py
│   │   ├── tables.py             # ORM models
│   │   └── enums.py              # Enumerations
│   ├── schemas/                  # Pydantic Schemas
│   │   ├── __init__.py
│   │   ├── test_case.py
│   │   ├── evaluation.py
│   │   └── common.py
│   ├── clients/                  # External clients
│   │   ├── __init__.py
│   │   └── eval_client.py
│   ├── scheduler/                # Background jobs
│   │   ├── __init__.py
│   │   ├── cron.py               # APScheduler setup
│   │   └── evaluator.py          # Batch evaluator
│   ├── database/                 # DB connection
│   │   ├── __init__.py
│   │   └── connection.py
│   ├── utils/                    # Utilities
│   │   ├── config.py             # Configuration
│   │   └── logging.py            # Logging helpers
│   └── exceptions.py             # Custom exceptions
├── tests/                        # Test suite
├── docs/                         # Documentation
├── main.py                       # Application entry point
├── config.yaml                   # Configuration file
├── requirements.txt              # Dependencies
└── create_tables.sql             # Database DDL
```

## Future Enhancements

Potential improvements to the architecture:

1. **Add Domain Models**: Introduce domain models separate from ORM models for better encapsulation
2. **Event System**: Add domain events for cross-service communication
3. **CQRS Pattern**: Separate read and write models for better scalability
4. **API Versioning**: Support multiple API versions simultaneously
5. **Caching Layer**: Add Redis caching for frequently accessed data
6. **Metrics Collection**: Integrate Prometheus metrics for observability
