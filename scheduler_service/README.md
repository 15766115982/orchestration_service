# Scheduler Service (调度层服务)

LLM 评估系统的调度层服务，负责管理评估用例、定时扫描待评估数据、批量调用评估服务并写回结果。

## 快速开始

### 方式一：使用 SQLite（推荐用于本地开发和测试）

```bash
# 激活虚拟环境
source .venv/Scripts/activate  # Windows
# source .venv/bin/activate    # Linux/Mac

# 安装依赖（Windows 环境无需 C++ 编译工具）
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection
pip install pydantic-core==2.41.5

# 修改 config.yaml 使用 SQLite
# database:
#   url: "sqlite:///./eval_system.db"

# 从父目录启动服务（默认端口 8002）
cd ..
python -m scheduler_service.main
```

### 方式二：使用 MySQL（生产环境）

```bash
# 安装依赖（需要 C++ 编译工具）
pip install -r requirements.txt

# 配置数据库（修改 config.yaml 或设置环境变量）
export DATABASE_URL="mysql+pymysql://user:pass@localhost:3306/eval_system"

# 启动服务（默认端口 8002）
cd ..
python -m scheduler_service.main
```

服务启动后访问 http://localhost:8002/docs 查看 Swagger API 文档。

**注意：** Windows 环境使用 MySQL 需要安装 [Microsoft Visual C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)。

## 架构概览

```
中间表 (MySQL)
    ↑↓ (读取用例和源数据 / 写入任务和结果)
调度层服务 (本服务)
    ↓ (HTTP 批量调用)
评估服务 (端口 8001)
    ↓
LLM 提供商 (OpenAI / Anthropic / 本地模型)
```

### 核心流程

1. **定时扫描** — 每 30 分钟检查用例表，找出需要评估的用例
2. **获取数据** — 从源数据表拉取未评估的数据（`is_evaluated=false`）
3. **创建任务** — 为每条数据的每个指标创建评估任务
4. **并发调用** — 使用 httpx 异步并发调用评估服务（可配置并发数）
5. **写回结果** — 将评估结果写入结果表，更新任务和数据状态

## API 接口

### 用例管理

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/test-cases` | 创建评估用例（project_name 去重） |
| GET | `/api/v1/test-cases` | 查询用例列表（支持分页和 is_active 过滤） |
| GET | `/api/v1/test-cases/{id}` | 查询单个用例详情 |
| PUT | `/api/v1/test-cases/{id}` | 更新用例配置 |

### 评估操作

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/trigger-evaluation` | 手动触发评估（不等待定时任务） |
| GET | `/api/v1/tasks/{task_id}/status` | 查询评估任务状态 |

### Mock 评估端点（开发用）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/api/v1/evaluate` | Mock 评估接口，返回随机分数 |
| GET | `/api/v1/metrics` | 返回支持的评估指标列表 |

Mock 端点通过 `mock_eval.enabled: true` 开启，生产环境应关闭。

## 配置

### config.yaml

```yaml
service:
  port: 8002
  host: "0.0.0.0"

database:
  url: "mysql+pymysql://root:root@localhost:3306/eval_system"

scheduler:
  scan_interval_seconds: 1800   # 扫描间隔（秒）
  batch_size: 100               # 每批处理数据量
  max_concurrent_requests: 10   # 最大并发 HTTP 请求数
  request_timeout: 120          # HTTP 请求超时（秒）

evaluation_service:
  base_url: "http://localhost:8001"
  retry_attempts: 3
  retry_delay_seconds: 5

mock_eval:
  enabled: true                 # 开发模式开启 mock 评估端点
```

### 环境变量覆盖

| 变量 | 说明 |
|------|------|
| `DATABASE_URL` | 数据库连接 URL |
| `EVAL_SERVICE_URL` | 评估服务地址 |
| `SCHEDULER_CONFIG_PATH` | 配置文件路径 |

## 数据库表

服务管理 4 张表，启动时自动创建：

- **test_cases** — 评估用例（项目名、指标、评估周期）
- **source_data** — 待评估的源数据（用户输入、模型输出、上下文等）
- **eval_tasks** — 评估任务状态跟踪（pending → processing → completed/failed）
- **eval_results** — 评估结果（分数、理由、详情、模型、耗时）

## 项目结构

```
scheduler_service/
├── main.py              # FastAPI 应用入口、生命周期管理
├── config.py            # 配置加载（YAML + 环境变量）
├── models.py            # Pydantic 请求/响应模型
├── db/
│   ├── connection.py    # SQLAlchemy 引擎和会话工厂
│   ├── tables.py        # ORM 表模型
│   ├── test_cases.py    # 用例表 CRUD
│   ├── source_data.py   # 源数据表操作
│   ├── eval_tasks.py    # 任务表操作
│   └── eval_results.py  # 结果表操作
├── api/
│   ├── test_cases.py    # 用例管理路由
│   ├── evaluation.py    # 评估触发和任务状态路由
│   └── mock_eval.py     # Mock 评估端点
├── scheduler/
│   ├── cron.py          # APScheduler 定时任务
│   └── evaluator.py     # 批量评估编排逻辑
└── http_client/
    └── eval_client.py   # 评估服务 HTTP 客户端（含重试）
```

## 测试

```bash
# 运行全部测试（31 个）
python -m pytest scheduler_service/tests/ -v

# 仅运行数据库层测试
python -m pytest scheduler_service/tests/test_db_*.py -v

# 仅运行 API 测试
python -m pytest scheduler_service/tests/test_api_*.py -v
```

测试使用 SQLite 内存数据库，无需外部依赖。

## 使用示例

### 创建评估用例

```bash
curl -X POST http://localhost:8002/api/v1/test-cases \
  -H "Content-Type: application/json" \
  -d '{
    "project_name": "chatbot-v2",
    "metrics": ["answer_relevance", "groundedness"],
    "eval_interval_seconds": 86400
  }'
```

### 手动触发评估

```bash
curl -X POST http://localhost:8002/api/v1/trigger-evaluation \
  -H "Content-Type: application/json" \
  -d '{"test_case_id": "<uuid>"}'
```

### 查询任务状态

```bash
curl http://localhost:8002/api/v1/tasks/<task_id>/status
```
