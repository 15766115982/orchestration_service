# LLM 评估系统架构设计

**日期**: 2026-04-04  
**项目**: 微服务智能体/大模型评估系统  
**语言**: Python  
**框架**: FastAPI

## 1. 系统概述

本系统是一个基于微服务架构的 LLM 评估平台，用于对对话机器人、RAG 系统和 Agent 工作流进行自动化质量评估。系统采用 LLM-as-a-Judge 方法，支持多种评估指标和多个 LLM 提供商。

### 1.1 核心目标

- 自动化评估智能体和大模型应用的质量
- 支持多种评估指标（相关性、准确性、效率等）
- 定时批量评估，无需人工干预
- 支持多个 LLM 提供商（OpenAI、Anthropic、本地模型）
- 评估结果可回写到生产数据库

### 1.2 系统组成

系统由三个独立部署的微服务组成：

1. **评估服务 (Evaluation Service)** - 核心评估引擎
2. **调度层服务 (Scheduler Service)** - 任务调度和编排
3. **数据获取服务 (Data Ingestion Service)** - 数据同步

## 2. 架构设计

### 2.1 整体架构

```
生产数据库
    ↓ (定时拉取)
数据获取服务
    ↓ (写入源数据)
中间表 (用例表、源数据表、任务表、结果表)
    ↓ (读取用例和数据)
调度层服务
    ↓ (HTTP 批量调用)
评估服务 → LLM 提供商
    ↓ (返回结果)
调度层服务
    ↓ (写入结果)
中间表
    ↓ (读取结果)
数据获取服务
    ↓ (回写)
生产数据库
```

### 2.2 架构特点

- **直接调用模式**: 调度层通过 HTTP 直接调用评估服务，无消息队列
- **同步处理**: 评估服务接收请求后立即处理并返回结果
- **批量并发**: 调度层使用异步 HTTP 客户端并发调用评估服务
- **独立部署**: 三个服务可独立部署和扩展
- **无状态服务**: 评估服务无状态，便于横向扩展

### 2.3 技术选型

- **Web 框架**: FastAPI
- **数据库**: 支持 PostgreSQL/MySQL/SQLite（用户后续决定）
- **HTTP 客户端**: httpx (异步)
- **LLM SDK**: anthropic, openai
- **配置管理**: YAML + 环境变量

## 3. 数据模型设计

### 3.1 用例表 (test_cases)

存储评估项目和配置信息。

| 字段名 | 类型 | 说明 |
|--------|------|------|
| id | UUID | 主键 |
| project_name | VARCHAR(255) | 项目名称，唯一索引 |
| metrics | JSON | 评估指标列表，如 ["answer_relevance", "groundedness"] |
| eval_interval_seconds | INTEGER | 评估周期（秒），如 86400 表示每天 |
| last_eval_time | TIMESTAMP | 上次评估时间 |
| data_source_config | JSON | 数据源配置（数据获取服务使用） |
| is_active | BOOLEAN | 是否启用 |
| created_at | TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | 更新时间 |

**索引**:
- UNIQUE INDEX on `project_name`
- INDEX on `is_active, last_eval_time`

### 3.2 源数据表 (source_data)

存储待评估的原始数据。

| 字段名 | 类型 | 说明 |
|--------|------|------|
| guid | UUID | 主键，全局唯一标识 |
| test_case_id | UUID | 关联的用例 ID（外键） |
| user_input | TEXT | 用户输入/问题 |
| output | TEXT | 模型输出/回答 |
| trace | JSON | 执行轨迹（Agent 步骤、工具调用等） |
| context | JSON | 上下文信息（RAG 检索的文档等） |
| metadata | JSON | 其他元数据（模型版本、耗时等） |
| is_evaluated | BOOLEAN | 是否已评估 |
| created_at | TIMESTAMP | 数据创建时间 |

**索引**:
- INDEX on `test_case_id, is_evaluated, created_at`

### 3.3 评估任务表 (eval_tasks)

跟踪评估任务状态，支持重试和错误处理。

| 字段名 | 类型 | 说明 |
|--------|------|------|
| task_id | UUID | 主键 |
| source_guid | UUID | 关联的源数据 guid |
| test_case_id | UUID | 关联的用例 ID |
| metric | VARCHAR(100) | 评估指标名称 |
| status | VARCHAR(50) | pending/processing/completed/failed |
| retry_count | INTEGER | 重试次数 |
| error_message | TEXT | 错误信息 |
| created_at | TIMESTAMP | 任务创建时间 |
| completed_at | TIMESTAMP | 任务完成时间 |

