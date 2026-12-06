from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from loguru import logger

from app.core.logging import correlation_id


class DomainError(Exception):
    status_code = 400
    code = "domain_error"

    def __init__(self, message: str, details: dict | None = None):
        self.message, self.details = message, details or {}


class NotFoundError(DomainError):
    status_code = 404
    code = "not_found"


class ConflictError(DomainError):
    status_code = 409
    code = "conflict"


class PreconditionFailedError(DomainError):
    status_code = 412
    code = "precondition_failed"


class ValidationFailedError(DomainError):
    status_code = 422
    code = "validation_failed"


class AIUnavailableError(DomainError):
    status_code = 503
    code = "ai_unavailable"


class UnauthorizedError(DomainError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(DomainError):
    status_code = 403
    code = "forbidden"


class PreconditionRequiredError(DomainError):
    status_code = 428
    code = "precondition_required"


def _problem(status: int, code: str, detail: str, details: dict | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": f"https://errors.vmd.local/{code}",
            "title": code,
            "status": status,
            "detail": detail,
            "details": details or {},
            "correlation_id": correlation_id.get(),
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        return _problem(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled error")  # full stack trace goes to the logs only
        return _problem(500, "internal_error", "Unexpected error")  # never leak internals

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return _problem(
            422, "invalid_request", "Request body or parameters are invalid", {"errors": errors}
        )
