from __future__ import annotations

import ipaddress
import os
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict


# =============================================================================
# Default Configuration Constants
# =============================================================================

# Service defaults
DEFAULT_SCHEDULER_HOST = "0.0.0.0"
DEFAULT_SCHEDULER_PORT = 8002

# Database defaults
DEFAULT_DATABASE_URL = "mysql+pymysql://root:root@localhost:3306/eval_system"

# Scheduler defaults
DEFAULT_SCAN_INTERVAL_SECONDS = 1800  # 30 minutes
DEFAULT_BATCH_SIZE = 100
DEFAULT_MAX_CONCURRENT_REQUESTS = 10
DEFAULT_REQUEST_TIMEOUT = 120  # seconds

# Eval service defaults
DEFAULT_EVAL_SERVICE_URL = "http://localhost:8001"
DEFAULT_RETRY_ATTEMPTS = 3
DEFAULT_RETRY_DELAY_SECONDS = 5

# Mock eval defaults
DEFAULT_MOCK_EVAL_ENABLED = True


class ServiceConfig(BaseSettings):
    """Service configuration loaded from environment variables."""

    SCHEDULER_HOST: str = DEFAULT_SCHEDULER_HOST
    SCHEDULER_PORT: int = DEFAULT_SCHEDULER_PORT

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def host(self) -> str:
        return self.SCHEDULER_HOST

    @property
    def port(self) -> int:
        return self.SCHEDULER_PORT


class DatabaseConfig(BaseSettings):
    """Database configuration loaded from environment variables."""

    DATABASE_URL: str = DEFAULT_DATABASE_URL

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def url(self) -> str:
        return self.DATABASE_URL


class SchedulerConfig(BaseSettings):
    """Scheduler configuration loaded from environment variables."""

    SCHEDULER_SCAN_INTERVAL_SECONDS: int = DEFAULT_SCAN_INTERVAL_SECONDS
    SCHEDULER_BATCH_SIZE: int = DEFAULT_BATCH_SIZE
    SCHEDULER_MAX_CONCURRENT_REQUESTS: int = DEFAULT_MAX_CONCURRENT_REQUESTS
    SCHEDULER_REQUEST_TIMEOUT: int = DEFAULT_REQUEST_TIMEOUT

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def scan_interval_seconds(self) -> int:
        return self.SCHEDULER_SCAN_INTERVAL_SECONDS

    @property
    def batch_size(self) -> int:
        return self.SCHEDULER_BATCH_SIZE

    @property
    def max_concurrent_requests(self) -> int:
        return self.SCHEDULER_MAX_CONCURRENT_REQUESTS

    @property
    def request_timeout(self) -> int:
        return self.SCHEDULER_REQUEST_TIMEOUT


class EvalServiceConfig(BaseSettings):
    """Evaluation service client configuration loaded from environment variables."""

    EVAL_SERVICE_URL: str = DEFAULT_EVAL_SERVICE_URL
    EVAL_SERVICE_RETRY_ATTEMPTS: int = 3
    EVAL_SERVICE_RETRY_DELAY_SECONDS: int = 5

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def base_url(self) -> str:
        """Get validated base URL.

        Validates URL to prevent SSRF attacks:
        - Only allows http/https protocols
        - Blocks private IP addresses
        - Blocks localhost and common internal hostnames

        Raises:
            ValueError: If URL is invalid or points to internal resource
        """
        url = self.EVAL_SERVICE_URL
        parsed = urlparse(url)

        # Validate protocol
        if parsed.scheme not in ('http', 'https'):
            raise ValueError(
                f"Invalid URL scheme '{parsed.scheme}' in EVAL_SERVICE_URL. "
                f"Only http and https are allowed."
            )

        hostname = parsed.hostname
        if hostname:
            # Check for blocked hostnames
            blocked_hosts = {'localhost', '127.0.0.1', '0.0.0.0', '::1', '[::1]'}
            if hostname.lower() in blocked_hosts:
                raise ValueError(
                    f"Blocked hostname '{hostname}' in EVAL_SERVICE_URL. "
                    f"Localhost addresses are not allowed for security reasons."
                )

            # Check for private IP addresses
            try:
                ip = ipaddress.ip_address(hostname)
            except ValueError:
                # Not an IP address, could be a hostname - that's fine
                pass
            else:
                # Valid IP address, check if it's private
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                    raise ValueError(
                        f"Private IP address '{hostname}' in EVAL_SERVICE_URL "
                        f"is not allowed for security reasons."
                    )

        return url

    @property
    def retry_attempts(self) -> int:
        return self.EVAL_SERVICE_RETRY_ATTEMPTS

    @property
    def retry_delay_seconds(self) -> int:
        return self.EVAL_SERVICE_RETRY_DELAY_SECONDS