**索引**:
- INDEX on `status, created_at`
- INDEX on `source_guid, metric`

### 3.4 评估结果表 (eval_results)

存储评估输出。

| 字段名 | 类型 | 说明 |
|--------|------|------|
| id | UUID | 主键 |
| task_id | UUID | 关联的任务 ID |
| source_guid | UUID | 关联的源数据 guid |
| metric | VARCHAR(100) | 评估指标名称 |
| score | FLOAT | 评分（0-1 或 0-100） |
| reason | TEXT | 评分理由 |
| details | JSON | 详细信息（子指标、中间结果等） |
| model_used | VARCHAR(100) | 使用的评估模型 |
| eval_duration_ms | INTEGER | 评估耗时（毫秒） |
| created_at | TIMESTAMP | 结果创建时间 |

**索引**:
- INDEX on `source_guid, metric`
- INDEX on `created_at`

## 4. API 协议设计

### 4.1 评估服务 API

#### POST /api/v1/evaluate

同步评估接口。

**请求体**:
```json
{
  "task_id": "uuid",
  "metric": "answer_relevance",
  "test_case": {
    "guid": "uuid",
    "user_input": "什么是机器学习？",
    "output": "机器学习是...",
    "trace": {...},
    "context": {...},
    "metadata": {...}
  },
  "model_config": {
    "provider": "anthropic",
    "model": "claude-sonnet-4",
    "temperature": 0.0
  }
}
```

**响应体**:
```json
{
  "task_id": "uuid",
  "metric": "answer_relevance",
  "score": 0.85,
  "reason": "回答准确且相关...",
  "details": {...},
  "model_used": "claude-sonnet-4",
  "eval_duration_ms": 1234
}
```

#### GET /api/v1/metrics

获取支持的评估指标列表。

**响应体**:
```json
{
  "metrics": [
    {
      "name": "answer_relevance",
      "description": "评估回答与问题的相关性",
      "required_fields": ["user_input", "output"],
      "score_range": [0, 1]
    }
  ]
}
```

### 4.2 调度层服务 API

#### POST /api/v1/test-cases

创建评估用例（基于 project_name 去重）。

**请求体**:
```json
{
  "project_name": "chatbot-v2",
  "metrics": ["answer_relevance", "groundedness"],
  "eval_interval_seconds": 86400,
  "data_source_config": {
    "db_connection": "...",
    "query": "SELECT * FROM conversations WHERE ..."
  }
}
```

**响应体（成功）**:
```json
{
  "id": "uuid",
  "project_name": "chatbot-v2",
  "created_at": "2026-04-04T10:00:00Z"
}
```

**响应体（重复）**:
```json
{
  "error": "duplicate_project",
  "message": "项目 'chatbot-v2' 已存在",
  "existing_id": "uuid"
}
```

#### PUT /api/v1/test-cases/{test_case_id}

更新评估用例（需指定 project_name 用于去重检查）。

**请求体**:
```json
{
  "project_name": "chatbot-v2",
  "metrics": ["answer_relevance", "groundedness", "context_relevance"],
  "eval_interval_seconds": 43200,
  "data_source_config": {...},
  "is_active": true
}
```

**去重逻辑**:
- 数据库层面对 `test_cases.project_name` 建立唯一索引
- 创建时，如果 project_name 已存在，返回 409 错误
- 更新时，如果新的 project_name 与其他用例冲突，返回 409 错误
- 更新时如果 project_name 与当前用例相同（不改名），允许通过

#### GET /api/v1/test-cases

查询用例列表。

**查询参数**: `?is_active=true&page=1&page_size=20`

#### GET /api/v1/test-cases/{test_case_id}

查询单个用例详情。

#### POST /api/v1/trigger-evaluation

手动触发评估（不等待定时任务）。

**请求体**:
```json
{
  "test_case_id": "uuid"
}
```

#### GET /api/v1/tasks/{task_id}/status

查询任务状态。

**响应体**:
```json
{
  "task_id": "uuid",
  "status": "completed",
  "total_items": 100,
  "completed_items": 100,
  "failed_items": 0,
  "created_at": "2026-04-04T10:00:00Z",
  "completed_at": "2026-04-04T10:15:00Z"
}
```

### 4.3 数据获取服务 API

#### POST /api/v1/sync-data

手动触发数据同步。

