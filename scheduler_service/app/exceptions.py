"""
Custom exceptions for the application.

This module defines domain-specific exceptions used throughout the application
to represent business logic errors. These exceptions are typically raised by
the service layer and converted to appropriate HTTP responses by the API layer.
"""

from __future__ import annotations


class DuplicateProjectError(ValueError):
    """
    Raised when attempting to create a project that already exists.

    This exception indicates a uniqueness constraint violation on the
    project_name field of a TestCase. It includes details about the
    existing project to help clients handle the error appropriately.

    Attributes:
        project_name: The project name that caused the conflict
        existing_id: The ID of the existing test case with this name

    Example:
        >>> try:
        ...     service.create_test_case(data)
        ... except DuplicateProjectError as e:
        ...     print(f"Project '{e.project_name}' already exists with ID {e.existing_id}")
    """

    def __init__(self, project_name: str, existing_id: str):
        """
        Initialize error with project details.

        Args:
            project_name: The conflicting project name
            existing_id: The ID of the existing test case
        """
        self.project_name = project_name
        self.existing_id = existing_id
        super().__init__(
            f"Project '{project_name}' already exists (id={existing_id})"
        )


class NotFoundError(ValueError):
    """
    Raised when a requested resource is not found.

    This exception indicates that a referenced entity does not exist
    in the database. It includes the resource type and ID to help
    clients understand what was not found.

    Attributes:
        resource_type: The type of resource that was not found (e.g., "test_case")
        resource_id: The identifier that was searched for

    Example:
        >>> try:
        ...     service.get_test_case("invalid-id")
        ... except NotFoundError as e:
        ...     print(f"{e.resource_type} '{e.resource_id}' not found")
    """

    def __init__(self, resource_type: str, resource_id: str):
        """
        Initialize error with resource details.

        Args:
            resource_type: Type of the missing resource
            resource_id: Identifier that was not found
        """
        self.resource_type = resource_type
        self.resource_id = resource_id
        super().__init__(
            f"{resource_type} '{resource_id}' not found"
        )


class EvaluationError(RuntimeError):
    """
    Raised when an evaluation operation fails.

    This exception indicates a failure during the evaluation process,
    such as an external service error or timeout.

    Attributes:
        task_id: The ID of the evaluation task that failed
        reason: Description of what went wrong

    Example:
        >>> raise EvaluationError(
        ...     task_id="task-uuid",
        ...     reason="External evaluation service returned 500"
        ... )
    """

    def __init__(self, task_id: str, reason: str):
        """
        Initialize error with failure details.

        Args:
            task_id: The evaluation task ID
            reason: Description of the failure
        """
        self.task_id = task_id
        self.reason = reason
        super().__init__(
            f"Evaluation failed for task '{task_id}': {reason}"
        )
