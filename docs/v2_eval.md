# LLM Evaluation System Architecture Design V2

**Date**: 2026-04-06  
**Project**: Microservices Agent/LLM Evaluation System  
**Language**: Python  
**Framework**: FastAPI

## 1. System Overview

This system is a microservices-based LLM evaluation platform for automated quality assessment of chatbots, RAG systems, and Agent workflows. It uses the LLM-as-a-Judge approach and supports multiple evaluation metrics.

### 1.1 Core Objectives

- Automated quality evaluation of agents and LLM applications
- Support for multiple evaluation metrics (relevance, accuracy, faithfulness, etc.)
- Scheduled batch evaluation without manual intervention
- Use Azure OpenAI as the evaluation model
- Persistent storage of evaluation results

### 1.2 System Components

The system consists of three independently deployable microservices:

1. **Evaluation Service** - Core evaluation engine, port 8000 ✅ **Implemented**
2. **Scheduler Service** - Task scheduling and orchestration, port 8002 ✅ **Implemented**
3. **Data Ingestion Service** - Data synchronization, port 8003 ⏳ **Pending Implementation**

## 2. Architecture Design

### 2.1 Overall Architecture

```
                    Data Ingestion Service (Pending)
                    ┌──────────────────┐
                    │  Data Ingestion  │
                    │  Service:8003    │
                    │                  │
Production DB ◄────►│  - Fetch from    │
                    │    prod DB       │
                    │  - Write to      │
                    │    source_data   │
                    │  - Writeback     │
                    │    results       │
                    └──────────────────┘
                              │
                              ▼
┌─────────────────┐     HTTP      ┌──────────────────┐
│   Scheduler     │ ◄────────────► │  Evaluation      │
│   Service       │   Batch Eval   │  Service         │
│   (Port 8002)   │                │  (Port 8000)     │
└────────┬────────┘                └──────────────────┘
         │
         │ SQLAlchemy
         ▼
┌─────────────────┐
│   Database      │
│   (MySQL/SQLite)│
│                 │
│  - test_cases   │
│  - source_data  │
│  - eval_tasks   │
│  - eval_results │
└─────────────────┘
```

### 2.2 Architecture Characteristics

- **Direct Call Mode**: Scheduler calls Evaluation Service directly via HTTP, no message queue
- **Synchronous Processing**: Evaluation Service processes requests immediately and returns results
- **Batch Concurrency**: Scheduler uses async HTTP client for concurrent calls to Evaluation Service
- **Scheduled Execution**: APScheduler for periodic evaluation scans
- **Independent Deployment**: Three services can be deployed and scaled independently
- **Mock Mode**: Supports mock evaluation for testing

### 2.3 Technology Stack

- **Web Framework**: FastAPI
- **Database**: MySQL (default) / SQLite (local development)
- **ORM**: SQLAlchemy 2.0 (using Mapped/mapped_column syntax)
- **HTTP Client**: httpx (async)
- **LLM SDK**: Azure OpenAI (openai package)
- **Task Scheduling**: APScheduler
- **Configuration**: Pydantic Settings + Environment Variables + Optional YAML

## 3. Data Model Design

### 3.1 Scheduler Service Database (Scheduler DB)

#### 3.1.1 Test Cases Table (test_cases)

Stores evaluation project configurations.

| Field | Type | Description |
|-------|------|-------------|
| id | VARCHAR(36) | Primary key, UUID |
| project_name | VARCHAR(255) | Project name, unique index |
| metrics | JSON | List of evaluation metrics, e.g., ["faithfulness", "factual_correctness"] |
| eval_interval_seconds | INTEGER | Evaluation interval in seconds, default 86400 (24 hours) |
| last_eval_time | TIMESTAMP | Last evaluation time, nullable |
| data_source_config | JSON | Data source configuration (optional, for Data Ingestion Service) |
| is_active | BOOLEAN | Whether enabled, default true |
| created_at | TIMESTAMP | Creation time, server_default=now() |
| updated_at | TIMESTAMP | Update time, auto-updated |