class MockEvalConfig(BaseSettings):
    """Mock evaluation configuration loaded from environment variables."""

    MOCK_EVAL_ENABLED: bool = DEFAULT_MOCK_EVAL_ENABLED

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def enabled(self) -> bool:
        return self.MOCK_EVAL_ENABLED


class AppConfig:
    """Application configuration container.

    Combines all configuration sections loaded from environment variables.
    Supports optional YAML config file for backward compatibility.
    """

    def __init__(self, config_path: str | None = None):
        # Initialize all config sections from environment variables
        self.service = ServiceConfig()
        self.database = DatabaseConfig()
        self.scheduler = SchedulerConfig()
        self.evaluation_service = EvalServiceConfig()
        self.mock_eval = MockEvalConfig()

        # Optional: Load from YAML file for backward compatibility
        self._load_from_yaml(config_path)

    def _load_from_yaml(self, config_path: str | None = None) -> None:
        """Load config from YAML file for backward compatibility."""
        if config_path is None:
            config_path = os.environ.get(
                "SCHEDULER_CONFIG_PATH",
                str(Path(__file__).parent.parent.parent / "config.yaml"),
            )

        path = Path(config_path).resolve()

        # Validate path is within project directory (prevent path traversal)
        base_dir = Path(__file__).parent.parent.parent.resolve()
        try:
            path.relative_to(base_dir)
        except ValueError:
            raise ValueError(
                f"Config path '{config_path}' must be within project directory."
            )

        if not path.exists():
            return

        # Validate file permissions (check if world-writable on Unix)
        import stat
        try:
            file_stat = path.stat()
            if file_stat.st_mode & stat.S_IWOTH:
                raise PermissionError(
                    f"Config file '{path}' is world-writable. "
                    f"For security, please fix the file permissions."
                )
        except OSError:
            # stat may fail on some platforms, skip permission check
            pass

        with open(path) as f:
            data = yaml.safe_load(f) or {}

        # Override with YAML values if present
        if "service" in data:
            svc = data["service"]
            if "host" in svc:
                self.service.SCHEDULER_HOST = svc["host"]
            if "port" in svc:
                self.service.SCHEDULER_PORT = svc["port"]

        if "database" in data:
            db = data["database"]
            if "url" in db:
                self.database.DATABASE_URL = db["url"]

        if "scheduler" in data:
            sched = data["scheduler"]
            if "scan_interval_seconds" in sched:
                self.scheduler.SCHEDULER_SCAN_INTERVAL_SECONDS = sched["scan_interval_seconds"]
            if "batch_size" in sched:
                self.scheduler.SCHEDULER_BATCH_SIZE = sched["batch_size"]
            if "max_concurrent_requests" in sched:
                self.scheduler.SCHEDULER_MAX_CONCURRENT_REQUESTS = sched["max_concurrent_requests"]
            if "request_timeout" in sched:
                self.scheduler.SCHEDULER_REQUEST_TIMEOUT = sched["request_timeout"]

        if "evaluation_service" in data:
            es = data["evaluation_service"]
            if "base_url" in es:
                self.evaluation_service.EVAL_SERVICE_URL = es["base_url"]
            if "retry_attempts" in es:
                self.evaluation_service.EVAL_SERVICE_RETRY_ATTEMPTS = es["retry_attempts"]
            if "retry_delay_seconds" in es:
                self.evaluation_service.EVAL_SERVICE_RETRY_DELAY_SECONDS = es["retry_delay_seconds"]

        if "mock_eval" in data:
            me = data["mock_eval"]
            if "enabled" in me:
                self.mock_eval.MOCK_EVAL_ENABLED = me["enabled"]


def load_config(config_path: str | None = None) -> AppConfig:
    """Load application configuration.

    Configuration is loaded from environment variables first,
    then optionally overridden by YAML config file for backward compatibility.
    """
    return AppConfig(config_path=config_path)
