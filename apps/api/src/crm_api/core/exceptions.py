"""Custom exceptions for the API."""


class CRMAPIException(Exception):
    """Base exception for API errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 400,
        details: dict | None = None,
    ):
        self.message = message
        self.status_code = status_code
        self.details = details
        super().__init__(message)


class NotFoundError(CRMAPIException):
    """Resource not found."""

    def __init__(self, resource: str, identifier: int | str):
        super().__init__(
            message=f"{resource} not found: {identifier}",
            status_code=404,
            details={"resource": resource, "identifier": str(identifier)},
        )


class InvalidTransitionError(CRMAPIException):
    """Invalid status transition."""

    def __init__(
        self,
        current: str,
        requested: str,
        allowed: list[str],
    ):
        super().__init__(
            message=f"Cannot transition from {current} to {requested}. Allowed: {', '.join(allowed)}",
            status_code=400,
            details={
                "current_status": current,
                "requested_status": requested,
                "allowed_statuses": allowed,
            },
        )


class DisambiguationError(CRMAPIException):
    """Multiple clients with same name."""

    def __init__(self, name: str, count: int):
        super().__init__(
            message=f"Multiple clients named '{name}' found ({count}). Please specify city.",
            status_code=409,
            details={"name": name, "count": count},
        )


class ValidationError(CRMAPIException):
    """Validation error."""

    def __init__(self, message: str, details: dict | None = None):
        super().__init__(
            message=message,
            status_code=422,
            details=details,
        )