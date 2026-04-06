-- Create database
CREATE DATABASE IF NOT EXISTS eval_system CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE eval_system;

-- Test Cases table
CREATE TABLE IF NOT EXISTS test_cases (
    id VARCHAR(36) PRIMARY KEY,
    project_name VARCHAR(255) NOT NULL UNIQUE,
    metrics JSON NOT NULL,
    eval_interval_seconds INT NOT NULL DEFAULT 86400,
    last_eval_time DATETIME NULL,
    data_source_config JSON NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_test_cases_active_eval (is_active, last_eval_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Source Data table
CREATE TABLE IF NOT EXISTS source_data (
    guid VARCHAR(36) PRIMARY KEY,
    test_case_id VARCHAR(36) NOT NULL,
    user_input TEXT NOT NULL,
    output TEXT NOT NULL,
    trace JSON NULL,
    context JSON NULL,
    metadata JSON NULL,
    is_evaluated BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_source_data_eval (test_case_id, is_evaluated, created_at),
    FOREIGN KEY (test_case_id) REFERENCES test_cases(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Eval Tasks table
CREATE TABLE IF NOT EXISTS eval_tasks (
    task_id VARCHAR(36) PRIMARY KEY,
    source_guid VARCHAR(36) NOT NULL,
    test_case_id VARCHAR(36) NOT NULL,
    metric VARCHAR(100) NOT NULL,
    status VARCHAR(50) NOT NULL DEFAULT 'pending',
    retry_count INT NOT NULL DEFAULT 0,
    error_message TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at DATETIME NULL,
    INDEX ix_eval_tasks_status (status, created_at),
    INDEX ix_eval_tasks_source_metric (source_guid, metric),
    FOREIGN KEY (source_guid) REFERENCES source_data(guid),
    FOREIGN KEY (test_case_id) REFERENCES test_cases(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Eval Results table
CREATE TABLE IF NOT EXISTS eval_results (
    id VARCHAR(36) PRIMARY KEY,
    task_id VARCHAR(36) NOT NULL,
    source_guid VARCHAR(36) NOT NULL,
    metric VARCHAR(100) NOT NULL,
    score FLOAT NOT NULL,
    reason TEXT NULL,
    details JSON NULL,
    model_used VARCHAR(100) NULL,
    eval_duration_ms INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_eval_results_source_metric (source_guid, metric),
    INDEX ix_eval_results_created (created_at),
    FOREIGN KEY (task_id) REFERENCES eval_tasks(task_id),
    FOREIGN KEY (source_guid) REFERENCES source_data(guid)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
