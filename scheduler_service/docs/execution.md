# Scheduler Service 执行记录

## 执行日期
2026-04-05

## 执行环境
- Python 版本: 3.11
- 操作系统: Windows 10 Pro
- 虚拟环境: .venv (项目内)

## 执行步骤

### 1. 依赖安装

由于 Windows 环境缺少 Microsoft Visual C++ Build Tools，无法编译 `greenlet` 包（SQLAlchemy 的 MySQL 依赖），因此采用 SQLite 作为本地测试数据库。

```bash
# 激活虚拟环境
source .venv/Scripts/activate

# 安装核心依赖（不包含 pymysql）
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps

# 安装依赖的子依赖
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection

# 修复 pydantic-core 版本冲突
pip install pydantic-core==2.41.5
```

**安装的包版本：**
- fastapi==0.135.3
- uvicorn==0.43.0
- sqlalchemy==2.0.49
- pydantic==2.12.5
- pydantic-settings==2.13.1
- httpx==0.28.1
- apscheduler==3.11.2
- pyyaml==6.0.3
- pytest==9.0.2

### 2. 配置修改

修改 `config.yaml` 使用 SQLite 数据库：

```yaml
database:
  url: "sqlite:///./eval_system.db"
```

原配置使用 MySQL：
```yaml
database:
  url: "mysql+pymysql://root:root@localhost:3306/eval_system"
```

### 3. 启动服务

从项目父目录启动服务（避免模块导入问题）：

```bash
cd ..
source scheduler_service/.venv/Scripts/activate
python -m scheduler_service.main
```

**启动日志：**
```
INFO:     Started server process [312]
INFO:     Waiting for application startup.
{"time":"2026-04-05 12:45:30,254","level":"INFO","logger":"apscheduler.scheduler","message":"Adding job tentatively -- it will be properly scheduled when the scheduler starts"}
{"time":"2026-04-05 12:45:30,255","level":"INFO","logger":"apscheduler.scheduler","message":"Added job "Periodic evaluation scan" to job store "default""}
{"time":"2026-04-05 12:45:30,255","level":"INFO","logger":"apscheduler.scheduler","message":"Scheduler started"}
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8002 (Press CTRL+C to quit)
```

### 4. 服务验证

#### 4.1 访问 Swagger 文档
- URL: http://localhost:8002/docs
- 状态: ✅ 成功访问

#### 4.2 测试 Mock 评估指标接口
```bash
curl http://localhost:8002/api/v1/metrics
```

**响应：**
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

#### 4.3 测试用例列表接口
```bash
curl http://localhost:8002/api/v1/test-cases
```

**响应：**
```json
{
    "items": [],
    "page": 1,
    "page_size": 20,
    "total": 0
}
```

## 执行结果

✅ **服务启动成功**
- 服务运行在 http://0.0.0.0:8002
- 定时任务调度器已启动
- 数据库表自动创建完成
- API 接口响应正常

## 遇到的问题及解决方案

### 问题 1: greenlet 编译失败
**错误信息：**
```
error: Microsoft Visual C++ 14.0 or greater is required.
```

**原因：** Windows 环境缺少 C++ 编译工具，无法编译 greenlet（SQLAlchemy 的 MySQL 驱动依赖）

**解决方案：** 
- 修改配置使用 SQLite 数据库（无需 greenlet）
- 使用 `--no-deps` 安装核心包，手动安装不依赖 greenlet 的子依赖

### 问题 2: 模块导入错误
**错误信息：**
```
ModuleNotFoundError: No module named 'scheduler_service'
```

**原因：** 在项目目录内运行 `python -m scheduler_service.main` 导致 Python 无法正确识别包结构

**解决方案：** 从项目父目录运行命令

## 可用的 API 端点

### 用例管理
- `POST /api/v1/test-cases` - 创建评估用例
- `GET /api/v1/test-cases` - 查询用例列表
- `GET /api/v1/test-cases/{id}` - 查询单个用例
- `PUT /api/v1/test-cases/{id}` - 更新用例

### 评估操作
- `POST /api/v1/trigger-evaluation` - 手动触发评估
- `GET /api/v1/tasks/{task_id}/status` - 查询任务状态

### Mock 评估端点
- `POST /api/v1/evaluate` - Mock 评估接口
- `GET /api/v1/metrics` - 获取支持的评估指标

## 后续建议

1. **生产环境部署**：安装 Microsoft Visual C++ Build Tools 或使用 Linux 环境，以支持 MySQL 数据库
2. **测试运行**：执行 `pytest scheduler_service/tests/ -v` 运行全部 31 个测试用例
3. **配置调整**：根据实际需求调整 `config.yaml` 中的扫描间隔、并发数等参数
4. **监控集成**：添加日志收集和监控告警
