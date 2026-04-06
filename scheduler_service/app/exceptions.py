"""Custom exceptions for the application."""

from __future__ import annotations


class DuplicateProjectError(ValueError):
    """Raised when attempting to create a project that already exists."""

    def __init__(self, project_name: str, existing_id: str):
        self.project_name = project_name
        self.existing_id = existing_id
        super().__init__(
            f"Project '{project_name}' already exists (id={existing_id})"
        )


class NotFoundError(ValueError):
    """Raised when a requested resource is not found."""

    def __init__(self, resource_type: str, resource_id: str):
        self.resource_type = resource_type
        self.resource_id = resource_id
        super().__init__(
            f"{resource_type} '{resource_id}' not found"
        )