**Indexes**:
- UNIQUE INDEX on `project_name`
- INDEX on `is_active, last_eval_time`

#### 3.1.2 Source Data Table (source_data)

Stores raw data to be evaluated.

| Field | Type | Description |
|-------|------|-------------|
| guid | VARCHAR(36) | Primary key, UUID |
| test_case_id | VARCHAR(36) | Associated test case ID (foreign key) |
| user_input | TEXT | User input/question |
| output | TEXT | Model output/response |
| trace | JSON | Execution trace (Agent steps, tool calls, etc.) |
| context | JSON | Context information (RAG retrieved documents, etc.) |
| metadata | JSON | Other metadata (column name `metadata`, ORM mapped to `metadata_`) |
| is_evaluated | BOOLEAN | Whether evaluated, default false |
| created_at | TIMESTAMP | Data creation time |

**Indexes**:
- INDEX on `test_case_id, is_evaluated, created_at`

#### 3.1.3 Evaluation Tasks Table (eval_tasks)

Tracks evaluation task status with retry and error handling.

| Field | Type | Description |
|-------|------|-------------|
| task_id | VARCHAR(36) | Primary key, UUID |
| source_guid | VARCHAR(36) | Associated source data guid (foreign key) |
| test_case_id | VARCHAR(36) | Associated test case ID (foreign key) |
| metric | VARCHAR(100) | Evaluation metric name |
| status | VARCHAR(50) | pending/processing/completed/failed |
| retry_count | INTEGER | Retry count, default 0 |
| error_message | TEXT | Error message |
| created_at | TIMESTAMP | Task creation time |
| completed_at | TIMESTAMP | Task completion time |

**Indexes**:
- INDEX on `status, created_at`
- INDEX on `source_guid, metric`

#### 3.1.4 Evaluation Results Table (eval_results)

Stores evaluation outputs.

| Field | Type | Description |
|-------|------|-------------|
| id | VARCHAR(36) | Primary key, UUID |
| task_id | VARCHAR(36) | Associated task ID (foreign key) |
| source_guid | VARCHAR(36) | Associated source data guid (foreign key) |
| metric | VARCHAR(100) | Evaluation metric name (denormalized) |
| score | FLOAT | Score (0-1 or 0-100) |
| reason | TEXT | Score explanation/reasoning |
| details | JSON | Detailed information (sub-metrics, intermediate results, etc.) |
| model_used | VARCHAR(100) | Evaluation model used |
| eval_duration_ms | INTEGER | Evaluation duration in milliseconds |
| created_at | TIMESTAMP | Result creation time |

**Indexes**:
- INDEX on `source_guid, metric`
- INDEX on `created_at`

### 3.2 Evaluation Service Database (Evaluation Service DB)

#### 3.2.1 Evaluation Result Table (evaluation_result)

Internal evaluation result table for the Evaluation Service.

| Field | Type | Description |
|-------|------|-------------|
| eval_id | VARCHAR(36) | Primary key, evaluation ID passed by scheduler |
| task_id | VARCHAR(36) | Associated task ID (shared within batch) |
| metric_type | VARCHAR(64) | Evaluator type, e.g., "llm_judge" |
| metric_name | VARCHAR(64) | Metric name, e.g., "faithfulness" |
| status | VARCHAR(16) | success/failed |
| score | FLOAT | Score |
| reason | JSON | Structured reasoning |
| error_type | VARCHAR(64) | Error type (e.g., LLM_TIMEOUT) |
| error_message | TEXT | Error details |
| eval_latency_s | FLOAT | Evaluation duration in seconds |
| evaluated_at | TIMESTAMP | Evaluation timestamp |

#### 3.2.2 LLM Metadata Table (llm_metadata)

Stores detailed metadata for each LLM call.

