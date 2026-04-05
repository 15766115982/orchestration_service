# Scheduler Service 安装指南

本文档提供详细的依赖安装方法，包括标准安装和备用方案。

## 依赖版本

当前项目使用的依赖版本（已更新至最新稳定版本）：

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

## 安装方法

### 方法一：标准安装（推荐用于 Linux/Mac 或已安装 C++ 编译工具的 Windows）

此方法适用于生产环境，使用 MySQL 数据库。

#### 前置要求

**Windows 用户需要：**
- [Microsoft Visual C++ 14.0 或更高版本](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
- 安装时选择 "Desktop development with C++" 工作负载

**Linux 用户需要：**
```bash
# Ubuntu/Debian
sudo apt-get install python3-dev build-essential

# CentOS/RHEL
sudo yum install python3-devel gcc
```

#### 安装步骤

```bash
# 1. 创建并激活虚拟环境
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

# 2. 安装所有依赖
pip install -r requirements.txt

# 3. 配置数据库（使用 MySQL）
# 编辑 config.yaml 或设置环境变量
export DATABASE_URL="mysql+pymysql://user:pass@localhost:3306/eval_system"

# 4. 启动服务
cd ..
python -m scheduler_service.main
```

### 方法二：SQLite 安装（推荐用于本地开发和 Windows 环境）

此方法无需 C++ 编译工具，使用 SQLite 数据库，适合快速开发和测试。

#### 安装步骤

```bash
# 1. 创建并激活虚拟环境
python -m venv .venv

# Windows
.venv\Scripts\activate
# Linux/Mac
source .venv/bin/activate

# 2. 安装核心依赖（跳过 greenlet 依赖）
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps

# 3. 安装子依赖
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection

# 4. 修复 pydantic-core 版本
pip install pydantic-core==2.41.5

# 5. 修改配置使用 SQLite
# 编辑 config.yaml，将 database.url 改为：
# database:
#   url: "sqlite:///./eval_system.db"

# 6. 启动服务
cd ..
python -m scheduler_service.main
```

#### 自动化脚本（Windows）

创建 `install_sqlite.bat` 文件：

```batch
@echo off
echo Installing Scheduler Service with SQLite...

REM 激活虚拟环境
call .venv\Scripts\activate.bat

REM 安装依赖
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection
pip install pydantic-core==2.41.5

echo Installation complete!
pause
```

#### 自动化脚本（Linux/Mac）

创建 `install_sqlite.sh` 文件：

```bash
#!/bin/bash
echo "Installing Scheduler Service with SQLite..."

# 激活虚拟环境
source .venv/bin/activate

# 安装依赖
pip install fastapi uvicorn "sqlalchemy<2.1" pydantic pydantic-settings httpx apscheduler pyyaml pytest --no-deps
pip install starlette typing-extensions annotated-types pydantic-core click h11 anyio certifi httpcore idna python-dotenv tzlocal colorama iniconfig pluggy pygments tzdata annotated-doc typing-inspection
pip install pydantic-core==2.41.5

echo "Installation complete!"
```

### 方法三：Docker 安装（推荐用于生产部署）

使用 Docker 可以避免所有依赖问题。

#### Dockerfile

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    python3-dev \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 暴露端口
EXPOSE 8002

# 启动服务
CMD ["python", "-m", "scheduler_service.main"]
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

volumes:
  mysql_data:
```

启动命令：
```bash
docker-compose up -d
```

## 常见问题

### 问题 1: greenlet 编译失败

**错误信息：**
```
error: Microsoft Visual C++ 14.0 or greater is required.
```

**解决方案：**
1. 安装 [Microsoft C++ Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
2. 或使用方法二（SQLite 安装）避免此问题

### 问题 2: ModuleNotFoundError

**错误信息：**
```
ModuleNotFoundError: No module named 'scheduler_service'
```

**原因：** 在项目目录内运行导致 Python 无法识别包结构

**解决方案：** 从项目父目录运行
```bash
cd ..
python -m scheduler_service.main
```

### 问题 3: pydantic 版本冲突

**错误信息：**
```
pydantic 2.12.5 requires pydantic-core==2.41.5, but you have pydantic-core 2.45.0
```

**解决方案：**
```bash
pip install pydantic-core==2.41.5
```

### 问题 4: 端口被占用

**错误信息：**
```
OSError: [Errno 98] Address already in use
```

**解决方案：**
```bash
# 查找占用端口的进程
# Windows
netstat -ano | findstr :8002
taskkill /PID <PID> /F

# Linux/Mac
lsof -i :8002
kill -9 <PID>

# 或修改 config.yaml 中的端口
service:
  port: 8003
```

## 验证安装

安装完成后，运行以下命令验证：

```bash
# 1. 检查依赖版本
pip list | grep -E "(fastapi|uvicorn|sqlalchemy|pydantic)"

# 2. 启动服务
cd ..
python -m scheduler_service.main

# 3. 测试 API（新开终端）
curl http://localhost:8002/api/v1/metrics

# 4. 访问 Swagger 文档
# 浏览器打开: http://localhost:8002/docs
```

预期输出：
- 服务启动日志显示 "Uvicorn running on http://0.0.0.0:8002"
- API 返回 JSON 格式的指标列表
- Swagger 文档页面正常显示

## 运行测试

```bash
# 运行全部测试
pytest scheduler_service/tests/ -v

# 运行特定测试
pytest scheduler_service/tests/test_db_*.py -v
pytest scheduler_service/tests/test_api_*.py -v

# 查看测试覆盖率
pytest scheduler_service/tests/ --cov=scheduler_service --cov-report=html
```

## 依赖更新记录

### 2026-04-05
- fastapi: 0.115.6 → 0.135.3
- uvicorn: 0.34.0 → 0.43.0
- sqlalchemy: 2.0.36 → 2.0.49
- pydantic: 2.10.3 → 2.12.5
- pydantic-settings: 2.7.0 → 2.13.1
- apscheduler: 3.10.4 → 3.11.2
- pyyaml: 6.0.2 → 6.0.3
- pytest: 8.3.4 → 9.0.2

### 更新原因
- 修复安全漏洞
- 提升性能和稳定性
- 兼容最新 Python 3.11 特性

## 生产环境建议

1. **使用 MySQL/PostgreSQL**：SQLite 仅适合开发测试
2. **配置连接池**：调整 `pool_size` 和 `max_overflow` 参数
3. **启用日志**：配置日志级别和输出路径
4. **使用进程管理器**：如 systemd、supervisor 或 PM2
5. **配置反向代理**：使用 Nginx 或 Caddy
6. **监控和告警**：集成 Prometheus + Grafana

## 技术支持

如遇到其他问题，请查看：
- [执行记录](./execution.md) - 详细的执行步骤和问题排查
- [README.md](../README.md) - 项目概览和 API 文档
- GitHub Issues - 提交问题和建议
