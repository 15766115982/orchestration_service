import os
from pathlib import Path
from dataclasses import dataclass, field

import yaml


@dataclass
class ServiceConfig:
    port: int = 8002
    host: str = "0.0.0.0"


@dataclass
class DatabaseConfig:
    url: str = "mysql+pymysql://root:root@localhost:3306/eval_system"


@dataclass
class SchedulerConfig:
    scan_interval_seconds: int = 1800
    batch_size: int = 100
    max_concurrent_requests: int = 10
    request_timeout: int = 120


@dataclass
class EvalServiceConfig:
    base_url: str = "http://localhost:8001"
    retry_attempts: int = 3
    retry_delay_seconds: int = 5


@dataclass
class MockEvalConfig:
    enabled: bool = True


@dataclass
class AppConfig:
    service: ServiceConfig = field(default_factory=ServiceConfig)
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    scheduler: SchedulerConfig = field(default_factory=SchedulerConfig)
    evaluation_service: EvalServiceConfig = field(default_factory=EvalServiceConfig)
    mock_eval: MockEvalConfig = field(default_factory=MockEvalConfig)


def load_config(config_path: str | None = None) -> AppConfig:
    """Load config from YAML file, with environment variable overrides."""
    if config_path is None:
        config_path = os.environ.get(
            "SCHEDULER_CONFIG_PATH",
            str(Path(__file__).parent / "config.yaml"),
        )

    data = {}
    path = Path(config_path)
    if path.exists():
        with open(path) as f:
            data = yaml.safe_load(f) or {}

    config = AppConfig()

    if "service" in data:
        config.service = ServiceConfig(**data["service"])
    if "database" in data:
        config.database = DatabaseConfig(**data["database"])
    if "scheduler" in data:
        config.scheduler = SchedulerConfig(**data["scheduler"])
    if "evaluation_service" in data:
        config.evaluation_service = EvalServiceConfig(**data["evaluation_service"])
    if "mock_eval" in data:
        config.mock_eval = MockEvalConfig(**data["mock_eval"])

    # Environment variable overrides
    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        config.database.url = db_url
    eval_url = os.environ.get("EVAL_SERVICE_URL")
    if eval_url:
        config.evaluation_service.base_url = eval_url

    return config