**请求体**:
```json
{
  "test_case_id": "uuid",
  "sync_direction": "from_source"  // 或 "to_source"
}
```

#### GET /api/v1/sync-status

查询同步状态。

**响应体**:
```json
{
  "last_sync_time": "2026-04-04T09:30:00Z",
  "synced_records": 150,
  "failed_records": 2,
  "next_sync_time": "2026-04-04T10:00:00Z"
}
```

## 5. 服务详细设计

### 5.1 评估服务 (Evaluation Service)

#### 核心职责

- 接收 HTTP 评估请求
- 根据指标类型调用相应的评估逻辑
- 调用 LLM API 进行 LLM-as-a-Judge 评估
- 同步返回评估结果
- 支持多实例部署，无状态

#### 目录结构

```
evaluation_service/
├── main.py                 # FastAPI 应用入口
├── config.py               # 配置管理
├── api/
│   └── routes.py           # REST API 路由
├── metrics/
│   ├── base.py             # 指标基类
│   ├── answer_relevance.py
│   ├── groundedness.py
│   ├── context_relevance.py
│   ├── step_efficiency.py
│   └── tool_correctness.py
├── llm/
│   ├── provider.py         # LLM 提供商抽象
│   ├── anthropic.py
│   ├── openai.py
│   └── local.py
└── models.py               # Pydantic 数据模型
```

#### 配置示例 (config.yaml)

```yaml
service:
  port: 8001
  workers: 4

llm_providers:
  anthropic:
    api_key: ${ANTHROPIC_API_KEY}
    default_model: claude-sonnet-4
    timeout: 60
  openai:
    api_key: ${OPENAI_API_KEY}
    default_model: gpt-4
    timeout: 60

metrics:
  answer_relevance:
    model: anthropic/claude-sonnet-4
    temperature: 0.0
  groundedness:
    model: anthropic/claude-sonnet-4
    temperature: 0.0
```

#### 错误处理

- **LLM API 超时**: 重试 3 次，指数退避（1s, 2s, 4s）
- **LLM API 限流**: 等待并重试，返回 429 错误给调用方
- **评估失败**: 返回 500 错误，包含错误详情
- **参数验证失败**: 返回 400 错误

### 5.2 调度层服务 (Scheduler Service)

#### 核心职责

- 定时扫描用例表，判断是否需要评估
- 从源数据表获取未评估数据
- 批量并发调用评估服务（HTTP）
- 接收评估结果并写入结果表
- 更新任务状态和源数据标记
- 提供用例管理 API

#### 目录结构

```
scheduler_service/
├── main.py                 # FastAPI 应用入口
├── config.py
├── api/
│   └── routes.py           # 用例管理 API
├── scheduler/
│   ├── cron.py             # 定时任务调度器
│   └── evaluator.py        # 评估任务编排
├── http_client/
│   └── eval_client.py      # 评估服务 HTTP 客户端
├── db/
│   ├── connection.py       # 数据库连接
│   ├── test_cases.py       # 用例表操作
│   ├── source_data.py      # 源数据表操作
│   ├── eval_tasks.py       # 任务表操作
│   └── eval_results.py     # 结果表操作
└── models.py
```

#### 配置示例 (config.yaml)

```yaml
service:
  port: 8002

database:
  type: postgresql
  host: localhost
  port: 5432
  database: eval_system
  user: ${DB_USER}
  password: ${DB_PASSWORD}

scheduler:
  scan_interval_seconds: 1800  # 默认 30 分钟
  batch_size: 100              # 每批处理的数据量
  max_concurrent_requests: 10  # 最大并发 HTTP 请求数
  request_timeout: 120         # HTTP 请求超时（秒）

evaluation_service:
  base_url: http://localhost:8001
  retry_attempts: 3
  retry_delay_seconds: 5
```

#### 批量处理流程

1. 定时扫描用例表，获取需要评估的用例（`is_active=true` 且 `当前时间 - last_eval_time >= eval_interval_seconds`）
2. 对每个用例：
   - 从源数据表获取未评估数据（`is_evaluated=false`，限制 `batch_size` 条）
   - 如果无数据，跳过本次评估
   - 为每条数据的每个指标创建任务记录（状态：`pending`）
   - 使用 `httpx.AsyncClient` 并发调用评估服务（控制并发数为 `max_concurrent_requests`）
   - 接收评估结果，写入结果表，更新任务状态（`completed`/`failed`）
   - 检查该数据的所有指标是否都已完成，如果是，更新 `is_evaluated=true`
   - 更新用例的 `last_eval_time`

