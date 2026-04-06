# Scheduler Service

A scheduling service for the LLM evaluation system, responsible for managing evaluation test cases, periodically scanning data pending evaluation, batch-calling the evaluation service, and writing back results.

## Quick Start

### Option 1: Using SQLite (Recommended for Local Development and Testing)

```bash
# Activate virtual environment
source .venv/Scripts/activate  # Windows
# source .venv/bin/activate    # Linux/Mac

# Install dependencies (No C++ compiler tools required on Windows)
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection
pip install pydantic-core==2.41.5

# Modify config.yaml to use SQLite
database:
  url: "sqlite:///./eval_system.db"

# Start the service (Default port 8002)
python -m main
```

### Option 2: Using MySQL (Production Environment)

```bash
# Install dependencies (C++ compiler tools required)
pip install -r requirements.txt

# Configure database (Modify config.yaml or set environment variables)
export DATABASE_URL="mysql+pymysql://user:pass@localhost:3306/eval_system"

# Start the service (Default port 8002)
python -m main
```

Visit http://localhost:8002/docs to view the Swagger API documentation after the service starts.

**Note:** Using MySQL on Windows requires installing [Microsoft Visual C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/).

## Architecture Overview

```
Intermediate Table (MySQL/SQLite)
    ↑↓ (Read cases and source data / Write tasks and results)
Scheduler Service (This Service)
    ↓ (HTTP batch calls)
Evaluation Service (Port 8001)
    ↓
LLM Provider (OpenAI / Anthropic / Local Model)
```

### Core Workflow

1. **Periodic Scanning** — Checks the case table every 30 minutes to find cases needing evaluation
2. **Data Retrieval** — Pulls unevaluated data from the source data table (`is_evaluated=false`)
3. **Task Creation** — Creates evaluation tasks for each metric of each data item
4. **Concurrent Calls** — Uses httpx for async concurrent calls to the evaluation service (concurrency configurable)
5. **Result Writing** — Writes evaluation results to the result table, updates task and data status

## API Endpoints

### Test Case Management

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/test-cases` | Create evaluation case (project_name deduplication) |
| GET | `/api/v1/test-cases` | Query case list (supports pagination and is_active filter) |
| GET | `/api/v1/test-cases/{id}` | Query single case details |
| PUT | `/api/v1/test-cases/{id}` | Update case configuration |

### Evaluation Operations

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/trigger-evaluation` | Manually trigger evaluation (bypasses scheduled task) |
| GET | `/api/v1/tasks/{task_id}/status` | Query evaluation task status |

### Mock Evaluation Endpoints (For Development)

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/evaluate` | Mock evaluation interface, returns random score |
| GET | `/api/v1/metrics` | Returns list of supported evaluation metrics |
| POST | `/api/v1/mock/trigger-test` | Mock trigger test, creates complete test data and executes evaluation |

Mock endpoints are enabled via `mock_eval.enabled: true` and should be disabled in production.

### Health Check

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Service health check endpoint |

## Configuration

### config.yaml

```yaml
service:
  port: 8002
  host: "0.0.0.0"

database:
  url: "mysql+pymysql://root:root@localhost:3306/eval_system"
  # SQLite alternative: "sqlite:///./eval_system.db"

scheduler:
  scan_interval_seconds: 1800   # Scan interval (seconds)
  batch_size: 100               # Batch processing size
  max_concurrent_requests: 10   # Maximum concurrent HTTP requests
  request_timeout: 120          # HTTP request timeout (seconds)

evaluation_service:
  base_url: "http://localhost:8001"
  retry_attempts: 3
  retry_delay_seconds: 5

mock_eval:
  enabled: true                 # Enable mock evaluation endpoints in dev mode
```

### Environment Variables

| Variable | Description | Default Value |
|----------|-------------|---------------|
| `DATABASE_URL` | Database connection URL | `mysql+pymysql://root:root@localhost:3306/eval_system` |
| `SCHEDULER_HOST` | Service listening address | `0.0.0.0` |
| `SCHEDULER_PORT` | Service listening port | `8002` |
| `EVAL_SERVICE_URL` | Evaluation service address | `http://localhost:8001` |
| `MOCK_EVAL_ENABLED` | Enable mock evaluation | `true` |
| `SCHEDULER_SCAN_INTERVAL_SECONDS` | Scan interval (seconds) | `1800` |
| `SCHEDULER_BATCH_SIZE` | Batch processing size | `100` |
| `SCHEDULER_MAX_CONCURRENT_REQUESTS` | Maximum concurrent requests | `10` |
| `SCHEDULER_REQUEST_TIMEOUT` | Request timeout (seconds) | `120` |

## Database Tables

The service manages 4 tables, created automatically on startup:

- **test_cases** — Evaluation cases (project name, metrics, evaluation cycle)
- **source_data** — Source data pending evaluation (user input, model output, context, etc.)
- **eval_tasks** — Evaluation task status tracking (pending → processing → completed/failed)
- **eval_results** — Evaluation results (score, reason, details, model, duration)

See `create_tables.sql` for complete DDL.

## Project Structure

