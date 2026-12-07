"""Typed application errors that map cleanly onto HTTP responses."""

from __future__ import annotations


class AppError(RuntimeError):
    """Base class for errors that are safe to surface to API clients."""

    status_code: int = 500
    code: str = "app_error"

    def __init__(self, message: str, *, detail: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail


class MissingCredentialError(AppError):
    status_code = 503
    code = "missing_credential"


class EmptyCorpusError(AppError):
    status_code = 503
    code = "empty_corpus"


class IndexNotFoundError(AppError):
    status_code = 503
    code = "index_not_found"


class IndexDimensionError(AppError):
    status_code = 500
    code = "index_dimension_mismatch"


class UpstreamServiceError(AppError):
    status_code = 502
    code = "upstream_error"
