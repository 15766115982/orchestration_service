# Scheduler Service Architecture

## Overview

The Scheduler Service follows a clean, layered architecture pattern with clear separation of concerns. This document describes the four-layer architecture and how components interact.

## Architecture Layers

### 1. API Layer (`api/`)

The API layer handles HTTP requests and responses. It defines FastAPI routers and endpoints.

**Responsibilities:**
- Request validation and parsing
- Response formatting
- HTTP error handling
- Dependency injection setup

**Key Files:**
- `test_cases.py` - Test case CRUD endpoints
- `triggers.py` - Evaluation trigger endpoints
- `tasks.py` - Task status endpoints
- `dependencies.py` - FastAPI dependency injection functions
- `mock_eval.py` - Mock evaluation endpoints for testing

**Design Principles:**
- Endpoints are thin - they delegate business logic to the service layer
- Use FastAPI's `Depends()` for dependency injection
- Convert service exceptions to appropriate HTTP status codes

### 2. Core/Service Layer (`core/`)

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
- Services raise domain exceptions (ValueError, etc.) that the API layer converts to HTTP errors
- Services are stateless and can be instantiated per request

### 3. Repository Layer (`repositories/`)

The repository layer provides data access abstractions over the database.

**Responsibilities:**
- Database queries and mutations
- Data mapping between ORM models and domain objects
- Query optimization

**Key Files:**
- `base_repository.py` - Base repository with common operations
- `test_case_repo.py` - Test case data access
- `source_data_repo.py` - Source data access
- `eval_task_repo.py` - Evaluation task access
- `eval_result_repo.py` - Evaluation result access

**Design Principles:**
- Repositories work with SQLAlchemy ORM models
- Each repository focuses on a single table/entity
- Repositories are instantiated with a session and don't manage transactions

### 4. Models/Data Layer (`models/`)

The data layer defines database schemas and ORM models.

**Responsibilities:**
- Database table definitions
- Column types and constraints
- Relationships between tables

**Key Files:**
- `tables.py` - SQLAlchemy ORM models (TestCase, SourceData, EvalTask, EvalResult)

**Design Principles:**
- Models are pure data structures with minimal logic
- Use SQLAlchemy declarative base
- Define relationships but avoid circular dependencies

## Supporting Components

### Schemas (`schemas/`)

Pydantic models for request/response validation and serialization.

**Key Files:**
- `test_case.py` - Test case schemas
- `evaluation.py` - Evaluation request/response schemas
- `common.py` - Shared schemas (pagination, etc.)

### Clients (`clients/`)

External service clients for making HTTP requests.

**Key Files:**
- `eval_client.py` - Client for evaluation service API

### Scheduler (`scheduler/`)

Background job scheduling and execution.

**Key Files:**
- `cron.py` - APScheduler setup and periodic jobs
- `evaluator.py` - Evaluation execution engine

### Database (`database/`)

Database connection and session management.

**Key Files:**
- `connection.py` - Database class with session management

### Utils (`utils/`)

Shared utility functions.

**Key Files:**
- `logging.py` - Logging helper functions

## Data Flow

### Example: Creating a Test Case

```
1. Client → POST /api/v1/test-cases
2. API Layer (test_cases.py) → validates request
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

- Sessions are created at the API layer via dependencies
- Services and repositories receive sessions but don't create or close them
- This ensures proper transaction boundaries and resource cleanup

## Testing Strategy

Each layer has its own test suite:

- **API Layer**: Integration tests using FastAPI TestClient
- **Service Layer**: Unit tests with mocked repositories
- **Repository Layer**: Integration tests with test database
- **Models Layer**: Basic validation tests

## Future Enhancements

Potential improvements to the architecture:

1. **Add Domain Models**: Introduce domain models separate from ORM models for better encapsulation
2. **Event System**: Add domain events for cross-service communication
3. **CQRS Pattern**: Separate read and write models for better scalability
4. **API Versioning**: Support multiple API versions simultaneously