#### 错误处理

- **数据库连接失败**: 重试连接，记录日志，跳过本次扫描
- **评估服务调用失败**: 重试 3 次，失败后更新任务状态为 `failed`，记录错误信息
- **评估服务超时**: 记录超时，更新任务状态为 `failed`
- **并发控制**: 使用 `asyncio.Semaphore` 限制并发数

### 5.3 数据获取服务 (Data Ingestion Service)

#### 核心职责

- 定时从生产数据库拉取数据
- 数据转换和清洗
- 写入源数据表
- 定时从结果表读取数据回写到生产库

#### 目录结构

```
data_ingestion_service/
├── main.py
├── config.py
├── api/
│   └── routes.py           # 同步管理 API
├── ingestion/
│   ├── fetcher.py          # 数据拉取
│   ├── transformer.py      # 数据转换
│   └── writer.py           # 数据写入
├── sync/
│   └── result_sync.py      # 结果回写
└── db/
    ├── source_connection.py    # 生产库连接
    └── target_connection.py    # 中间表连接
```

#### 配置示例 (config.yaml)

```yaml
service:
  port: 8003

target_database:  # 中间表
  type: postgresql
  host: localhost
  port: 5432
  database: eval_system
  user: ${DB_USER}
  password: ${DB_PASSWORD}

sync:
  ingestion_interval_seconds: 3600  # 每小时拉取一次
  result_sync_interval_seconds: 1800  # 每 30 分钟回写一次
  batch_size: 500
```

#### 错误处理

- **生产库连接失败**: 重试连接，超时后告警，跳过本次同步
- **SQL 执行失败**: 记录错误，跳过本次同步
- **数据转换失败**: 记录失败记录，继续处理其他数据
- **回写失败**: 重试 3 次，失败后记录到失败表

## 6. 部署架构

### 6.1 服务部署

三个服务独立部署，可以在不同机器上：

- **评估服务**: 端口 8001，可部署多实例（通过负载均衡器）
- **调度层服务**: 端口 8002，单实例（避免重复调度）
- **数据获取服务**: 端口 8003，单实例

### 6.2 数据库部署

中间表数据库独立部署，三个服务都连接到同一个数据库。

### 6.3 扩展性

- **评估服务**: 无状态，可横向扩展，通过负载均衡器分发请求
- **调度层服务**: 有状态（定时任务），建议单实例，或使用分布式锁避免重复调度
- **数据获取服务**: 有状态（定时任务），建议单实例

## 7. 监控和日志

### 7.1 关键指标

- **评估服务**: 
  - 请求处理速率（QPS）
  - LLM 调用延迟（P50, P95, P99）
  - 错误率
  - 各指标的评估耗时

- **调度层服务**: 
  - 扫描周期
  - 任务创建数
  - 任务完成率
  - 数据库查询延迟
  - HTTP 调用成功率

- **数据获取服务**: 
  - 同步记录数
  - 失败记录数
  - 同步延迟

### 7.2 日志规范

- 使用结构化日志（JSON 格式）
- 包含请求 ID、用例 ID、任务 ID 等关键字段
- 记录关键操作的开始和结束时间
- 记录所有错误和异常堆栈

## 8. 安全考虑

- **API 认证**: 服务间调用使用 API Key 或 JWT
- **数据库连接**: 使用连接池，限制最大连接数
- **敏感信息**: LLM API Key 通过环境变量注入，不写入配置文件
- **输入验证**: 所有 API 输入使用 Pydantic 验证
- **SQL 注入**: 使用参数化查询

## 9. 未来扩展

- **支持异步评估**: 如果需要更高吞吐量，可引入消息队列（Redis/RabbitMQ）
- **评估结果缓存**: 对相同输入的评估结果进行缓存
- **自定义指标**: 支持用户自定义评估指标和 Prompt
- **评估报告**: 生成周期性评估报告和趋势分析
- **告警机制**: 评分低于阈值时触发告警

## 10. 总结

本设计采用简化的直接调用架构，去掉了消息队列，降低了系统复杂度。适合中小规模的评估任务。核心特点：

- 三个独立微服务，职责清晰
- 直接 HTTP 调用，架构简单
- 批量并发处理，提高效率
- 支持多种评估指标和 LLM 提供商
- 完善的错误处理和重试机制
- 易于部署和维护