| Field | Type | Description |
|-------|------|-------------|
| metadata_id | VARCHAR(36) | Primary key, UUID |
| evaluation_result_id | VARCHAR(36) | Associated evaluation result ID (foreign key) |
| judge_model | VARCHAR(128) | Model name used |
| messages | JSON | List of messages sent to LLM |
| raw_response | JSON | Raw LLM response |
| input_tokens | INTEGER | Input token count |
| output_tokens | INTEGER | Output token count |
| llm_latency_s | FLOAT | LLM call duration in seconds |
| attempt_number | SMALLINT | Retry attempt number |

**Indexes**:
- INDEX on `evaluation_result_id`

## 4. API Protocol Design

### 4.1 Evaluation Service API (Port 8000)

#### POST /api/v1/evaluation/batch

Batch evaluation endpoint, supports evaluating multiple metrics simultaneously.

**Request Body**:
```json
{
  "task_id": "uuid",
  "metrics": ["faithfulness", "factual_correctness"],
  "test_case": {
    "user_input": "What is machine learning?",
    "output": "Machine learning is...",
    "response": "Machine learning is...",
    "retrieved_contexts": "Context content...",
    "trace": {...},
    "context": {...}
  },
  "llm_config": {
    "model": "gpt-4.1",
    "temperature": 0.0
  }
}
```

**Response Body**:
```json
{
  "task_id": "uuid",
  "results": [
    {
      "eval_id": "uuid",
      "metric_name": "faithfulness",
      "status": "success",
      "result": {
        "score": 0.85,
        "reason": [{"statement": "...", "verdict": 1, "reason": "..."}]
      },
      "metadata": {
        "evaluator_type": "llm_judge",
        "metric_name": "faithfulness",
        "eval_latency_s": 1.234,
        "evaluated_at": "2026-04-06T10:00:00Z"
      }
    }
  ]
}
```

#### POST /api/v1/evaluation/{evaluator_type}/{metric_name}

Single metric evaluation endpoint, dynamically registered.

**Path Parameters**:
- `evaluator_type`: Evaluator type, e.g., `llm_judge`, `performance`
- `metric_name`: Metric name, e.g., `faithfulness`, `factual_correctness`

**Request Body**: Dynamically generated based on metric's `request_model`

#### GET /api/v1/evaluation/health

Health check endpoint.

**Response Body**:
```json
{
  "status": "ok",
  "evaluators": {
    "llm_judge": ["faithfulness", "factual_correctness"]
  },
  "version": "2.0.0"
}
```

### 4.2 Scheduler Service API (Port 8002)

#### POST /api/v1/test-cases

Create test case (deduplicated by project_name).

**Request Body**:
```json
{
  "project_name": "chatbot-v2",
  "metrics": ["faithfulness", "factual_correctness"],
  "eval_interval_seconds": 86400,
  "data_source_config": {
    "db_connection": "...",
    "query": "SELECT * FROM conversations WHERE ..."
  }
}
```

**Response (Success, 201)**:
```json
{
  "id": "uuid",
  "project_name": "chatbot-v2",
  "created_at": "2026-04-06T10:00:00Z"
}
```

**Response (Duplicate, 409)**:
```json
{
  "error": "duplicate_project",
  "message": "Project 'chatbot-v2' already exists",
  "details": {"existing_id": "uuid"}
}
```

#### GET /api/v1/test-cases

List test cases with pagination and filtering.

**Query Parameters**: `?is_active=true&page=1&page_size=20`

**Response Body**:
```json
{
  "items": [...],
  "page": 1,
  "page_size": 20,
  "total": 100
}
```

#### GET /api/v1/test-cases/{test_case_id}

Get single test case details.

**Response Body**:
```json
{
  "id": "uuid",
  "project_name": "chatbot-v2",
  "metrics": ["faithfulness"],
  "eval_interval_seconds": 86400,
  "last_eval_time": "2026-04-06T09:00:00Z",
  "data_source_config": null,
  "is_active": true,
  "created_at": "2026-04-06T08:00:00Z",
  "updated_at": "2026-04-06T09:00:00Z"
}
```

