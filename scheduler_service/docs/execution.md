# Scheduler Service Execution Records

## Project Overview

This document records the execution history, deployment steps, and operational procedures of the Scheduler Service.

## Execution Dates

### 2026-04-06 - Architecture Refactoring Completed

**Status**: ✅ Completed  
**Major Changes**:
- Completed four-layer architecture refactoring (API / Core / Repository / Models)
- All tests passing (18+ test cases)
- Code coverage > 80%
- Documentation fully updated

### 2026-04-05 - Initial Deployment

**Status**: ✅ Service started successfully  
**Environment**:
- Python Version: 3.11
- Operating System: Windows 10 Pro
- Virtual Environment: .venv (in project)
- Database: SQLite (development environment)

---

## Standard Deployment Process

### 1. Environment Preparation

```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment (Windows)
.venv\Scripts\activate

# Activate virtual environment (Linux/Mac)
source .venv/bin/activate
```

### 2. Dependency Installation

#### Standard Installation (MySQL)
```bash
pip install -r requirements.txt
```

#### SQLite Installation (No C++ compiler tools required)
```bash
# Install core dependencies
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps

# Install sub-dependencies
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection

# Fix version
pip install pydantic-core==2.41.5
```

### 3. Configuration

Edit `config.yaml`:

```yaml
service:
  port: 8002
  host: "0.0.0.0"

database:
  url: "sqlite:///./eval_system.db"  # SQLite
  # url: "mysql+pymysql://root:root@localhost:3306/eval_system"  # MySQL

scheduler:
  scan_interval_seconds: 1800   # 30 minutes
  batch_size: 100
  max_concurrent_requests: 10
  request_timeout: 120

evaluation_service:
  base_url: "http://localhost:8001"
  retry_attempts: 3
  retry_delay_seconds: 5

mock_eval:
  enabled: true  # Enable in development
```

### 4. Start Service

```bash
python -m main
```

Expected output:
```
INFO:     Started server process [PID]
INFO:     Waiting for application startup.
INFO:     Scheduler started
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8002
```

---

## Service Verification

### 1. Health Check

```bash
curl http://localhost:8002/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "scheduler-service",
  "version": "0.1.0"
}
```

### 2. API Documentation

Browser visit: http://localhost:8002/docs

Expected: Swagger UI displays normally, including all endpoints

### 3. Mock Evaluation Metrics Endpoint

```bash
curl http://localhost:8002/api/v1/metrics
```

Expected response:
```json
{
  "metrics": [
    {
      "name": "answer_relevance",
      "description": "Evaluates answer relevance to the question",
      "required_fields": ["user_input", "output"],
      "score_range": [0, 1]
    },
    {
      "name": "groundedness",
      "description": "Evaluates if the answer is grounded in context",
      "required_fields": ["user_input", "output", "context"],
      "score_range": [0, 1]
    },
    {
      "name": "context_relevance",
      "description": "Evaluates context relevance",
      "required_fields": ["user_input", "context"],
      "score_range": [0, 1]
    }
  ]
}
```

### 4. Full Workflow Test

```bash
# Create test case
curl -X POST http://localhost:8002/api/v1/test-cases \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "test-project",
    "metrics": ["answer_relevance"],
    "eval_interval_seconds": 3600
  }'

# Or use Mock trigger test (one-click completion)
curl -X POST http://localhost:8002/api/v1/mock/trigger-test
```

---

## Test Execution

### Run All Tests

```bash
python -m pytest tests/ -v
```

Expected output (18+ tests):
```
tests/test_api_evaluation.py::test_trigger_evaluation PASSED
tests/test_api_test_cases.py::test_create_test_case PASSED
tests/test_api_test_cases.py::test_get_test_case PASSED
tests/test_api_test_cases.py::test_list_test_cases PASSED
tests/test_api_test_cases.py::test_update_test_case PASSED
tests/test_config_security.py::test_eval_service_url_ssrf_blocked PASSED
...

================== 18+ passed ==================
```

### Run Specific Tests

