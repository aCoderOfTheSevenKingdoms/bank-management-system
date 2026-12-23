from typing import Any, ClassVar


class AppError(Exception):
    code: str = "internal_error"
    status_code: int = 500
    headers: ClassVar[dict[str, str] | None] = None

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: Any = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code if code is not None else type(self).code
        self.status_code = (
            status_code if status_code is not None else type(self).status_code
        )
        self.details = details
        self.headers = headers if headers is not None else type(self).headers


class NotFoundError(AppError):
    code = "not_found"
    status_code = 404

class ConflictError(AppError):
    code = "conflict_error"
    status_code = 409

class InsufficientFundsError(AppError):
    code = "insufficient_funds_error"
    status_code = 409

class AuthenticationError(AppError):
    code = "auth_error"
    status_code = 401
    headers: ClassVar[dict[str, str] | None] = {"WWW-Authenticate": "Bearer"}

class PermissionDeniedError(AppError):
    code = "permission_denied"
    status_code = 403

class ExternalServiceError(AppError):
    code = "external_service_error"
    status_code = 502

class ExternalServiceTimeout(AppError):
    code = "external_service_timeout"
    status_code = 504

class AccountClosedError(ConflictError):
    code = "account_closed_error"