#### PUT /api/v1/test-cases/{test_case_id}

Update test case.

**Request Body**: All fields optional
```json
{
  "project_name": "chatbot-v2",
  "metrics": ["faithfulness", "factual_correctness"],
  "eval_interval_seconds": 43200,
  "is_active": true
}
```

#### POST /api/v1/trigger-evaluation

Manually trigger evaluation (bypass scheduled task).

**Request Body**:
```json
{
  "test_case_id": "uuid"
}
```

**Response Body**:
```json
{
  "message": "Evaluation triggered successfully",
  "test_case_id": "uuid",
  "items_queued": 10
}
```

#### GET /api/v1/tasks/{task_id}

Query task status.

**Response Body**:
```json
{
  "task_id": "uuid",
  "source_guid": "uuid",
  "test_case_id": "uuid",
  "metric": "faithfulness",
  "status": "completed",
  "retry_count": 0,
  "error_message": null,
  "created_at": "2026-04-06T10:00:00Z",
  "completed_at": "2026-04-06T10:01:00Z"
}
```

### 4.3 Data Ingestion Service API (Port 8003) ⏳ Pending Implementation

#### POST /api/v1/sync-data

Manually trigger data synchronization.

**Request Body**:
```json
{
  "test_case_id": "uuid",
  "sync_direction": "from_source"  // or "to_source"
}
```

#### GET /api/v1/sync-status

Query synchronization status.

**Response Body**:
```json
{
  "last_sync_time": "2026-04-06T09:30:00Z",
  "synced_records": 150,
  "failed_records": 2,
  "next_sync_time": "2026-04-06T10:00:00Z"
}
```

## 5. Service Detailed Design

### 5.1 Evaluation Service

#### Core Responsibilities

- Receive HTTP evaluation requests (single metric and batch)
- Call corresponding evaluation logic based on metric type
- Call Azure OpenAI API for LLM-as-a-Judge evaluation
- Return evaluation results synchronously
- Persist evaluation results to database in background
- Support multi-instance deployment, stateless

#### Directory Structure

```
evaluation-service/
├── main.py                      # FastAPI application entry
├── app/
│   ├── api/
│   │   └── v1/
│   │       └── evaluate.py      # REST API routes (with batch endpoint)
│   ├── db/
│   │   ├── connection.py        # Database connection (SQLAlchemy async)
│   │   ├── models.py            # ORM models (EvaluationResult, LLMMetadata)
│   │   ├── evaluation_result_repo.py
│   │   └── llm_metadata_repo.py
│   ├── evaluators/
│   │   ├── registry.py          # Global EvaluatorRegistry
│   │   ├── llm_judge/           # LLM Judge evaluators
│   │   │   ├── registry.py      # llm_judge_registry
│   │   │   ├── Faithfulness.py  # Faithfulness metric
│   │   │   └── FactualCorrectness.py
│   │   └── performance/         # Performance evaluators (reserved)
│   ├── models/
│   │   ├── request.py           # BatchEvaluateRequest, LLMConfig
│   │   └── response.py          # EvaluateResponse, BatchEvaluateResponse
│   ├── tasks/
│   │   └── persist.py           # Background persistence task
│   └── utils/
│       ├── config.py            # Configuration (Pydantic Settings)
│       ├── constants.py
│       ├── llm_utils.py         # Azure OpenAI call wrapper
│       ├── llm_tracker.py       # LLM call tracking
│       └── logger.py
└── tests/
    └── integration/
        └── test_evaluate_api.py
```

#### Configuration (Environment Variables)

```bash
# Azure OpenAI
AZURE_OPENAI_API_KEY=...
AZURE_OPENAI_ENDPOINT=https://...
AZURE_OPENAI_API_VERSION=2025-01-01-preview
LLM_MODEL=gpt-4.1
LLM_TEMPERATURE=0.0
LLM_MAX_ATTEMPTS=3

# Database
DB_BACKEND=local|azure
SQLITE_DB_PATH=./eval.db

# App
LOG_LEVEL=INFO
APP_VERSION=1.0.0
```