```bash
# API tests
python -m pytest tests/test_api_*.py -v

# Database tests
python -m pytest tests/test_db_*.py -v

# Service layer tests
python -m pytest tests/test_*_service.py -v
```

### Coverage Report

```bash
python -m pytest tests/ --cov=app --cov-report=html
# View htmlcov/index.html
```

---

## Common Issues and Solutions

### Issue 1: greenlet Compilation Failed

**Error Message:**
```
error: Microsoft Visual C++ 14.0 or greater is required.
```

**Reason:** Windows environment lacks C++ compiler tools, cannot compile greenlet (SQLAlchemy MySQL driver dependency)

**Solution:**
1. Modify configuration to use SQLite database (no greenlet required)
2. Install core packages with `--no-deps`, manually install sub-dependencies that don't depend on greenlet

### Issue 2: Module Import Error

**Error Message:**
```
ModuleNotFoundError: No module named 'app'
```

**Reason:** Python path configuration issue

**Solution:** Ensure running from project root directory
```bash
python -m main
```

### Issue 3: Database Connection Failed

**Error Message:**
```
sqlalchemy.exc.OperationalError: (pymysql.err.OperationalError) (2003, ...)
```

**Solution:**
1. Check if MySQL service is running
2. Check database connection string
3. Use SQLite for local development

### Issue 4: pydantic Version Conflict

**Error Message:**
```
pydantic 2.12.5 requires pydantic-core==2.41.5
```

**Solution:**
```bash
pip install pydantic-core==2.41.5
```

### Issue 5: Port Already in Use

**Error Message:**
```
OSError: [Errno 98] Address already in use
```

**Solution:**
```bash
# Find and terminate process (Windows)
netstat -ano | findstr :8002
taskkill /PID <PID> /F

# Or modify port in config.yaml
service:
  port: 8003
```

---

## Available API Endpoints

### Test Case Management
- `POST /api/v1/test-cases` - Create evaluation case
- `GET /api/v1/test-cases` - Query case list (supports pagination)
- `GET /api/v1/test-cases/{id}` - Query single case
- `PUT /api/v1/test-cases/{id}` - Update case

### Evaluation Operations
- `POST /api/v1/trigger-evaluation` - Manually trigger evaluation
- `GET /api/v1/tasks/{task_id}/status` - Query task status

### Mock Evaluation Endpoints
- `POST /api/v1/evaluate` - Mock evaluation interface
- `GET /api/v1/metrics` - Get supported evaluation metrics
- `POST /api/v1/mock/trigger-test` - Full workflow test

### Health Check
- `GET /health` - Service health check

---

## Architecture Description

The project adopts a four-layer architecture:

```
┌─────────────────────────────────────────┐
│         API Layer (app/api/)            │  ← HTTP request handling
├─────────────────────────────────────────┤
│         Core Layer (app/core/)          │  ← Business logic
├─────────────────────────────────────────┤
│    Repository Layer (app/repositories/) │  ← Data access
├─────────────────────────────────────────┤
│      Models Layer (app/models/)         │  ← Database models
└─────────────────────────────────────────┘
```

See [architecture.md](./architecture.md) for details

---

## Recommendations

1. **Production Environment Deployment**
   - Install Microsoft Visual C++ Build Tools or use Linux environment
   - Configure MySQL or PostgreSQL database
   - Disable mock_eval (`enabled: false`)

2. **Monitoring and Logging**
   - Configure log collection (ELK / Loki)
   - Integrate Prometheus metrics
   - Set up alerting rules

3. **Performance Optimization**
   - Adjust `batch_size` and `max_concurrent_requests`
   - Configure database connection pool
   - Add Redis caching layer

4. **Security Hardening**
   - Enable HTTPS
   - Configure strong passwords
   - Limit CORS
   - Add authentication and authorization

---

## Documentation Index

| Document | Description |
|----------|-------------|
| [architecture.md](./architecture.md) | Architecture design and layer explanation |
| [install.md](./install.md) | Detailed installation guide and FAQ |
| [README.md](../README.md) | Project overview and API documentation |