```
.
├── app/                          # Main application directory
│   ├── api/                      # API Layer (FastAPI routers)
│   │   ├── test_cases.py         # Case management endpoints
│   │   ├── triggers.py           # Evaluation trigger endpoints
│   │   ├── tasks.py              # Task status endpoints
│   │   ├── mock_eval.py          # Mock evaluation endpoints
│   │   ├── health.py             # Health check endpoint
│   │   └── dependencies.py       # Dependency injection
│   ├── core/                     # Core Service Layer (Business Logic)
│   │   ├── test_case_service.py  # Case business logic
│   │   └── evaluation_service.py # Evaluation orchestration logic
│   ├── repositories/             # Data Access Layer
│   │   ├── base.py               # Base repository class
│   │   ├── test_case_repo.py     # Case table operations
│   │   ├── source_data_repo.py   # Source data table operations
│   │   ├── eval_task_repo.py     # Task table operations
│   │   └── eval_result_repo.py   # Result table operations
│   ├── models/                   # Data Model Layer (SQLAlchemy ORM)
│   │   └── tables.py             # Database table definitions
│   ├── schemas/                  # Pydantic Schema Definitions
│   │   ├── test_case.py          # Case request/response schemas
│   │   ├── evaluation.py         # Evaluation request/response schemas
│   │   └── common.py             # Common schemas (pagination, etc.)
│   ├── clients/                  # External Service Clients
│   │   └── eval_client.py        # Evaluation service HTTP client
│   ├── scheduler/                # Scheduled Task Scheduling
│   │   ├── cron.py               # APScheduler scheduled tasks
│   │   └── evaluator.py          # Batch evaluation executor
│   ├── database/                 # Database Connection Management
│   │   └── connection.py         # Database session management
│   ├── utils/                    # Utility Functions
│   │   ├── config.py             # Configuration loading
│   │   └── logging.py            # Logging utilities
│   └── exceptions.py             # Custom exceptions
├── tests/                        # Test directory
├── docs/                         # Documentation directory
│   ├── architecture.md           # Architecture documentation
│   ├── install.md                # Installation guide
│   └── execution.md              # Execution records
├── main.py                       # Application entry point
├── config.yaml                   # Configuration file
├── requirements.txt              # Dependency list
└── create_tables.sql             # Database DDL
```

## Dependency Versions

```
fastapi==0.135.3
uvicorn==0.43.0
sqlalchemy==2.0.49
pymysql==1.1.1
pydantic==2.12.5
pydantic-settings==2.13.1
httpx==0.28.1
apscheduler==3.11.2
pyyaml==6.0.3
pytest==9.0.2
```

## Testing

```bash
# Run all tests (18+)
python -m pytest tests/ -v

# Run only API tests
python -m pytest tests/test_api_*.py -v

# Run only database layer tests
python -m pytest tests/test_db_*.py -v

# View test coverage
python -m pytest tests/ --cov=app --cov-report=html
```

Tests use SQLite in-memory database, no external dependencies required.

## Usage Examples

### Create Evaluation Case

```bash
curl -X POST http://localhost:8002/api/v1/test-cases \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "chatbot-v2",
    "metrics": ["answer_relevance", "groundedness"],
    "eval_interval_seconds": 86400
  }'
```

### Manually Trigger Evaluation

```bash
curl -X POST http://localhost:8002/api/v1/trigger-evaluation \
  -H "Content-Type: application/json" \
  -d '{"test_case_id": "<uuid>"}'
```

### Query Task Status

```bash
curl http://localhost:8002/api/v1/tasks/<task_id>/status
```

### Mock Test (Full Workflow)

```bash
curl -X POST http://localhost:8002/api/v1/mock/trigger-test
```

This endpoint creates a complete test case, generates source data, executes evaluation, and returns results.

## Documentation Index

| Document | Description |
|----------|-------------|
| [docs/architecture.md](./docs/architecture.md) | Architecture design and layer explanation |
| [docs/install.md](./docs/install.md) | Detailed installation guide and FAQ |
| [docs/execution.md](./docs/execution.md) | Execution records and operation guide |

## Reference Summary

### Tech Stack

- **Web Framework**: FastAPI 0.135.3
- **Database**: SQLAlchemy 2.0.49 + MySQL/SQLite
- **Configuration**: Pydantic Settings 2.13.1
- **Scheduling**: APScheduler 3.11.2
- **HTTP Client**: httpx 0.28.1
- **Testing**: pytest 9.0.2

### Architecture Pattern

The project adopts a classic four-layer architecture:

1. **API Layer** (`app/api/`) - HTTP request handling
2. **Core Layer** (`app/core/`) - Business logic
3. **Repository Layer** (`app/repositories/`) - Data access
4. **Models Layer** (`app/models/`) - Database models

### Security Features

- URL validation to prevent SSRF attacks
- Configuration file path traversal protection
- Database connection pool management
- Dependency injection and session management

### Development Features

- Mock evaluation endpoints for local development
- Complete database DDL scripts
- Dual support for environment variables and YAML configuration
- Automatic database table creation

## License

MIT License