#### Evaluator Registration Mechanism

```python
# Global registry
evaluator_registry = EvaluatorRegistry()

# Sub-registry
llm_judge_registry = MetricRegistry()
evaluator_registry.register_type("llm_judge", llm_judge_registry)

# Metric class auto-registration
class Faithfulness:
    name = "faithfulness"
    required_fields = ["response", "retrieved_contexts"]
    optional_fields = ["user_input"]
    request_model = FaithfulnessRequest

faithfulness = Faithfulness()
llm_judge_registry.register(faithfulness)
```

#### Error Handling

- **LLM API Errors**: Categorized (AUTH_ERROR, RATE_LIMIT, TIMEOUT, BAD_REQUEST)
- **Metric Errors**: Parameter validation failures return METRIC_ERROR
- **Internal Errors**: Captured and logged, return friendly error messages
- **Background Persistence Errors**: Do not affect HTTP response, only logged

### 5.2 Scheduler Service

#### Core Responsibilities

- Periodically scan test case table to determine if evaluation is needed (APScheduler)
- Fetch unevaluated data from source_data table
- Batch concurrent calls to Evaluation Service (HTTP + asyncio.Semaphore)
- Receive evaluation results and write to results table
- Update task status and source data markers
- Provide test case management API

#### Directory Structure

```
scheduler_service/
├── main.py                      # FastAPI entry + lifecycle management
├── app/
│   ├── api/
│   │   ├── health.py            # Health check
│   │   ├── test_cases.py        # Test case management API
│   │   ├── triggers.py          # Manual evaluation trigger
│   │   ├── tasks.py             # Task status query
│   │   ├── mock_eval.py         # Mock evaluation endpoints
│   │   └── dependencies.py      # FastAPI dependency injection
│   ├── core/
│   │   ├── test_case_service.py # Test case business logic
│   │   └── evaluation_service.py
│   ├── database/
│   │   └── connection.py        # Database connection management
│   ├── models/
│   │   ├── tables.py            # ORM models (SQLAlchemy 2.0)
│   │   └── enums.py             # Enums (TaskStatus, EvalMetric)
│   ├── repositories/
│   │   ├── base.py              # Repository base class
│   │   ├── test_case_repo.py    # Test case data access
│   │   ├── source_data_repo.py
│   │   ├── eval_task_repo.py
│   │   └── eval_result_repo.py
│   ├── scheduler/
│   │   ├── cron.py              # APScheduler configuration
│   │   └── evaluator.py         # Evaluation execution engine
│   ├── clients/
│   │   └── eval_client.py       # Evaluation Service HTTP client
│   ├── schemas/
│   │   ├── test_case.py         # Test case Pydantic models
│   │   ├── evaluation.py        # Evaluation models
│   │   └── common.py            # Common response models
│   ├── utils/
│   │   ├── config.py            # Configuration management
│   │   └── logging.py
│   └── exceptions.py            # Custom exceptions
└── tests/
```

#### Configuration (Environment Variables + Optional YAML)

```bash
# Service
SCHEDULER_HOST=0.0.0.0
SCHEDULER_PORT=8002

# Database
DATABASE_URL=mysql+pymysql://root:root@localhost:3306/eval_system

# Scheduler
SCHEDULER_SCAN_INTERVAL_SECONDS=1800  # 30 minutes
SCHEDULER_BATCH_SIZE=100
SCHEDULER_MAX_CONCURRENT_REQUESTS=10
SCHEDULER_REQUEST_TIMEOUT=120

# Evaluation Service
EVAL_SERVICE_URL=http://localhost:8000
EVAL_SERVICE_RETRY_ATTEMPTS=3
EVAL_SERVICE_RETRY_DELAY_SECONDS=5

# Mock Evaluation
MOCK_EVAL_ENABLED=true
```

#### Batch Processing Flow

