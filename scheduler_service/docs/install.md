# Scheduler Service Installation Guide

This document provides detailed dependency installation methods, including standard installation and alternative options.

## Dependency Versions

Current dependency versions used in the project (updated to latest stable versions):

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

## Installation Methods

### Method 1: Standard Installation (Recommended for Linux/Mac or Windows with C++ Build Tools)

This method is suitable for production environments using MySQL database.

#### Prerequisites

**Windows users need:**
- [Microsoft Visual C++ 14.0 or higher](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
- Select "Desktop development with C++" workload during installation

**Linux users need:**
```bash
# Ubuntu/Debian
sudo apt-get install python3-dev build-essential

# CentOS/RHEL
sudo yum install python3-devel gcc
```

#### Installation Steps

```bash
# 1. Create and activate virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

# 2. Install all dependencies
pip install -r requirements.txt

# 3. Configure database (using MySQL)
# Edit config.yaml or set environment variables
export DATABASE_URL="mysql+pymysql://user:pass@localhost:3306/eval_system"

# 4. Start the service
python -m main
```

### Method 2: SQLite Installation (Recommended for Local Development and Windows)

This method requires no C++ compiler tools and uses SQLite database, suitable for rapid development and testing.

#### Installation Steps

```bash
# 1. Create and activate virtual environment
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

# 2. Install core dependencies (skip greenlet dependency)
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps

# 3. Install sub-dependencies
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection

# 4. Fix pydantic-core version
pip install pydantic-core==2.41.5

# 5. Modify configuration to use SQLite
# Edit config.yaml, change database.url to:
database:
  url: "sqlite:///./eval_system.db"

# 6. Start the service
python -m main
```

#### Automated Script (Windows)

Create `install_sqlite.bat` file:

```batch
@echo off
echo Installing Scheduler Service with SQLite...

REM Activate virtual environment
call .venv\Scripts\activate.bat

REM Install dependencies
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection
pip install pydantic-core==2.41.5

echo Installation complete!
pause
```

#### Automated Script (Linux/Mac)

Create `install_sqlite.sh` file:

```bash
#!/bin/bash
echo "Installing Scheduler Service with SQLite..."

# Activate virtual environment
source .venv/bin/activate

# Install dependencies
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection
pip install pydantic-core==2.41.5

echo "Installation complete!"
```

### Method 3: Docker Installation (Recommended for Production Deployment)

Using Docker avoids all dependency issues.

#### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    default-libmysqlclient-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency files
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy project files
COPY . .

# Expose port
EXPOSE 8002

# Start service
CMD ["python", "-m", "main"]
```

#### docker-compose.yml

```yaml
version: '3.8'

services:
  scheduler:
    build: .
    ports:
      - "8002:8002"
    environment:
      - DATABASE_URL=mysql+pymysql://root:password@mysql:3306/eval_system
      - SCHEDULER_HOST=0.0.0.0
      - SCHEDULER_PORT=8002
    depends_on:
      - mysql
    volumes:
      - ./config.yaml:/app/config.yaml

  mysql:
    image: mysql:8.0
    environment:
      - MYSQL_ROOT_PASSWORD=password
      - MYSQL_DATABASE=eval_system
    ports:
      - "3306:3306"
    volumes:
      - mysql_data:/var/lib/mysql
      - ./create_tables.sql:/docker-entrypoint-initdb.d/init.sql

volumes:
  mysql_data:
```

Start command:
```bash
docker-compose up -d
```

## Database Initialization

### MySQL Database

1. Create database:
```sql
CREATE DATABASE eval_system CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

2. Execute DDL (automatic or manual):
   - Tables are created automatically on service startup (if configured)
   - Or manually execute the `create_tables.sql` file

### SQLite Database

SQLite database is created automatically on first startup, no manual initialization required.

## Configuration

### Configuration File (config.yaml)

```yaml
service:
  port: 8002
  host: "0.0.0.0"

database:
  url: "mysql+pymysql://root:root@localhost:3306/eval_system"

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
  enabled: true
```

### Environment Variables

All configuration items support environment variable settings:

| Variable | Description | Default Value |
|----------|-------------|---------------|
| `DATABASE_URL` | Database connection URL | `mysql+pymysql://root:root@localhost:3306/eval_system` |
| `SCHEDULER_HOST` | Service listening address | `0.0.0.0` |
| `SCHEDULER_PORT` | Service listening port | `8002` |
| `EVAL_SERVICE_URL` | Evaluation service address | `http://localhost:8001` |
| `MOCK_EVAL_ENABLED` | Enable mock evaluation | `true` |
| `SCHEDULER_SCAN_INTERVAL_SECONDS` | Scan interval (seconds) | `1800` |
| `SCHEDULER_BATCH_SIZE` | Batch processing size | `100` |
| `SCHEDULER_MAX_CONCURRENT_REQUESTS` | Max concurrent requests | `10` |
| `SCHEDULER_REQUEST_TIMEOUT` | Request timeout (seconds) | `120` |
| `EVAL_SERVICE_RETRY_ATTEMPTS` | Retry attempts | `3` |
| `EVAL_SERVICE_RETRY_DELAY_SECONDS` | Retry delay (seconds) | `5` |

## Common Issues

### Issue 1: greenlet Compilation Failed

**Error Message:**
```
error: Microsoft Visual C++ 14.0 or greater is required.
```

**Solution:**
1. Install [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
2. Or use Method 2 (SQLite installation) to avoid this issue

### Issue 2: ModuleNotFoundError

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

## Verify Installation

After installation, run the following commands to verify:

```bash
# 1. Check dependency versions
pip list | grep -E "(fastapi|uvicorn|sqlalchemy|pydantic)"

# 2. Start the service
python -m main

# 3. Test API (new terminal)
curl http://localhost:8002/api/v1/metrics

# 4. Visit Swagger documentation
# Open in browser: http://localhost:8002/docs
```

Expected output:
- Service startup log shows "Uvicorn running on http://0.0.0.0:8002"
- API returns JSON formatted metrics list
- Swagger documentation page displays normally

## Running Tests

```bash
# Run all tests
pytest tests/ -v

# Run specific tests
pytest tests/test_db_*.py -v
pytest tests/test_api_*.py -v

# View test coverage
pytest tests/ --cov=app --cov-report=html
```

## Dependency Update Log

### 2026-04-05
- fastapi: 0.115.6 → 0.135.3
- uvicorn: 0.34.0 → 0.43.0
- sqlalchemy: 2.0.36 → 2.0.49
- pydantic: 2.10.3 → 2.12.5
- pydantic-settings: 2.7.0 → 2.13.1
- apscheduler: 3.10.4 → 3.11.2
- pyyaml: 6.0.2 → 6.0.3
- pytest: 8.3.4 → 9.0.2

### Update Reasons
- Fix security vulnerabilities
- Improve performance and stability
- Compatibility with latest Python 3.11 features

## Production Environment Recommendations

1. **Use MySQL/PostgreSQL**: SQLite is only suitable for development/testing
2. **Configure connection pool**: Adjust `pool_size` and `max_overflow` parameters
3. **Enable logging**: Configure log level and output path
4. **Use process manager**: Such as systemd, supervisor, or PM2
5. **Configure reverse proxy**: Use Nginx or Caddy
6. **Monitoring and alerting**: Integrate Prometheus + Grafana
7. **Security hardening**:
   - Disable mock_eval (`enabled: false`) in production
   - Configure strong passwords
   - Enable HTTPS
   - Limit CORS

## Technical Support

For other issues, please refer to:
- [Execution Records](./execution.md) - Detailed execution steps and troubleshooting
- [Architecture Document](./architecture.md) - Project architecture explanation
- [README.md](../README.md) - Project overview and API documentation
