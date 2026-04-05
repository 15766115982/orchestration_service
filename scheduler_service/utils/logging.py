"""Logging utilities for the scheduler service."""
import logging
from typing import Any


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for the given name.

    Args:
        name: Logger name (typically __name__)

    Returns:
        Logger instance
    """
    return logging.getLogger(name)


def log_info(logger: logging.Logger, message: str, **kwargs: Any) -> None:
    """Log an info message with optional context.

    Args:
        logger: Logger instance
        message: Log message
        **kwargs: Additional context to include in the log
    """
    if kwargs:
        logger.info(message, extra=kwargs)
    else:
        logger.info(message)


def log_error(logger: logging.Logger, message: str, exc_info: bool = False, **kwargs: Any) -> None:
    """Log an error message with optional context and exception info.

    Args:
        logger: Logger instance
        message: Log message
        exc_info: Whether to include exception traceback
        **kwargs: Additional context to include in the log
    """
    if kwargs:
        logger.error(message, exc_info=exc_info, extra=kwargs)
    else:
        logger.error(message, exc_info=exc_info)