1. APScheduler periodically triggers `scan_and_evaluate()`
2. Query all test cases due for evaluation (`is_active=true` and `current_time - last_eval_time >= eval_interval_seconds`)
3. For each test case:
   - Fetch unevaluated source data (`is_evaluated=false`, limited by `batch_size`)
   - Create task records for each (source, metric) combination (status: `pending`)
   - Use `asyncio.Semaphore` to control concurrency
   - Call Evaluation Service batch endpoint
   - Receive evaluation results, write to results table, update task status
   - Batch update source data `is_evaluated` marker
   - Update test case `last_eval_time`

#### Concurrency Control

```python
# Use semaphore to control concurrent HTTP requests
self.semaphore = asyncio.Semaphore(max_concurrent)

async def run_single(eval_task, source_data):
    async with self.semaphore:
        # Execute evaluation...
```

### 5.3 Mock Evaluation Mode

When `MOCK_EVAL_ENABLED=true`, the scheduler uses its own mock evaluation endpoints:

```python
if config.mock_eval.enabled:
    base_url = f"http://localhost:{config.service.port}"
else:
    base_url = config.evaluation_service.base_url
```

This allows development and testing without the real Evaluation Service.

### 5.4 Data Ingestion Service ⏳ Pending Implementation

#### Planned Core Responsibilities

- Periodically fetch data from production database
- Data transformation and cleansing
- Write to source_data table
- Periodically read results from results table and write back to production DB

#### Planned Directory Structure

```
data_ingestion_service/           ⏳ Pending Implementation
├── main.py
├── config.py
├── api/
│   └── routes.py                # Sync management API
├── ingestion/
│   ├── fetcher.py               # Data fetching
│   ├── transformer.py           # Data transformation
│   └── writer.py                # Data writing
├── sync/
│   └── result_sync.py           # Result writeback
└── db/
    ├── source_connection.py     # Production DB connection
    └── target_connection.py     # Intermediate table connection
```

#### Planned Configuration

```yaml
service:
  port: 8003

target_database:  # Intermediate tables
  type: postgresql
  host: localhost
  port: 5432
  database: eval_system
  user: ${DB_USER}
  password: ${DB_PASSWORD}

sync:
  ingestion_interval_seconds: 3600      # Fetch every hour
  result_sync_interval_seconds: 1800  # Writeback every 30 minutes
  batch_size: 500
```

#### Planned Error Handling

- **Production DB Connection Failure**: Retry connection, alert on timeout, skip this sync
- **SQL Execution Failure**: Log error, skip this sync
- **Data Transformation Failure**: Log failed records, continue processing other data
- **Writeback Failure**: Retry 3 times, log to failure table on final failure

## 6. Deployment Architecture

### 6.1 Service Deployment

Three services deployed independently:

- **Evaluation Service**: Port 8000, can deploy multiple instances (stateless) ✅ Implemented
- **Scheduler Service**: Port 8002, recommended single instance (APScheduler) ✅ Implemented
- **Data Ingestion Service**: Port 8003, single instance ⏳ Pending Implementation

### 6.2 Database Deployment

- Intermediate table database deployed independently
- Evaluation Service and Scheduler Service have their own databases (can be same or different)
- Evaluation Service uses async SQLAlchemy (AsyncSession)
- Scheduler Service uses sync SQLAlchemy

### 6.3 Scalability

- **Evaluation Service**: Stateless, horizontally scalable, distribute requests via load balancer
- **Scheduler Service**: Stateful (scheduled tasks), recommended single instance, or use distributed lock to prevent duplicate scheduling
- **Data Ingestion Service**: Stateful (scheduled tasks), recommended single instance

## 7. Monitoring and Logging

### 7.1 Key Metrics

- **Evaluation Service**:
  - Request processing rate (QPS)
  - LLM call latency (P50, P95, P99)
  - Error rate (categorized by error type)
  - Evaluation duration by metric
  - Token usage

- **Scheduler Service**:
  - Scan cycle execution time
  - Tasks created
  - Task completion/failure rate
  - Database query latency
  - HTTP call success rate

- **Data Ingestion Service**: ⏳ Pending Implementation
  - Synced records
  - Failed records
  - Sync latency

### 7.2 Logging Standards

- Use structured logging (text format: timestamp + level + name + message)
- Include eval_id, task_id, test_case_id and other key fields
- Log start and end times for key operations
- Log all errors and exception stacks

## 8. Security Considerations

- **API Call Security**: Evaluation Service URL validation (prevent SSRF)
  - Only allow http/https protocols
  - Block local addresses and private IPs
- **Database Connection**: Use connection pool, limit max connections
- **Sensitive Information**: Azure OpenAI Key injected via environment variables
- **Input Validation**: All API inputs use Pydantic validation
- **Configuration Security**: Configuration file path validation (prevent directory traversal)
- **SQL Injection**: Use SQLAlchemy ORM, parameterized queries

## 9. Evaluation Metric Details

### 9.1 Faithfulness

Evaluates whether the response content is faithful to the provided context.

**Required Fields**:
- `response`: Model-generated response
- `retrieved_contexts`: Retrieved context
- `user_input` (optional): Original user question

**Evaluation Logic**:
1. Use LLM to decompose the response into standalone statements
2. For each statement, determine if it can be inferred from the context
3. Calculate faithfulness score: `passed_statements / total_statements`

**Output**:
```json
{
  "score": 0.75,
  "reason": [
    {"statement": "...", "verdict": 1, "reason": "..."},
    {"statement": "...", "verdict": 0, "reason": "..."}
  ]
}
```

### 9.2 Factual Correctness

Evaluates factual accuracy of the response (requires reference answer).

**Required Fields**:
- `response`: Model-generated response
- `reference`: Reference answer

**Evaluation Logic**:
1. Extract factual statements from response and reference
2. Compare factual consistency between them
3. Calculate correctness score

## 10. Version Changelog

### V2 Changes from V1

| Change Item | V1 | V2 |
|-------------|-----|-----|
| Evaluation Service Port | 8001 | 8000 |
| Scheduler Service Port | 8002 | 8002 (unchanged) |
| Data Ingestion Service | Design only | ⏳ Pending Implementation |
| LLM Provider | Anthropic/OpenAI | Azure OpenAI |
| Evaluation Metrics | answer_relevance, groundedness, context_relevance | faithfulness, factual_correctness |
| Evaluator Registration | Static configuration | Dynamic registry (EvaluatorRegistry) |
| Configuration Management | YAML | Pydantic Settings + Environment Variables |
| Batch Interface | POST /evaluate | POST /evaluation/batch |
| Database | PostgreSQL/MySQL/SQLite | MySQL (default) / SQLite |
| ORM Syntax | SQLAlchemy 1.x | SQLAlchemy 2.0 (mapped_column) |
| Mock Mode | Not supported | Supported |

## 11. Future Extensions

- [x] **Azure OpenAI Support**: Implemented
- [ ] **Data Ingestion Service**: Pending Implementation
- [ ] **Support More LLM Providers**: Anthropic, OpenAI native API
- [ ] **Async Message Queue**: Introduce Redis/RabbitMQ for higher throughput if needed
- [ ] **Evaluation Result Cache**: Cache evaluation results for identical inputs
- [ ] **Custom Metrics**: Support user-defined evaluation metrics and Prompts
- [ ] **Evaluation Reports**: Generate periodic evaluation reports and trend analysis
- [ ] **Alert Mechanism**: Trigger alerts when scores fall below threshold

## 12. Summary

This design adopts a simplified direct call architecture, removing the message queue to reduce system complexity. Core characteristics:

- **Three independent microservices**, clear responsibilities (Data Ingestion Service pending implementation)
- **Direct HTTP calls**, simple architecture
- **Batch concurrent processing**, improved efficiency
- **Support for scheduled and manual triggering**
- **Comprehensive error handling and retry mechanisms**
- **Mock mode support for development and testing**
- **Easy to deploy and maintain**
